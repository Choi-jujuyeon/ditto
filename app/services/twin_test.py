"""Twin Test. 기준: docs/04 8절, docs/03 4-3절, docs/06 3절·6절·7절.

코드가 정하는 것: 기피 성분 대조, 세트와 루틴의 중복, 혜택 금액, 영역별 단계(level), 근거 수준, 제안(suggestion).
모델(`twin_test`)은 영역별 한 문장, 근거 인용, 후회 위험 문장만 쓴다. 금액이 들어가는 BENEFIT 과 OVERLAP 은 코드 문장.

- PRODUCT_FIT: 기피 성분이 라벨에 있으면 LOW, suggestion 은 LOOK_FOR_OTHERS (T-08).
- COMBO_FIT: 같이 쓸 제품마다 DIRECT_COMBO → SIMILAR_COMBO → OFFICIAL_INFO 순서로 근거를 찾는다.
  직접 조합 후기가 없는 제품이 하나라도 있으면 noDirectReview=true, level=CHECK (T-09).
- OVERLAP: 세트 구성품의 카테고리를 루틴·보유 카테고리와 비교. 겹치면 BUY_SINGLE_INSTEAD (T-10).
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.tasks import detect_lang
from ai.tasks.twin_test import CandidateReview, DimensionInput, EvidenceQuote, TwinTestInput, TwinTestOutput
from ai.trace import Trace
from core.errors import ApiError
from core.language import copy_text, request_language
from core.ids import new_id
from db.models import Product, Promotion, TwinTest, User
from schemas.common import AiMeta
from schemas.reco import Evidence, TwinTestDimension, TwinTestList, TwinTestOut, TwinTestRequest, TwinTestResult
from services import conditions, pricing
from services.fit import (
    MATCH,
    CONFLICT,
    Judgment,
    active_promotion,
    judge,
    load_fit_inputs,
    owned_categories,
    product_partner,
    rating_outcome,
    routine_partners,
)
from services.products import brief, catalog_product, catalog_scope
from services.reviews import ReviewEvidence, find_evidence
from services.routine import routine_rows
from services.twin import category_word, criteria_for_user, ingredient_word, josa, value_label

REVIEW_BASED_KEYS = ("COMBO_FIT", "LIFESTYLE_FIT")


def _evidence(ev: ReviewEvidence) -> Evidence:
    return Evidence(level=ev.level, review_id=ev.review.id, quote=ev.quote or None, quote_verified=ev.quote_verified)


def _labels(items, outcome: str) -> list[str]:
    return [i.label for i in items if i.outcome == outcome]


def _lang(user: User, question: str | None) -> str:
    if language := request_language.get():
        return language
    if question and question.strip():
        return detect_lang(question)
    return "ko" if user.locale == "ko" else "en"


class _Dim:
    """코드 판정 한 영역. 모델 입력과 최종 응답을 같이 만든다."""

    def __init__(self, key: str, level: str, summary: str, *, matched: int | None = None,
                 conflicts: int | None = None, evidence: list[ReviewEvidence] | None = None,
                 notes: list[Evidence] | None = None, no_direct: bool | None = None,
                 matched_labels: list[str] | None = None, conflict_labels: list[str] | None = None) -> None:
        self.key = key
        self.level = level
        self.summary = summary
        self.matched = matched
        self.conflicts = conflicts
        self.evidence = [e for e in (evidence or []) if e.quote_verified]
        self.notes = notes or []
        self.no_direct = no_direct
        self.matched_labels = matched_labels or []
        self.conflict_labels = conflict_labels or []

    def task_input(self) -> DimensionInput:
        return DimensionInput(
            key=self.key, level=self.level, matched_labels=self.matched_labels, conflict_labels=self.conflict_labels,
            no_direct_review=bool(self.no_direct), default_summary=self.summary,
            default_evidence=[EvidenceQuote(review_id=e.review.id, quote=e.quote) for e in self.evidence],
            candidates=[CandidateReview(review_id=e.review.id, text=e.review.text_original or "") for e in self.evidence],
        )


def _product_dim(db: Session, j: Judgment, criteria) -> _Dim:
    items = j.area_items("product")
    level = "LOW" if j.avoided else j.level("product")
    if j.avoided:
        names = ", ".join(ingredient_word(a) for a in j.avoided)
        summary = copy_text(f"피하는 성분인 {josa(names, "이", "가")} 전성분에 있어요.", f"The label lists an ingredient you avoid: {names}.")
    elif j.possibly_avoided:
        level = "CHECK"
        summary = copy_text("선택한 옵션에서 성분을 다시 확인해 주세요. 함유 가능 표시: ", "Check the label for your specific variant. It may contain: ") + ", ".join(j.possibly_avoided)
    elif j.unresolved_avoid:
        level = "CHECK"
        summary = copy_text("성분표의 구분이 불명확해서 기피 성분은 제품 라벨 확인이 필요해요.", "The available list is unclear. Check the product label for ingredients you avoid.")
    elif items:
        good, bad = _labels(items, MATCH), _labels(items, CONFLICT)
        summary = (copy_text("맞는 점: ", "Matches your preferences: ") + ", ".join(good) + "." if good else copy_text("맞는 점을 찾지 못했어요.", "We found no matches with your preferences."))
        if bad:
            summary += copy_text(" 걸리는 점: ", " Worth a closer look: ") + ", ".join(bad) + "."
    else:
        summary = copy_text("판단할 기준이 아직 적어요. 내 Twin에 기준을 더해 주세요.", "Add a few preferences to your Twin for a more useful comparison.")
    evidence = [e for e in find_evidence(db, j.product.id, criteria=criteria, limit=3) if e.matched][:2]
    return _Dim("PRODUCT_FIT", level, summary, matched=len(_labels(items, MATCH)),
                conflicts=len(_labels(items, CONFLICT)), evidence=evidence,
                matched_labels=_labels(items, MATCH), conflict_labels=_labels(items, CONFLICT))


def _combo_dim(db: Session, j: Judgment, criteria) -> _Dim | None:
    if not j.combos:
        return None
    lacking = [c for c in j.combos if c.level != "DIRECT_COMBO"]
    no_direct = bool(lacking)
    evidence: list[ReviewEvidence] = []
    notes: list[Evidence] = []
    for combo in j.combos:
        if combo.level == "NONE":
            continue
        found = find_evidence(db, j.product.id, criteria=criteria, partners=[combo.partner], limit=2,
                              levels=[combo.level])
        evidence.extend(found)
    if no_direct and j.product.usage_note:
        notes.append(Evidence(level="OFFICIAL_INFO", quote_verified=False, note=j.product.usage_note))
    names = ", ".join(c.partner.name for c in lacking) if lacking else ""
    if no_direct:
        level = "CHECK"
        summary = copy_text(f"{josa(j.product.name or "", "과", "와")} {josa(names, "을", "를")} 같이 쓴 후기는 아직 없어요.", f"We have no reviews of {j.product.name} used with {names}.")
        if any(c.level == "SIMILAR_COMBO" for c in lacking):
            summary += copy_text(" 비슷한 제품과 같이 쓴 후기만 있어요.", " The available reviews describe similar combinations.")
    else:
        worst = min((c.avg_rating or 0) for c in j.combos)
        level = "HIGH" if worst >= 4 else "MEDIUM" if worst >= 3 else "LOW"
        summary = copy_text("같이 쓴 후기가 있어요: ", "Reviewers used it with: ") + ", ".join(c.partner.name for c in j.combos) + "."
    return _Dim("COMBO_FIT", level, summary, evidence=evidence, notes=notes, no_direct=no_direct,
                matched=sum(1 for c in j.combos if c.level == "DIRECT_COMBO"), conflicts=None)


def _lifestyle_dim(db: Session, j: Judgment, criteria) -> _Dim | None:
    layering = next((c for c in criteria if c.key == "layering_frequency"), None)
    if layering is None:
        return None
    daily = layering.value == "daily"
    found = [e for e in find_evidence(db, j.product.id, criteria=criteria, limit=0)
             if (e.review.reviewer_attrs or {}).get("layersDaily") == daily]
    judged = rating_outcome([e.review.rating for e in found if e.review.rating is not None])
    label = value_label("layering_frequency", layering.value)
    if judged is None:
        return _Dim("LIFESTYLE_FIT", "CHECK", copy_text(f"{label}하는 사람의 후기가 아직 없어요.", f"We have no reviews for this routine: {label}."))
    level = {"MATCH": "HIGH", "CONFLICT": "LOW"}.get(judged[0], "MEDIUM")
    summary = {
        "HIGH": copy_text(f"{label}하는 사람의 후기 평이 좋은 편이에요.", f"Reviews for this routine are generally positive: {label}."),
        "LOW": copy_text(f"{label}하는 사람의 후기 평이 낮은 편이에요.", f"Reviews for this routine are generally negative: {label}."),
    }.get(level, copy_text(f"{label}하는 사람의 후기 평이 엇갈려요.", f"Reviews for this routine are mixed: {label}."))
    return _Dim("LIFESTYLE_FIT", level, summary, evidence=found[:2], matched_labels=[label])


def _overlap_dim(j: Judgment, owned: set[str], kind: str) -> _Dim | None:
    if j.components:
        if j.overlap:
            names = ", ".join(f"{category_word(p.category)}({p.name})" for p in j.overlap)
            return _Dim("OVERLAP", "LOW", copy_text(f"구성품 중 {josa(names, "은", "는")} 이미 가진 것과 겹쳐요.", f"These items overlap with products you already own: {names}."),
                        matched=0, conflicts=len(j.overlap), conflict_labels=[category_word(p.category) for p in j.overlap])
        return _Dim("OVERLAP", "HIGH", copy_text("가진 제품과 겹치는 구성품이 없어요.", "None of the items overlap with products you own."), matched=len(j.components), conflicts=0)
    if j.product.category in owned:
        word = category_word(j.product.category)
        return _Dim("OVERLAP", "MEDIUM", copy_text(f"이미 {josa(word, "을", "를")} 갖고 있어요. 다 쓰고 바꿀 때 사도 돼요.", f"Your routine already includes this category ({word}). Consider waiting until you need a replacement."), conflicts=1)
    if kind == "SET":
        return _Dim("OVERLAP", "CHECK", copy_text("세트 구성품 정보가 없어요.", "The set contents are unavailable."))
    return None


def _benefit_dim(db: Session, j: Judgment, owned: set[str], criteria, kind: str) -> _Dim | None:
    if kind not in ("SET", "PROMOTION") and j.promotion is None and not j.components:
        return None
    if j.product.id.startswith("prod_kaggle_"):
        return _Dim("BENEFIT", "CHECK", copy_text("이 상품의 가격은 2023년 자료예요. 현재 가격과 혜택은 확인이 필요해요.", "This price is from 2023. Check the retailer for current prices and offers."))
    summary = pricing.describe_offer(j.offer)
    items = j.area_items("benefit")
    level = "HIGH" if (j.offer.saving > 0 or j.offer.gift_text) else "MEDIUM"
    if any(i.outcome == CONFLICT for i in items):
        level = "LOW"
    if j.components:
        calc = pricing.calc_set(j.offer, j.components, owned)
        summary += " " + pricing.describe_set(calc)
        if calc.overlap_names and calc.needed_ids and calc.needed_total < calc.set_final:
            level = "LOW"
    if j.promotion is not None and j.promotion.sample_options:
        avoid = [str(c.value) for c in criteria if c.key == "avoid_ingredient" and c.required]
        from ai.guards import find_avoided_ingredients  # 라벨 대조

        for pid in j.promotion.sample_options:
            sample = db.get(Product, pid)
            if sample is None:
                continue
            hit = find_avoided_ingredients(avoid, sample.full_ingredients or "")
            if hit:
                summary += copy_text(f" 샘플 중 {josa(sample.name or "", "은", "는")} {', '.join(ingredient_word(h) for h in hit)} 때문에 권하지 않아요.", f" The {sample.name} sample lists {', '.join(hit)}, which you avoid.")
    return _Dim("BENEFIT", level, summary, matched=len(_labels(items, MATCH)), conflicts=len(_labels(items, CONFLICT)),
                matched_labels=_labels(items, MATCH), conflict_labels=_labels(items, CONFLICT))


def _risks(j: Judgment, dims: dict[str, _Dim]) -> list[str]:
    risks = []
    if j.avoided:
        risks.append(copy_text("피하는 성분이 들어 있어요.", "The label lists an ingredient you avoid."))
    if j.overlap:
        risks.append(copy_text("이미 가진 " + josa(", ".join(category_word(p.category) for p in j.overlap), "을", "를") + " 또 사게 돼요.", "Duplicates items you already own: " + ", ".join(category_word(p.category) for p in j.overlap) + "."))
    combo = dims.get("COMBO_FIT")
    if combo is not None and combo.no_direct:
        risks.append(copy_text("같이 쓴 후기가 없어 실제로 써 봐야 알 수 있어요.", "No reviews describe this exact combination, so its feel when layered is uncertain."))
    if dims["PRODUCT_FIT"].level == "LOW" and not j.avoided:
        risks.append(copy_text("Twin 기준과 맞지 않는 점이 많아요.", "Several details conflict with your preferences."))
    return risks


def _suggestion(j: Judgment, dims: dict[str, _Dim]) -> str:
    if j.avoided:
        return "LOOK_FOR_OTHERS"
    if j.possibly_avoided or j.unresolved_avoid:
        return "HOLD"
    if j.components and j.overlap:
        return "BUY_SINGLE_INSTEAD"
    if dims["PRODUCT_FIT"].level == "LOW":
        return "LOOK_FOR_OTHERS"
    if any(dims[k].level == "LOW" for k in ("COMBO_FIT", "LIFESTYLE_FIT") if k in dims):
        return "HOLD"
    return "BUY"


def _alternatives(db: Session, j: Judgment, suggestion: str, criteria, routine, context=None) -> list[str]:
    if suggestion == "BUY_SINGLE_INSTEAD":
        return [p.id for p in j.components if p not in j.overlap]
    if suggestion != "LOOK_FOR_OTHERS":
        return []
    category = j.product.category
    others = list(db.scalars(select(Product).where(catalog_scope(), Product.category == category, Product.id != j.product.id)))
    inputs = load_fit_inputs(db, [p.id for p in others], criteria)
    scored = []
    for p in others:
        other = judge(db, p, criteria=criteria, routine=routine, partners=[], inputs=inputs[p.id], context=context)
        if other.avoided or other.possibly_avoided or other.unresolved_avoid:
            continue
        scored.append((-other.area_score("product"), p.price_usd or 0, p.id))
    return [pid for _, _, pid in sorted(scored)[:2]]


def run_test(db: Session, user: User, body: TwinTestRequest) -> TwinTestOut:
    product = catalog_product(db, body.product_id)
    if product is None:
        raise ApiError(404, "NOT_FOUND", "상품을 찾을 수 없어요.")
    trace = Trace(agent="twin_test", owner_id=user.id)
    criteria = criteria_for_user(db, user)
    routine = routine_rows(db, user.id)
    owned = owned_categories(criteria, routine)
    routine_product_ids = {r.product_id for r in routine if r.product_id}

    with trace.step("tool", "get_routine") as s:
        partners = None
        if body.with_product_ids:
            found = {p.id: p for p in db.scalars(select(Product).where(catalog_scope(), Product.id.in_(body.with_product_ids)))}
            missing = [pid for pid in body.with_product_ids if pid not in found]
            if missing:
                raise ApiError(404, "NOT_FOUND", "같이 쓸 상품을 찾을 수 없어요.", details={"productIds": missing})
            partners = [product_partner(found[pid], in_routine=pid in routine_product_ids)
                        for pid in body.with_product_ids if pid != product.id]
        elif body.kind in ("COMBINATION", "ROUTINE"):
            partners = [p for p in routine_partners(db, routine) if p.category != product.category]
        else:
            partners = []
        s["outputSummary"] = f"같이 쓸 제품 {len(partners)}건"

    promotion: Promotion | None = None
    if body.promotion_id:
        promotion = db.get(Promotion, body.promotion_id)
        if promotion is None or promotion.product_id != product.id:
            raise ApiError(404, "NOT_FOUND", "이 상품의 혜택을 찾을 수 없어요.")
    elif body.kind in ("SET", "PROMOTION"):
        promotion = active_promotion(db, product.id)

    with trace.step("tool", "check_label") as s:
        use = conditions.build_context(product.category, question=body.question,
                                       first_time_categories=user.first_time_categories)
        j = judge(db, product, criteria=criteria, routine=routine, partners=partners, promotion=promotion, context=use)
        s["outputSummary"] = f"기피 성분 {len(j.avoided)}건"

    with trace.step("tool", "find_reviews") as s:
        dims: dict[str, _Dim] = {"PRODUCT_FIT": _product_dim(db, j, criteria)}
        for d in (_combo_dim(db, j, criteria),
                  _lifestyle_dim(db, j, criteria) if body.kind in ("PRODUCT", "COMBINATION", "ROUTINE") else None):
            if d is not None:
                dims[d.key] = d
        s["outputSummary"] = f"근거 후기 {sum(len(d.evidence) for d in dims.values())}건"
    with trace.step("tool", "calc_offer") as s:
        for d in (_overlap_dim(j, owned, body.kind), _benefit_dim(db, j, owned, criteria, body.kind)):
            if d is not None:
                dims[d.key] = d
        s["outputSummary"] = f"영역 {len(dims)}개"

    risks = _risks(j, dims)
    dims["REGRET_RISK"] = _Dim("REGRET_RISK", "HIGH" if not risks else "MEDIUM" if len(risks) == 1 else "LOW",
                               risks[0] if risks else copy_text("크게 걸리는 점은 찾지 못했어요.", "We found no major conflicts with your saved preferences."))
    suggestion = _suggestion(j, dims)
    alternatives = _alternatives(db, j, suggestion, criteria, routine, use)

    lang = _lang(user, body.question)
    out, meta = run_task(
        "twin_test",
        TwinTestInput(kind=body.kind, product_name=product.name or product.id,
                      with_names=[p.name for p in (partners or [])], question=body.question, lang=lang,
                      dimensions=[d.task_input() for d in dims.values()], default_regret_risks=risks),
        TwinTestOutput,
        trace=trace,
    )
    by_key = {d.key: d for d in out.dimensions}
    result_dims: list[TwinTestDimension] = []
    for key, d in dims.items():
        written = by_key.get(key)
        ev_by_id = {e.review.id: e for e in d.evidence}
        evidence = []
        for q in (written.evidence if written else []):
            src = ev_by_id.get(q.review_id)
            if src is not None:
                evidence.append(Evidence(level=src.level, review_id=q.review_id, quote=q.quote, quote_verified=True))
        level = d.level
        if key in REVIEW_BASED_KEYS and not evidence:
            level = "CHECK"  # 후기로만 판단하는 영역인데 남은 인용이 없으면 판단을 낮춘다(docs/06 6절)
        result_dims.append(TwinTestDimension(
            key=key, level=level, matched=d.matched, conflicts=d.conflicts,
            summary=(written.summary if written else d.summary), evidence=evidence + d.notes,
            no_direct_review=d.no_direct,
        ))
    result = TwinTestResult(dimensions=result_dims, regret_risks=out.regret_risks, suggestion=suggestion,
                            alternatives=alternatives)
    trace.finish()

    row = TwinTest(
        id=new_id("tst"), user_id=user.id, kind=body.kind,
        target={"productId": product.id, "withProductIds": list(body.with_product_ids or []),
                "promotionId": promotion.id if promotion else None},
        result=result.model_dump(by_alias=True, mode="json"), ai_mode=meta.mode, trace_id=trace.id,
    )
    db.add(row)
    db.flush()
    return TwinTestOut(id=row.id, kind=body.kind, product=brief(product), result=result, ai=meta,
                       created_at=datetime.now(timezone.utc))


def _out(db: Session, row: TwinTest) -> TwinTestOut:
    product = catalog_product(db, (row.target or {}).get("productId"))
    if product is None:
        raise ApiError(404, "NOT_FOUND", "테스트한 상품을 찾을 수 없어요.")
    meta = AiMeta(task="twin_test", mode=row.ai_mode or "FALLBACK_RULE", latency_ms=0, trace_id=row.trace_id)
    return TwinTestOut(id=row.id, kind=row.kind, product=brief(product),
                       result=TwinTestResult.model_validate(row.result or {}), ai=meta, created_at=row.created_at)


def list_tests(db: Session, user: User, limit: int) -> TwinTestList:
    rows = db.scalars(select(TwinTest).where(TwinTest.user_id == user.id, TwinTest.target["productId"].astext.in_(
        select(Product.id).where(catalog_scope())))
                      .order_by(TwinTest.created_at.desc(), TwinTest.id.desc()).limit(limit))
    return TwinTestList(items=[_out(db, r) for r in rows])


def get_test(db: Session, user: User, test_id: str) -> TwinTestOut:
    row = db.get(TwinTest, test_id)
    if row is None or row.user_id != user.id:
        raise ApiError(404, "NOT_FOUND", "테스트를 찾을 수 없어요.")
    return _out(db, row)
