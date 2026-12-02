"""Twin Pick(추천)과 피드백. 기준: docs/04 9절, docs/01 FR-U-15~18.

- 순위는 코드가 낸다: services/fit.py 의 기준별 판정 × weight, 영역 가중치(제품 0.4, 루틴 0.3, 혜택 0.3).
  같은 점수면 정가가 낮은 순, 그다음 상품 ID 순. 모델(`write_pick_reasons`)은 이유 문장만 쓴다.
- 후보: 요청한 카테고리의 상품과, 그 카테고리의 상품이 구성품으로 든 세트.
- required 기준(기피 성분)에 걸린 상품은 excluded 로 간다. 확인 전 기준은 쓰지 않는다(required 는 바로 쓴다).
- product 와 routine 이 모두 MEDIUM 이상인 상품이 없으면 holdSuggested=true. routine 이 CHECK 인 상품은 product 만 본다.
- 조건이 붙은 기준은 쓰는 상황(요청의 context, 질문 글, 상품 종류의 기본값)과 맞을 때만 넣는다(services/conditions.py).
  응답의 context, conditional, contextQuestion 이 그 결과다(docs/06 12절).
- 피드백: 사유가 있으면 classify_signal 로 분류해 signals 에 저장하고, extract_criteria 로 Twin을 고칠
  제안을 확인 전 상태(origin=FEEDBACK)로 저장한다. 사유 없는 APPROVE("상품 페이지로 이동")는 분류하지 않고
  kind=ACCEPT, category=OTHER, classified_by=RULE 한 행을 남긴다.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.tasks import detect_lang
from ai.tasks.extract_criteria import ExtractCriteriaInput, ExtractCriteriaOutput
from ai.tasks.write_pick_reasons import PickReasonItemInput, WritePickReasonsInput, WritePickReasonsOutput
from ai.trace import Trace
from core.errors import ApiError
from core.language import copy_text, request_language
from core.ids import new_id
from db.models import Product, Recommendation, Signal, User
from schemas.common import AiMeta
from schemas.reco import (
    BudgetContext,
    ConditionalNote,
    ConditionalResult,
    ContextQuestion,
    Excluded,
    FeedbackOut,
    FeedbackRequest,
    PickContext,
    PickCounts,
    PickFit,
    PickItem,
    RecommendationOut,
    RecommendationRequest,
    SeasonContext,
    SignalBrief,
    TimeOfDayContext,
)
from services import conditions, pricing
from services.consents import allows_personalization
from services import twin as twin_service
from services.fit import CONFLICT, MATCH, Judgment, judge, load_fit_inputs, owned_categories, routine_partners, set_components
from services.products import ARCHIVE_NOTE, brief, catalog_scope, is_archived_record, promotion_out
from services.reviews import find_evidence, matched_review
from services.routine import routine_rows
from services.signals import record_signal
from services.twin import ingredient_word, josa

HOLD_REASON = "지금은 맞는 상품이 없어요. 사지 않는 것도 방법이에요."
BUDGET_HOLD_REASON = "이번 예산에 맞는 상품이 없어요. 사지 않는 것도 방법이에요."
PRICE_UNKNOWN = "가격을 확인하지 못했어요."
_OK = ("HIGH", "MEDIUM")
_FEEDBACK_KIND = {"APPROVE": "ACCEPT", "REJECT": "REJECT", "HOLD": "HOLD"}


def candidates(db: Session, category: str) -> list[Product]:
    rows = list(db.scalars(select(Product).where(catalog_scope(), Product.category == category).order_by(Product.id)))
    if category != "SET":
        for s in db.scalars(select(Product).where(catalog_scope(), Product.category == "SET").order_by(Product.id)):
            if any(c.category == category for c in set_components(db, s)):
                rows.append(s)
    return rows


def recommend(db: Session, user: User, body: RecommendationRequest) -> RecommendationOut:
    trace = Trace(agent="twin_pick", owner_id=user.id)
    personalize = allows_personalization(db, user.id)
    criteria = twin_service.criteria_for_user(db, user) if personalize else []
    routine = routine_rows(db, user.id) if personalize else []
    owned = owned_categories(criteria, routine)
    partners = routine_partners(db, routine)

    excluded: list[Excluded] = []
    asked = body.context
    use = conditions.build_context(body.category, time_of_day=asked.time_of_day if asked else None,
                                   season=asked.season if asked else None, question=body.question,
                                   first_time_categories=user.first_time_categories if personalize else [],
                                   budget_usd=asked.budget_usd if asked else None)
    seen: list[Judgment] = []
    over_budget: list[str] = []

    def judge_all(products: list[Product]) -> list[Judgment]:
        judged: list[Judgment] = []
        evidence = load_fit_inputs(db, [p.id for p in products], criteria)
        for p in products:
            categories = {c.category for c in set_components(db, p)} if p.set_items else {p.category}
            j = judge(db, p, criteria=criteria, routine=routine, requested_category=body.category,
                      partners=[partner for partner in partners if partner.category not in categories], inputs=evidence[p.id],
                      context=use)
            seen.append(j)
            if j.excluded:
                names = ", ".join(ingredient_word(a) for a in j.required_hit)
                reason = (copy_text(f"옵션에 따라 기피 성분({names})이 포함될 수 있어요.", f"Some variants may contain an ingredient you avoid: {names}.")
                          if any(a in j.possibly_avoided for a in j.required_hit)
                          else copy_text(f"피하는 성분인 {josa(names, "이", "가")} 들어 있어요.", f"The ingredient list includes {names}, which you avoid."))
                if j.unresolved_avoid:
                    reason = copy_text(f"성분표에서 기피 성분({names}) 표기를 구분하기 어려워요.", f"The label is unclear about whether it contains {names}.")
                excluded.append(Excluded(product_id=p.id, reason=reason))
            elif use.budget_usd is not None and price_known(p) and j.offer.final_price > pricing.money(use.budget_usd):
                # 이번 한 번의 예산: 프로모션을 적용한 내는 돈으로 비교한다. Twin 의 기준은 바꾸지 않는다
                over_budget.append(p.id)
                excluded.append(Excluded(product_id=p.id, reason=copy_text(f"이번 예산 {use.budget_usd:g}달러를 넘어요.", f"Over your ${use.budget_usd:g} budget for this search.")))
            else:
                judged.append(j)
        judged.sort(key=lambda j: (-round(j.score(), 6), float(j.product.price_usd or 0), j.product.id))
        return judged

    with trace.step("tool", "check_label") as s:
        # 지금 살 수 있는 상품(샘플, 미국 공식 판매 옵션)을 먼저 쓴다. 자리가 남을 때만 2023년 기록으로 채운다(docs/04 9절)
        eligible = candidates(db, body.category)
        judged = judge_all([p for p in eligible if not is_archived_record(p.id)])
        picked = judged[: body.limit]
        if len(picked) < body.limit:
            archived = judge_all([p for p in eligible if is_archived_record(p.id)])
            judged += archived
            picked += archived[: body.limit - len(picked)]
        s["outputSummary"] = f"후보 {len(judged)}건, 제외 {len(excluded)}건"

    lang = request_language.get() or (detect_lang(body.question) if body.question and body.question.strip()
                                      else ("ko" if user.locale == "ko" else "en"))
    reason_inp = WritePickReasonsInput(lang=lang, question=body.question, items=[
        PickReasonItemInput(
            product_id=j.product.id, product_name=j.product.name or j.product.id,
            matched_labels=[i.label for i in j.items if i.outcome == MATCH],
            conflict_labels=[i.label for i in j.items if i.outcome == CONFLICT],
            evidence_level=j.evidence_level, promotion_label=j.promotion.label if j.promotion else None,
        )
        for j in picked
    ])
    reasons, meta = run_task("write_pick_reasons", reason_inp, WritePickReasonsOutput, trace=trace)
    reasons_by_id = {r.product_id: r for r in reasons.items}

    items: list[PickItem] = []
    with trace.step("tool", "find_reviews") as s:
        for rank, j in enumerate(picked, start=1):
            matched, conflicts, total = j.counts()
            top = find_evidence(db, j.product.id, criteria=criteria, partners=partners, limit=2, question=body.question)
            r = reasons_by_id.get(j.product.id)
            items.append(PickItem(
                rank=rank,
                product=brief(j.product),
                fit=PickFit(product=j.level("product"), routine=j.level("routine"), benefit=j.level("benefit")),
                counts=PickCounts(matched=matched, conflicts=conflicts, total=total),
                evidence_level=j.evidence_level,
                reasons=r.reasons if r else [],
                expected_downsides=([copy_text(PRICE_UNKNOWN, "The current price is unverified.")] if use.budget_usd is not None and not price_known(j.product) else [])
                + ([copy_text(ARCHIVE_NOTE, "This is an archived listing from 2023. Check the current label, price, and offers.")] if is_archived_record(j.product.id) else [])
                + (r.expected_downsides if r else []),
                top_reviews=[matched_review(e, routine_categories=owned, locale=request_language.get() or user.locale)
                             for e in top],
                promotion=promotion_out(db, j.promotion) if j.promotion else None,
            ))
        s["outputSummary"] = f"후기 {sum(len(i.top_reviews) for i in items)}건"
    # 루틴 정보가 없어 routine 이 CHECK 이면 product 만 본다(docs/04 9절)
    hold = not any(i.fit.product in _OK and (i.fit.routine in _OK or i.fit.routine == "CHECK") for i in items)
    trace.finish()
    meta = meta.model_copy(update={"trace_id": trace.id})

    row = Recommendation(
        id=new_id("rec"), user_id=user.id,
        query={"category": body.category, "question": body.question, "limit": body.limit},
        items=[i.model_dump(by_alias=True, mode="json") for i in items], hold_suggested=hold, ai_mode=meta.mode,
    )
    db.add(row)
    db.flush()
    order = picked + [j for j in seen if all(j is not p for p in picked)]
    conditional = conditional_result(order)
    question = conditions.context_question(conditional_unknown_notes(order))
    hold_reason = (BUDGET_HOLD_REASON if not items and over_budget else HOLD_REASON) if hold else None
    if hold_reason:
        hold_reason = copy_text(hold_reason, "No products fit this budget." if hold_reason == BUDGET_HOLD_REASON
                                else "We couldn’t find a good match for you. You can hold off for now.")
    return RecommendationOut(id=row.id, items=items, hold_suggested=hold, hold_reason=hold_reason,
                             excluded=excluded, context=pick_context(use), conditional=conditional,
                             context_question=ContextQuestion.model_validate(question) if question else None, ai=meta)


def pick_context(use: conditions.UseContext) -> PickContext:
    return PickContext(
        time_of_day=TimeOfDayContext(value=use.time_of_day, source=use.time_source) if use.time_of_day else None,
        season=SeasonContext(value=use.season, source=use.season_source) if use.season else None,
        budget_usd=BudgetContext(value=use.budget_usd, source=use.budget_source) if use.budget_usd is not None else None,
    )


def price_known(p: Product) -> bool:
    """지금 가격을 아는 상품. 2023년 기록 상품의 가격은 지금 가격이 아니다."""
    return p.price_usd is not None and not p.id.startswith("prod_kaggle_")


def _first_notes(judgments: list[Judgment]) -> dict[str, conditions.ConditionalNote]:
    """기준마다 처음 본 판정(추천 순위 순). 시간과 계절은 상품마다 같고, 처음 사 보는지는 요청한 종류로 본다."""
    notes: dict[str, conditions.ConditionalNote] = {}
    for j in judgments:
        for n in j.conditional.applied + j.conditional.skipped + j.conditional.unknown:
            notes.setdefault(n.criterion_id, n)
    return notes


def conditional_unknown_notes(judgments: list[Judgment]) -> list[conditions.ConditionalNote]:
    return [n for n in _first_notes(judgments).values() if n.status == conditions.UNKNOWN]


def conditional_result(judgments: list[Judgment]) -> ConditionalResult:
    out = ConditionalResult(applied=[], skipped=[], unknown=[])
    for n in _first_notes(judgments).values():
        note = ConditionalNote(criterion_id=n.criterion_id, label=n.label, reason=n.reason)
        {conditions.APPLIED: out.applied, conditions.SKIPPED: out.skipped, conditions.UNKNOWN: out.unknown}[n.status].append(note)
    return out


def feedback(db: Session, user: User, recommendation_id: str, body: FeedbackRequest) -> FeedbackOut:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None or rec.user_id != user.id:
        raise ApiError(404, "NOT_FOUND", "추천을 찾을 수 없어요.")
    ids = {(i.get("product") or {}).get("id") for i in (rec.items or [])}
    if body.product_id not in ids:
        raise ApiError(404, "NOT_FOUND", "이 추천에 없는 상품이에요.")
    product = db.get(Product, body.product_id)
    trace = Trace(agent="twin_feedback", owner_id=user.id)
    metas: list[AiMeta] = []
    text = (body.reason_text or "").strip()
    signal_out = None
    proposed, changed = [], []
    if text:
        signal, meta = record_signal(db, user, kind=_FEEDBACK_KIND[body.action], text=text,
                                     source="RECOMMENDATION_FEEDBACK", product_id=body.product_id,
                                     recommendation_id=rec.id, trace=trace)
        metas.append(meta)
        signal_out = SignalBrief(id=signal.id, kind=signal.kind, category=signal.category,
                                 classified_by=signal.classified_by)
        twin = twin_service.get_twin_row(db, user) if allows_personalization(db, user.id) else None
        if twin is not None:
            components = set_components(db, product) if product is not None else []
            out, meta = run_task(
                "extract_criteria",
                ExtractCriteriaInput(
                    text=text, lang=detect_lang(text), context="FEEDBACK",
                    existing=twin_service.existing_for_extraction(twin_service.active_criteria(db, twin)),
                    product_category=product.category if product else None,
                    set_item_categories=[c.category for c in components],
                ),
                ExtractCriteriaOutput,
                trace=trace,
            )
            metas.append(meta)
            proposed, changed = twin_service.apply_extraction(db, twin, out, origin="FEEDBACK", source_text=text)
    elif body.action == "APPROVE":
        # "상품 페이지로 이동": 사유가 없어도 ACCEPT 한 행. 분류하지 않는다(docs/04 9절).
        # 글이 없어 text_original 과 lang 은 빈 문자열이다(관리자 신호 목록이 문자열을 받는다)
        row = Signal(id=new_id("sig"), user_id=user.id, product_id=body.product_id, kind="ACCEPT", text_original="",
                     lang="", category="OTHER", classified_by="RULE", classifier_confidence=None, competitor_id=None,
                     compare_basis=None, source="RECOMMENDATION_FEEDBACK", recommendation_id=rec.id, exposure_id=None,
                     data_label="SAMPLE" if user.is_demo else "REAL")
        db.add(row)
        db.flush()
        signal_out = SignalBrief(id=row.id, kind="ACCEPT", category="OTHER", classified_by="RULE")
    trace.finish()
    if metas:
        ai = twin_service.merge_meta(metas, trace)
    else:
        ai = AiMeta(task="recommendation_feedback", mode="FALLBACK_RULE", latency_ms=0, trace_id=trace.id)
    return FeedbackOut(signal=signal_out, proposed_criteria=proposed, changed_criteria=changed, ai=ai)
