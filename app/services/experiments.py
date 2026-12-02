"""실험과 소비자 선택지. 기준: docs/06 4-6절, docs/05 6절, docs/04 10절.

- `create_experiment`: 8단계 승인 때 한 트랜잭션에서 실험용 프로모션, ACTIVE 실험, 대상 사용자의 노출,
  감사 기록을 만든다.
- 대상: 대상 조건에 맞고 experiment 동의가 있는 USER. 사유 조건(signalCategories)은 집계와 같이
  기간 안의 가장 최근 보류·반려 신호로 본다. 신호가 없는 사용자는 사유 조건에 들지 않는다.
- Twin 판단: Twin의 required 기준(기피 성분)과 선택지를 코드로 대조한다. 모든 선택지가 걸리면 SUPPRESSED.
- 실험 응답의 사유는 services/signals.record_signal 로 분류해 signals 에 source=OFFER_RESPONSE,
  exposure_id 를 채워 저장한다.
- 관리자 응답에는 가명만 넣는다.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, not_, or_, select
from sqlalchemy.orm import Session

from ai.guards import find_avoided_ingredients, normalize_text
from core.errors import ApiError
from core.ids import new_id
from db.models import (
    AuditLog,
    Consent,
    Experiment,
    ExperimentExposure,
    Product,
    Promotion,
    RoutineItem,
    Signal,
    Twin,
    TwinCriterion,
    User,
)
from db.models import Mission as MissionRow
from db.models import Strategy as StrategyRow
from schemas.admin import SegmentFilter
from schemas.mission import Experiment as ExperimentOut
from schemas.mission import ExperimentCounts, HeldReason
from schemas.offer import Offer, OfferList, OfferRespondRequest, OfferRespondResponse, OfferSignal, SampleOption, TwinCheck
from schemas.offer import TwinConflict
from services import products, signals

HOLD_KINDS = ("HOLD", "REJECT")
WEEKS = 4
SAMPLE_QUOTES = 3
INGREDIENT_NAMES_KO = {"fragrance": "향료"}
REASON_LINES = {
    "FIT_ANXIETY": "안 맞을까 걱정된다고 하셨죠.",
    "COMBO_CONCERN": "지금 쓰는 제품과 같이 쓸 때가 걱정된다고 하셨죠.",
    "ALREADY_OWNED": "비슷한 제품이 이미 있다고 하셨죠.",
    "SIZE": "처음 써 보기에는 양이 많다고 하셨죠.",
}
STATUS_MOVES = {
    "ACTIVE": {"PAUSED", "ENDED"},
    "PAUSED": {"ACTIVE", "ENDED"},
    "NEEDS_RECHECK": {"ENDED"},  # 다시 여는 것은 재검토(recheck, M5)로만
    "ENDED": set(),
}
# 재검토(POST /experiments/{id}/recheck): NEEDS_RECHECK 에서만
RECHECK_MOVES = {"KEEP": "ACTIVE", "REOPEN": "PAUSED"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- 대상 (count_eligible)


def _latest_hold_category(db: Session, user_ids: list[str], since: datetime) -> dict[str, str]:
    rows = db.execute(
        select(Signal.user_id, Signal.category, Signal.created_at, Signal.id)
        .where(Signal.user_id.in_(user_ids), Signal.kind.in_(HOLD_KINDS), Signal.created_at >= since)
    ).all()
    latest: dict[str, tuple] = {}
    for uid, cat, created, sid in rows:
        cur = latest.get(uid)
        if cur is None or (created, sid) > cur[:2]:
            latest[uid] = (created, sid, cat)
    return {uid: v[2] for uid, v in latest.items()}


def eligible_user_ids(db: Session, target: SegmentFilter, user_id: str | None = None) -> list[str]:
    """대상 조건에 맞고 experiment 동의가 있는 USER 의 ID. user_id 를 주면 그 사람만 본다."""
    conds = [User.role == "USER", Consent.experiment.is_(True)]
    if user_id:
        conds.append(User.id == user_id)
    if target.country:
        conds.append(User.country == target.country)
    if target.first_time_buyer is not None:
        if target.category:
            has = User.first_time_categories.contains([target.category])
        else:
            has = func.jsonb_array_length(User.first_time_categories) > 0
        conds.append(has if target.first_time_buyer else or_(User.first_time_categories.is_(None), not_(has)))
    if target.owns_category:
        conds.append(User.id.in_(select(RoutineItem.user_id).where(
            RoutineItem.category == target.owns_category,
            or_(RoutineItem.status.is_(None), RoutineItem.status != "STOPPED"))))
    ids = [r[0] for r in db.execute(select(User.id).join(Consent, Consent.user_id == User.id).where(*conds)
                                    .order_by(User.id)).all()]
    if target.signal_categories and ids:
        latest = _latest_hold_category(db, ids, _now() - timedelta(weeks=WEEKS))
        allowed = set(target.signal_categories)
        ids = [uid for uid in ids if latest.get(uid) in allowed]
    return ids


# ---------------------------------------------------------------- Twin 판단


def _required_avoid(db: Session, user_id: str) -> list[tuple[str, str]]:
    twin = db.scalars(select(Twin).where(Twin.user_id == user_id)).first()
    if twin is None:
        return []
    rows = db.scalars(select(TwinCriterion).where(
        TwinCriterion.twin_id == twin.id, TwinCriterion.required.is_(True), TwinCriterion.active.is_not(False),
        TwinCriterion.key == "avoid_ingredient")).all()
    out = []
    for c in rows:
        values = c.value if isinstance(c.value, list) else [c.value]
        out += [(c.id, str(v)) for v in values if v]
    return out


def _ingredient_name(name: str) -> str:
    return INGREDIENT_NAMES_KO.get(normalize_text(name), name)


def twin_judgement(db: Session, user_id: str, promo: Promotion) -> dict[str, Any]:
    """{ok, conflicts: [{criterionId, label}], options: {productId: note|None}}.

    본 상품에 기피 성분이 있거나, 샘플 선택에서 모든 샘플이 걸리면 ok=false (SUPPRESSED).
    """
    avoid = _required_avoid(db, user_id)
    main = db.get(Product, promo.product_id)
    conflicts: dict[str, str] = {}

    def hits(product: Product | None) -> list[tuple[str, str]]:
        if product is None:
            return []
        found = set(find_avoided_ingredients([v for _, v in avoid], product.full_ingredients or ""))
        return [(cid, v) for cid, v in avoid if v in found]

    main_hits = hits(main)
    for cid, v in main_hits:
        conflicts[cid] = f"피하는 성분: {_ingredient_name(v)}"
    options: dict[str, str | None] = {}
    for pid in promo.sample_options or []:
        h = hits(db.get(Product, pid))
        for cid, v in h:
            conflicts[cid] = f"피하는 성분: {_ingredient_name(v)}"
        options[pid] = (", ".join(_ingredient_name(v) for _, v in h) + " 성분이 들어 있어요") if h else None
    ok = not main_hits and (not options or any(note is None for note in options.values()))
    return {"ok": ok, "conflicts": [{"criterionId": k, "label": v} for k, v in conflicts.items()], "options": options}


# ---------------------------------------------------------------- 실험 만들기 (create_experiment)


def _new_exposure(db: Session, exp: Experiment, user_id: str, judge: dict[str, Any]) -> ExperimentExposure:
    exposure = ExperimentExposure(
        id=new_id("exp"), experiment_id=exp.id, user_id=user_id, outcome="SHOWN" if judge["ok"] else "SUPPRESSED",
        twin_check={"ok": judge["ok"], "conflicts": [c["criterionId"] for c in judge["conflicts"]]},
    )
    db.add(exposure)
    return exposure


def _shown_count(db: Session, experiment_id: str) -> int:
    return db.scalar(select(func.count()).select_from(ExperimentExposure).where(
        ExperimentExposure.experiment_id == experiment_id, ExperimentExposure.outcome != "SUPPRESSED")) or 0


def create_experiment(db: Session, mission: MissionRow, final: dict[str, Any], actor_id: str) -> Experiment:
    """8단계 출력(final)으로 실험을 연다. 호출한 쪽의 트랜잭션 안에서 돈다."""
    strategy = db.get(StrategyRow, (final.get("strategy") or {}).get("id") or "")
    if strategy is None:
        raise ApiError(409, "CONFLICT", "실험으로 낼 전략이 없습니다.")
    ids = list(strategy.product_ids or [])
    sample_ids = ids[1:] if strategy.promotion_type == "SAMPLE_CHOICE" else None
    promo = Promotion(
        id=new_id("prm"), product_id=ids[0], type=strategy.promotion_type, label=strategy.benefit_text or "",
        discount_pct=None, price_after_usd=strategy.price_usd, min_order_usd=None, gift_text=None,
        sample_options=sample_ids, experiment_id=None, active=True, data_label="SAMPLE",
    )
    db.add(promo)
    db.flush()
    target = SegmentFilter.model_validate(final.get("targetRule") or {})
    exp = Experiment(
        id=new_id("xpr"), mission_id=mission.id, strategy_id=strategy.id, status="ACTIVE",
        target_rule=target.model_dump(by_alias=True, mode="json"), quantity_cap=final.get("quantityCap"),
        promotion_id=promo.id, recheck_reason=None, started_at=_now(),
    )
    db.add(exp)
    db.flush()
    promo.experiment_id = exp.id
    cap = exp.quantity_cap
    shown = 0
    for uid in eligible_user_ids(db, target):
        if cap is not None and shown >= cap:
            break
        e = _new_exposure(db, exp, uid, twin_judgement(db, uid, promo))
        shown += e.outcome != "SUPPRESSED"
    db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="EXPERIMENT_APPROVE", entity="experiment",
                    entity_id=exp.id, detail={"missionId": mission.id, "strategyId": strategy.id, "stepNo": 8}))
    db.flush()
    return exp


# ---------------------------------------------------------------- 관리자: 실험 보기


def _strategy_out(db: Session, strategy_id: str):
    from services.missions import strategy_out

    return strategy_out(db.get(StrategyRow, strategy_id))


def experiment_out(db: Session, exp: Experiment) -> ExperimentOut:
    exposures = db.scalars(select(ExperimentExposure)
                           .join(Consent, Consent.user_id == ExperimentExposure.user_id)
                           .where(ExperimentExposure.experiment_id == exp.id, Consent.marketing.is_(True))).all()
    outcomes = Counter(e.outcome for e in exposures)
    signals = db.scalars(select(Signal).where(Signal.exposure_id.in_([e.id for e in exposures]),
                                              Signal.kind == "HOLD")).all() if exposures else []
    by_cat: dict[str, list[Signal]] = defaultdict(list)
    for s in signals:
        by_cat[s.category].append(s)
    held = [HeldReason(category=cat, count=len(rows), sample_quotes=[s.text_original for s in sorted(
        rows, key=lambda s: (s.created_at, s.id), reverse=True)[:SAMPLE_QUOTES]])
            for cat, rows in sorted(by_cat.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    strategy = _strategy_out(db, exp.strategy_id)
    return ExperimentOut(
        id=exp.id, mission_id=exp.mission_id, title=f"{strategy.label}안: {strategy.composition} · {strategy.benefit_text}",
        status=exp.status, strategy=strategy, target_rule=SegmentFilter.model_validate(exp.target_rule or {}),
        quantity_cap=exp.quantity_cap,
        counts=ExperimentCounts(
            eligible=len(exposures), shown=len(exposures) - outcomes.get("SUPPRESSED", 0),
            chosen=outcomes.get("CHOSEN", 0), held=outcomes.get("HELD", 0), dismissed=outcomes.get("DISMISSED", 0),
            suppressed=outcomes.get("SUPPRESSED", 0)),
        held_reasons=held,
        recheck=_recheck_info(db, exp),
        started_at=exp.started_at.astimezone(timezone.utc).isoformat() if exp.started_at else _now().isoformat(),
    )


def _recheck_info(db: Session, exp: Experiment):
    from services import market

    return market.recheck_info(db, exp)


def apply_recheck(db: Session, exp: Experiment, action: str, note: str | None, actor_id: str) -> Experiment:
    """재검토 처리(docs/05 6절). NEEDS_RECHECK 에서만. KEEP 은 ACTIVE, REOPEN 은 PAUSED.

    미션 단계를 다시 실행하는 일은 ai/mission_runner.recheck_experiment 가 한다.
    KEEP 은 사유를 지우고, REOPEN 은 멈춘 이유로 사유를 남긴다.
    """
    if exp.status != "NEEDS_RECHECK":
        raise ApiError(409, "CONFLICT", "재검토가 필요한 실험이 아닙니다.", details={"status": exp.status})
    to = RECHECK_MOVES[action]
    exp.status = to
    if action == "KEEP":
        exp.recheck_reason = None
    db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="EXPERIMENT_RECHECK", entity="experiment",
                    entity_id=exp.id, detail={"action": action, "from": "NEEDS_RECHECK", "to": to,
                                              "note": (note or "").strip() or None}))
    db.flush()
    return exp


def get_experiment(db: Session, experiment_id: str) -> Experiment:
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise ApiError(404)
    return exp


def list_experiments(db: Session) -> list[Experiment]:
    return list(db.scalars(select(Experiment).order_by(Experiment.started_at.desc(), Experiment.id)).all())


def set_status(db: Session, exp: Experiment, status: str, actor_id: str) -> Experiment:
    if status not in STATUS_MOVES.get(exp.status, set()):
        raise ApiError(409, "CONFLICT", "지금 실험 상태에서는 바꿀 수 없습니다.",
                       details={"from": exp.status, "to": status})
    before = exp.status
    exp.status = status
    db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="EXPERIMENT_STATUS", entity="experiment",
                    entity_id=exp.id, detail={"from": before, "to": status}))
    db.flush()
    return exp


# ---------------------------------------------------------------- 소비자: 선택지 (/offers)


def _consent_experiment(db: Session, user_id: str) -> bool:
    c = db.get(Consent, user_id)
    return bool(c and c.experiment)


def _offer(db: Session, exposure: ExperimentExposure, exp: Experiment, user_id: str,
           promo: Promotion, judge: dict[str, Any]) -> Offer:
    strategy = db.get(StrategyRow, exp.strategy_id)
    main = db.get(Product, promo.product_id)
    target = SegmentFilter.model_validate(exp.target_rule or {})
    why = ""
    if target.signal_categories:
        cat = _latest_hold_category(db, [user_id], _now() - timedelta(weeks=WEEKS)).get(user_id)
        why = REASON_LINES.get(cat or "", "")
    if not why and target.first_time_buyer and target.category == "SUNSCREEN":
        why = "선크림을 처음 사시는 분께 먼저 보여 드려요."
    description = " ".join(x for x in (why, f"{main.name}에 {strategy.benefit_text}." if main else "") if x)
    samples = None
    if promo.sample_options:
        samples = []
        for pid in promo.sample_options:
            p = db.get(Product, pid)
            if p is None:
                continue
            note = judge["options"].get(pid)
            samples.append(SampleOption(**products.brief(p).model_dump(), twin_ok=note is None, twin_note=note))
    return Offer(
        exposure_id=exposure.id, experiment_id=exp.id, title=strategy.composition or "", description=description,
        product=products.brief(main), promotion=products.promotion_out(db, promo), outcome=exposure.outcome,
        twin_check=TwinCheck(ok=judge["ok"], conflicts=[TwinConflict(criterion_id=c["criterionId"], label=c["label"])
                                                         for c in judge["conflicts"]]),
        sample_options=samples,
    )


def list_offers(db: Session, user: User) -> OfferList:
    """experiment 동의가 켜져 있고 대상 조건에 맞는 진행 중 실험만. SUPPRESSED 는 목록에서 뺀다.

    실험이 열린 뒤에 대상이 된 사용자(예: 그 뒤에 보류 사유를 남긴 사람)는 여기서 노출을 만든다.
    """
    if not _consent_experiment(db, user.id):
        return OfferList(items=[])
    items = []
    candidates = db.execute(select(Experiment.id, Experiment.target_rule, ExperimentExposure.id)
                            .outerjoin(ExperimentExposure, (ExperimentExposure.experiment_id == Experiment.id) &
                                       (ExperimentExposure.user_id == user.id))
                            .where(Experiment.status == "ACTIVE").order_by(Experiment.started_at, Experiment.id)).all()
    for eid, rule, exposure_id in candidates:
        if exposure_id is None and not eligible_user_ids(db, SegmentFilter.model_validate(rule or {}), user_id=user.id):
            continue
        # Reserve against the latest count and exposure only after locking the candidate.
        exp = db.get(Experiment, eid, with_for_update=True)
        if exp is None or exp.status != "ACTIVE":
            continue
        exposure = db.scalar(select(ExperimentExposure).where(ExperimentExposure.experiment_id == eid,
                                                              ExperimentExposure.user_id == user.id))
        promo = db.get(Promotion, exp.promotion_id)
        judge = twin_judgement(db, user.id, promo)
        if exposure is None:
            if exp.quantity_cap is not None and _shown_count(db, eid) >= exp.quantity_cap:
                continue
            exposure = _new_exposure(db, exp, user.id, judge)
            db.flush()
        elif exposure.outcome in ("SHOWN", "SUPPRESSED"):
            exposure.twin_check = {"ok": judge["ok"], "conflicts": [c["criterionId"] for c in judge["conflicts"]]}
            if not judge["ok"]:
                exposure.outcome = "SUPPRESSED"
            elif exposure.outcome == "SUPPRESSED":
                if exp.quantity_cap is not None and _shown_count(db, exp.id) >= exp.quantity_cap:
                    continue
                exposure.outcome = "SHOWN"
        if not judge["ok"]:
            continue
        items.append(_offer(db, exposure, exp, user.id, promo, judge))
    return OfferList(items=items)


def respond(db: Session, user: User, exposure_id: str, body: OfferRespondRequest) -> OfferRespondResponse | None:
    """Return None when current criteria suppress this exposure, so the caller commits that transition."""
    experiment_id = db.scalar(select(ExperimentExposure.experiment_id)
                              .where(ExperimentExposure.id == exposure_id, ExperimentExposure.user_id == user.id))
    if experiment_id is None:
        raise ApiError(404)
    # Keep the experiment active while recording a response. Different exposures may
    # be answered concurrently, while allocation and status changes take the write lock.
    exp = db.get(Experiment, experiment_id, with_for_update={"read": True})
    exposure = db.get(ExperimentExposure, exposure_id, with_for_update=True)
    if exposure is None:
        raise ApiError(404)
    if not _consent_experiment(db, user.id):
        raise ApiError(403, "CONSENT_REQUIRED", "실험 참여 동의가 필요합니다.")
    if exp is None or exp.status != "ACTIVE":
        raise ApiError(409, "CONFLICT", "진행 중인 실험이 아닙니다.")
    if exposure.outcome != "SHOWN":
        raise ApiError(409, "CONFLICT", "이미 답했거나 보이지 않는 선택지입니다.")
    promo = db.get(Promotion, exp.promotion_id)
    choice: dict[str, Any] | None = None
    judge = twin_judgement(db, user.id, promo)
    if not judge["ok"]:
        exposure.outcome = "SUPPRESSED"
        exposure.twin_check = {"ok": False, "conflicts": [c["criterionId"] for c in judge["conflicts"]]}
        return None
    if body.outcome == "CHOSEN" and promo.sample_options:
        if not body.sample_product_id or body.sample_product_id not in promo.sample_options:
            raise ApiError(422, "VALIDATION_ERROR", "고를 샘플을 선택지에서 골라 주세요.")
        if judge["options"].get(body.sample_product_id) is not None:
            raise ApiError(409, "CONFLICT", "Twin이 권하지 않는 샘플입니다.")
        choice = {"sampleProductId": body.sample_product_id}
    text = (body.reason_text or "").strip()
    exposure.outcome = body.outcome
    exposure.choice = choice
    exposure.reason_text = text or None
    exposure.responded_at = _now()
    signal_out = None
    if text and body.outcome in ("HELD", "CHOSEN"):
        signal, _ = signals.record_signal(
            db, user, kind="HOLD" if body.outcome == "HELD" else "ACCEPT", text=text, source="OFFER_RESPONSE",
            product_id=promo.product_id, exposure_id=exposure.id)
        signal_out = OfferSignal(id=signal.id, kind=signal.kind, category=signal.category,
                                 classified_by=signal.classified_by)
    db.flush()
    return OfferRespondResponse(exposure=_offer(db, exposure, exp, user.id, promo, judge), signal=signal_out)
