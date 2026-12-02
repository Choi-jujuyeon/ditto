"""Twin 검증. 기준: docs/04 5절, docs/03 3-4절, docs/06 3절 `predict_choice`, 6절 "예상 먼저".

- 세션을 만들 때 문항마다 Twin의 예상(`predict_choice`)을 먼저 저장한다(predicted_at). 응답에는 넣지 않는다.
- 답을 받을 때 예상 시각이 응답 시각보다 앞서는지 DB 값으로 확인한다. 이미 답한 문항이면 409.
- HOLDOUT 은 이 Twin이 어떤 세션에서도 본 적 없는 재검증용 문항에서만 뽑는다. 남은 문항이 없으면 409.
  CALIBRATION 은 본 적 없는 보정용 문항을 먼저 뽑고, 모자라면 오래전에 본 것부터 다시 쓴다.
- 불일치 이유는 `extract_criteria`로 기준 변경을 제안한다(origin=VALIDATION, 확인 전).

예상의 입력(코드): 판단에 쓰는 기준(확인한 것과 required), 루틴의 카테고리, 선택지마다 구성·혜택 종류·가격·
기피 성분 대조. "구매하지 않음" 선택지(상품도 혜택도 없는 것)는 선택지에서 빼고, 예상이 NONE 이면 그 키로 저장한다.
가격은 상품 정가이고, 할인 선택지는 문항 글의 할인율(시드 값)을 코드가 적용한다.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.guards import find_avoided_ingredients
from ai.tasks import detect_lang
from ai.tasks.extract_criteria import ExtractCriteriaInput, ExtractCriteriaOutput
from ai.tasks.predict_choice import (
    NONE_KEY,
    ChoiceMember,
    ChoiceOption,
    MemberCriterion,
    PredictChoiceInput,
    PredictChoiceOutput,
)
from ai.trace import Trace
from core.errors import ApiError
from core.ids import new_id
from db.models import Product, Promotion, Twin, User, ValidationItem, ValidationQuestion, ValidationSession
from schemas.twin import Score
from schemas.validation import (
    AnswerOut,
    ItemOut,
    MismatchOut,
    OptionOut,
    SessionBrief,
    SessionCreated,
    SessionProgress,
    SessionSummary,
    ValidationSummary,
    VersionScore,
)
from services import twin as twin_service
from services.fit import set_components
from services.routine import routine_rows

_PCT_RE = re.compile(r"(\d{1,2})\s*%")


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- 예상 (predict_choice 입력 만들기)


def _is_none_option(opt: dict) -> bool:
    return not opt.get("productId") and not opt.get("promotionType")


def _price(product: Product | None, opt: dict) -> float | None:
    if product is None or product.price_usd is None:
        return None
    price = Decimal(product.price_usd)
    if opt.get("promotionType") in ("DISCOUNT", "BUNDLE_DISCOUNT"):
        m = _PCT_RE.search(opt.get("label") or "")
        if m:
            price = price * (Decimal(100) - Decimal(m.group(1))) / Decimal(100)
    return float(price.quantize(Decimal("0.01")))


def _choice_options(db: Session, question: ValidationQuestion, avoid: list[str]) -> list[ChoiceOption]:
    out = []
    raw = [o for o in (question.options or []) if not _is_none_option(o)]
    priced: dict[str, float | None] = {}
    products: dict[str, Product | None] = {}
    for o in raw:
        product = db.get(Product, o["productId"]) if o.get("productId") else None
        products[o["key"]] = product
        priced[o["key"]] = _price(product, o)
    known = [p for p in priced.values() if p is not None]
    fallback_price = max(known) if known else 0.0  # 값을 모르면 가장 싸 보이지 않게 둔다
    for o in raw:
        product = products[o["key"]]
        pieces = (set_components(db, product) or [product]) if product is not None else []
        categories = sorted({p.category for p in pieces if p.category})
        blocked = any(find_avoided_ingredients(avoid, p.full_ingredients or "") for p in pieces)
        samples: list[Product] = []
        if o.get("promotionType") == "SAMPLE_CHOICE" and product is not None:
            promo = db.scalar(select(Promotion).where(Promotion.product_id == product.id,
                                                      Promotion.type == "SAMPLE_CHOICE",
                                                      Promotion.experiment_id.is_(None)).order_by(Promotion.id))
            ids = list(promo.sample_options or []) if promo is not None else []
            samples = [s for s in (db.get(Product, i) for i in ids) if s is not None]
        ok = sum(1 for s in samples if not find_avoided_ingredients(avoid, s.full_ingredients or ""))
        out.append(ChoiceOption(
            key=o["key"], composition=o.get("label") or "", promotion_type=o.get("promotionType") or "",
            benefit_text=o.get("label") or "",
            price_usd=priced[o["key"]] if priced[o["key"]] is not None else fallback_price,
            includes_categories=categories, blocked_by_required=blocked,
            samples_total=len(samples), samples_ok=ok,
        ))
    return out


def _member(db: Session, user: User, criteria) -> tuple[ChoiceMember, list[str]]:
    routine = [r.category for r in routine_rows(db, user.id) if r.category and r.status != "STOPPED"]
    crits = [MemberCriterion(key=c.key, value=c.value, required=bool(c.required)) for c in criteria]
    avoid = [str(c.value) for c in criteria if c.key == "avoid_ingredient" and c.required]
    return ChoiceMember(label="내 Twin", type="실제 Twin", criteria=crits, routine=routine), avoid


def _predict(db: Session, user: User, question: ValidationQuestion, trace: Trace) -> tuple[str, str, str]:
    criteria = twin_service.criteria_for_user(db, user)
    member, avoid = _member(db, user, criteria)
    options = _choice_options(db, question, avoid)
    out, meta = run_task("predict_choice", PredictChoiceInput(member=member, options=options),
                         PredictChoiceOutput, trace=trace)
    keys = {o["key"] for o in (question.options or [])}
    none_key = next((o["key"] for o in (question.options or []) if _is_none_option(o)), NONE_KEY)
    key = out.option_key if out.option_key in keys else none_key
    return key, out.reason, meta.mode


# ---------------------------------------------------------------- 세션


def _sessions(db: Session, twin: Twin) -> list[ValidationSession]:
    return list(db.scalars(select(ValidationSession).where(ValidationSession.twin_id == twin.id)
                           .order_by(ValidationSession.created_at, ValidationSession.id)))


def _seen_questions(db: Session, twin: Twin) -> dict[str, datetime]:
    """이 Twin이 본 문항과 마지막으로 본 시각."""
    rows = db.execute(
        select(ValidationItem.question_id, ValidationItem.created_at)
        .join(ValidationSession, ValidationSession.id == ValidationItem.session_id)
        .where(ValidationSession.twin_id == twin.id)
    ).all()
    seen: dict[str, datetime] = {}
    for qid, at in rows:
        if qid not in seen or at > seen[qid]:
            seen[qid] = at
    return seen


def create_session(db: Session, user: User, kind: str, count: int) -> SessionCreated:
    twin = twin_service.require_twin(db, user)
    pool = list(db.scalars(select(ValidationQuestion).where(ValidationQuestion.pool == kind)
                           .order_by(ValidationQuestion.id)))
    seen = _seen_questions(db, twin)
    fresh = [q for q in pool if q.id not in seen]
    if kind == "HOLDOUT":
        picked = fresh[:count]
        if not picked:
            raise ApiError(409, "CONFLICT", "남은 재검증 문항이 없어요.")
    else:
        old = sorted((q for q in pool if q.id in seen), key=lambda q: (seen[q.id], q.id))
        picked = (fresh + old)[:count]
        if not picked:
            raise ApiError(409, "CONFLICT", "보정용 문항이 없어요.")

    trace = Trace(agent="twin_validation", owner_id=user.id)
    session = ValidationSession(id=new_id("vss"), twin_id=twin.id, kind=kind, twin_version=twin.version or 1,
                                total=len(picked), match_count=0, completed_at=None)
    db.add(session)
    db.flush()
    items: list[ItemOut] = []
    for q in picked:
        key, reason, mode = _predict(db, user, q, trace)
        row = ValidationItem(id=new_id("vit"), session_id=session.id, question_id=q.id, predicted_option=key,
                             predicted_reason=reason, predicted_at=_now(), predicted_mode=mode)
        db.add(row)
        items.append(ItemOut(id=row.id, prompt=q.prompt or "",
                             options=[OptionOut(key=o["key"], label=o.get("label") or "") for o in (q.options or [])]))
    db.flush()
    trace.finish()
    return SessionCreated(
        session=SessionBrief(id=session.id, kind=kind, total=session.total, twin_version=session.twin_version),
        items=items,
    )


def _own_item(db: Session, user: User, item_id: str, *, lock: bool = False
              ) -> tuple[Twin, ValidationSession, ValidationItem, ValidationQuestion]:
    twin = twin_service.require_twin(db, user)
    stmt = select(ValidationItem).where(ValidationItem.id == item_id)
    if lock:
        stmt = stmt.with_for_update()
    item = db.scalar(stmt)
    session = db.get(ValidationSession, item.session_id) if item is not None else None
    if item is None or session is None or session.twin_id != twin.id:
        raise ApiError(404, "NOT_FOUND", "문항을 찾을 수 없어요.")
    question = db.get(ValidationQuestion, item.question_id)
    if question is None:
        raise ApiError(404, "NOT_FOUND", "문항을 찾을 수 없어요.")
    return twin, session, item, question


def _progress(db: Session, session: ValidationSession) -> SessionProgress:
    rows = list(db.scalars(select(ValidationItem).where(ValidationItem.session_id == session.id)))
    answered = [r for r in rows if r.actual_option is not None]
    return SessionProgress(total=session.total or len(rows), answered=len(answered),
                           match_count=sum(1 for r in answered if r.actual_option == r.predicted_option))


def answer(db: Session, user: User, item_id: str, option_key: str) -> AnswerOut:
    _, session, item, question = _own_item(db, user, item_id, lock=True)
    if item.actual_option is not None:
        raise ApiError(409, "CONFLICT", "이미 답한 문항이에요.")
    keys = {o["key"] for o in (question.options or [])}
    if option_key not in keys:
        raise ApiError(422, "VALIDATION_ERROR", "문항에 없는 선택지예요.", details={"optionKey": option_key})
    answered_at = _now()
    # 예상 먼저: 예상이 저장돼 있고 응답 시각보다 앞서야 한다(docs/06 6절)
    if item.predicted_at is None or item.predicted_option is None:
        raise ApiError(409, "CONFLICT", "Twin의 예상이 아직 없어요.")
    if answered_at <= item.predicted_at:
        answered_at = item.predicted_at + timedelta(microseconds=1)
    item.actual_option = option_key
    item.answered_at = answered_at
    db.flush()
    progress = _progress(db, session)
    session.match_count = progress.match_count
    if progress.answered >= progress.total and session.completed_at is None:
        session.completed_at = _now()
    db.flush()
    return AnswerOut(
        predicted_option_key=item.predicted_option, predicted_reason=item.predicted_reason or "",
        predicted_at=item.predicted_at, answered_at=item.answered_at,
        match=item.actual_option == item.predicted_option, session=progress,
    )


def mismatch_reason(db: Session, user: User, item_id: str, text: str) -> MismatchOut:
    twin, _, item, _ = _own_item(db, user, item_id)
    if item.actual_option is None:
        raise ApiError(409, "CONFLICT", "먼저 답해 주세요.")
    if item.actual_option == item.predicted_option:
        raise ApiError(409, "CONFLICT", "예상과 같은 문항이에요. 불일치한 문항에서만 이유를 받아요.")
    text = text.strip()
    if not text:
        raise ApiError(422, "VALIDATION_ERROR", "이유를 적어 주세요.")
    item.mismatch_reason = text
    trace = Trace(agent="twin_validation", owner_id=user.id)
    out, meta = run_task(
        "extract_criteria",
        ExtractCriteriaInput(text=text, lang=detect_lang(text), context="VALIDATION",
                             existing=twin_service.existing_for_extraction(twin_service.active_criteria(db, twin))),
        ExtractCriteriaOutput,
        trace=trace,
    )
    proposed, changed = twin_service.apply_extraction(db, twin, out, origin="VALIDATION", source_text=text)
    trace.finish()
    return MismatchOut(proposed_criteria=proposed, changed_criteria=changed,
                       ai=meta.model_copy(update={"trace_id": trace.id}))


# ---------------------------------------------------------------- 요약


def scores(db: Session, twin: Twin) -> tuple[Score, Score, list[VersionScore], list[SessionSummary]]:
    """답한 문항 기준의 일치 수. 종류별 합계, Twin 버전별 비교, 세션 목록(최근 것 먼저)."""
    sessions = _sessions(db, twin)
    by_kind = {"CALIBRATION": [0, 0], "HOLDOUT": [0, 0]}
    by_version: dict[tuple[int, str], list[int]] = {}
    summaries = []
    for s in sessions:
        rows = list(db.scalars(select(ValidationItem).where(ValidationItem.session_id == s.id)))
        answered = [r for r in rows if r.actual_option is not None]
        match = sum(1 for r in answered if r.actual_option == r.predicted_option)
        kind = s.kind if s.kind in by_kind else "CALIBRATION"
        by_kind[kind][0] += len(answered)
        by_kind[kind][1] += match
        v = by_version.setdefault((s.twin_version or 1, kind), [0, 0])
        v[0] += len(answered)
        v[1] += match
        summaries.append(SessionSummary(id=s.id, kind=kind, total=s.total or len(rows), match_count=match,
                                        completed_at=s.completed_at))
    versions = [VersionScore(twin_version=v, kind=k, total=t, match=m)
                for (v, k), (t, m) in sorted(by_version.items())]
    return (Score(total=by_kind["CALIBRATION"][0], match=by_kind["CALIBRATION"][1]),
            Score(total=by_kind["HOLDOUT"][0], match=by_kind["HOLDOUT"][1]),
            versions, list(reversed(summaries)))


def summary(db: Session, user: User) -> ValidationSummary:
    twin = twin_service.require_twin(db, user)
    calibration, holdout, versions, sessions = scores(db, twin)
    return ValidationSummary(calibration=calibration, holdout=holdout, by_version=versions, sessions=sessions)
