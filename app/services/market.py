"""Market Radar: 경쟁사 조건 뽑기, 저장과 변경 이력, 진행 중인 실험의 재검토. 기준: docs/05 3절·6절, docs/06 4-7절.

- 조건표는 미션 3단계와 같은 함수(`services.missions.compare_retailers`, `offer_dict`)로 만든다. 두 곳의 값이
  어긋나지 않게 하기 위해서다. 금액 차이(`singleItemGap`)는 코드가 계산한다.
- 뽑기: `extract_competitor_offer`(모델 또는 규칙). 값마다 원문 인용을 붙이고, 인용이 붙여 넣은 글에 그대로 있는지,
  숫자 칸은 그 숫자가 인용 안에 있는지 코드로 확인한다(`verify_offer`). 저장하지 않는다.
- 포지셔닝: `extract_positioning`(모델 또는 규칙)으로 측면별 요약과 근거 인용을 뽑고 `verify_positioning`으로 대조한다.
  저장(PUT)은 서버가 다시 대조하고 확인되지 않은 항목이 있으면 422. 저장한 포지셔닝은 GET /competitors 와 미션
  3단계 출력(`positioning`)에 함께 나온다.
- 저장: 서버가 rawText 로 같은 확인을 다시 한다. 확인되지 않은 칸이 있으면 422. 같은 경쟁사·같은 종류의 ACTIVE
  조건은 SUPERSEDED 로 바꾸고 competitor_changes 를 만든다. 가상 변경안은 HYPOTHETICAL 로 저장한다.
- 재검토: 변경이 생기면 ACTIVE 실험 가운데 영향이 있는 것을 NEEDS_RECHECK 로, 그 미션도 NEEDS_RECHECK 로 바꾼다.
  영향 판단(docs/05 3절): 실험의 대상 조건이나 근거에 이 경쟁사 또는 MIN_ORDER_SHIPPING·PRICE 사유가 있으면 영향 있음.
  - 대상 조건: `targetRule.signalCategories`
  - 근거: 실험 전략의 `evidence`. SIGNALS 는 refId(사유), COMPETITOR 는 refId 조건의 경쟁사나 글 속 경쟁사 이름
  조건 값이 하나도 바뀌지 않고 확인 일자만 바뀌면 이력은 남기되 재검토하지 않는다.
- 영향 받는 신호 수: 집계 동의(marketing) 사용자의 최근 4주 신호 중 이 경쟁사를 언급했거나 사유가 가격·최소 구매액인 것.
- 관리자 응답에는 사용자의 이메일, 이름, ID를 넣지 않는다.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.tasks.extract_competitor_offer import (
    VALUE_FIELDS,
    ExtractCompetitorOfferInput,
    ExtractCompetitorOfferOutput,
    verify_offer,
)
from ai.tasks.extract_positioning import ExtractPositioningInput, ExtractPositioningOutput, verify_positioning
from ai.trace import Trace
from core.errors import ApiError
from core.ids import new_id
from db.models import AuditLog, Competitor, CompetitorChange, CompetitorOffer, Experiment
from db.models import Mission as MissionRow
from db.models import Strategy as StrategyRow
from schemas.admin import SegmentFilter
from schemas.market import (
    ChangeImpact,
    ChangeList,
    CompetitorList,
    CompetitorOut,
    ExperimentRecheck,
    ExtractRequest,
    ExtractResponse,
    OfferDraft,
    OfferTable,
    PositioningExtractRequest,
    PositioningExtractResponse,
    PositioningItem,
    PositioningQuote,
    SaveOfferRequest,
    SaveOfferResponse,
    SavePositioningRequest,
)
from schemas.market import CompetitorChange as ChangeOut
from schemas.market import CompetitorOffer as OfferOut
from services import insights, missions, pricing

PRICE_CATEGORIES = ("PRICE", "MIN_ORDER_SHIPPING")
OFFER_TYPE_NAMES = {
    "NEW_CUSTOMER": "신규 고객 혜택", "GIFT": "증정 조건", "SHIPPING": "무료 배송 기준", "PRODUCT_PRICE": "상품 가격",
}
TABLE_CATEGORY = "SUNSCREEN"  # 조건표의 "선크림 한 개만 살 때" 기준 상품의 카테고리
SIGNAL_WEEKS = 4
_MONEY_FIELDS = ("price_usd", "discount_usd", "min_order_usd", "free_shipping_threshold_usd")
_COMPARE_FIELDS = ("product_ref", "price_usd", "volume_ml", "benefit_text", "discount_usd", "discount_pct",
                   "min_order_usd", "free_shipping_threshold_usd", "condition_text")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _item_price(db: Session) -> float | None:
    product = missions.focus_product(db, TABLE_CATEGORY)
    return float(product.price_usd) if product and product.price_usd is not None else None


def _competitor(db: Session, competitor_id: str) -> Competitor:
    comp = db.get(Competitor, competitor_id)
    if comp is None:
        raise ApiError(404, "NOT_FOUND", "경쟁사를 찾을 수 없습니다.")
    return comp


def _ordered_competitor_ids(db: Session) -> list[str]:
    return [c.id for c in missions.competitor_refs(db)]


# ---------------------------------------------------------------- 경쟁사와 조건표


def positioning_quotes(c: Competitor) -> list[PositioningQuote]:
    """저장된 포지셔닝 가운데 요약과 근거 인용이 모두 있는 것만. 미션 3단계도 이것을 쓴다."""
    out = []
    for q in c.positioning_quotes or []:
        if isinstance(q, dict) and q.get("text") and q.get("quote"):
            out.append(PositioningQuote(text=q["text"], quote=q["quote"], source_url=q.get("sourceUrl") or "",
                                        aspect=q.get("aspect"), data_label=q.get("dataLabel")))
    return out


def _competitor_out(c: Competitor) -> CompetitorOut:
    quotes = positioning_quotes(c)
    # 근거 인용이 없으면 포지셔닝 문장도 비워 둔다(지어내지 않는다)
    return CompetitorOut(id=c.id, name=c.name or c.id, site_url=c.site_url, is_own=bool(c.is_own),
                         positioning_note=c.positioning_note if quotes else None,
                         positioning_quotes=quotes, data_label=c.data_label)


def list_competitors(db: Session) -> CompetitorList:
    rows = {c.id: c for c in db.scalars(select(Competitor)).all()}
    order = [cid for cid, c in rows.items() if c.is_own] + _ordered_competitor_ids(db)
    return CompetitorList(items=[_competitor_out(rows[cid]) for cid in order])


def offer_table(db: Session, competitor_id: str | None = None, status: str = "ACTIVE", *, seed_only: bool = False) -> OfferTable:
    ids = _ordered_competitor_ids(db)
    if competitor_id:
        comp = _competitor(db, competitor_id)
        ids = [] if comp.is_own else [comp.id]
    offers, own, unverified = missions.compare_retailers(db, ids, _item_price(db), status=status, seed_only=seed_only)
    return OfferTable(items=[OfferOut.model_validate(d) for d in offers], own=[OfferOut.model_validate(d) for d in own],
                      unverified_competitors=unverified)


def _offer_out(db: Session, row: CompetitorOffer, item_price: float | None = None) -> OfferOut:
    comp = db.get(Competitor, row.competitor_id)
    price = item_price if item_price is not None else _item_price(db)
    return OfferOut.model_validate(missions.offer_dict(row, comp.name if comp else "", price))


# ---------------------------------------------------------------- 뽑기


def _money(value: float | int | None) -> Decimal | None:
    return pricing.money(value) if value is not None else None


def _row_values(values: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for field in VALUE_FIELDS + ("product_ref",):
        v = values.get(field)
        if isinstance(v, str):
            v = v.strip() or None
        if field in _MONEY_FIELDS or field == "discount_pct":
            v = _money(v)
        out[field] = v
    return out


def _quotes_for(values: dict[str, Any], quotes: dict[str, str]) -> dict[str, str]:
    """값이 있는 칸의 인용만 남긴다."""
    return {f: q.strip() for f, q in quotes.items()
            if f in VALUE_FIELDS and isinstance(q, str) and q.strip() and values.get(f) is not None}


def extract(db: Session, req: ExtractRequest) -> ExtractResponse:
    comp = _competitor(db, req.competitor_id)
    trace = Trace(agent="market_radar", owner_id=comp.id)
    out, ai = run_task("extract_competitor_offer",
                       ExtractCompetitorOfferInput(competitor_name=comp.name or comp.id, raw_text=req.raw_text),
                       ExtractCompetitorOfferOutput, trace=trace)
    item_price = _item_price(db)
    label = "HYPOTHETICAL" if req.is_hypothetical else "REAL"
    drafts: list[OfferDraft] = []
    unverified: list[str] = []
    total = 0
    for o in out.offers:
        values = _row_values(o.model_dump())
        if all(values.get(f) is None for f in VALUE_FIELDS):
            continue
        quotes = _quotes_for(values, o.quotes.model_dump())
        verified = verify_offer(values, quotes, req.raw_text)
        total += len(verified)
        unverified += [f"{o.offer_type}.{f}" for f, ok in verified.items() if not ok]
        row = CompetitorOffer(id="", competitor_id=comp.id, offer_type=o.offer_type, **values,
                              source_url=(req.source_url or comp.site_url or ""), source_quotes=quotes,
                              quotes_verified=verified, checked_at=None, status=None, data_label=label)
        d = missions.offer_dict(row, comp.name or comp.id, item_price)
        drafts.append(OfferDraft.model_validate(d))
    trace.guard("offer_quote_check", dropped=len(unverified), total=total)
    trace.finish()
    return ExtractResponse(drafts=drafts, unverified_fields=unverified, ai=ai)


# ---------------------------------------------------------------- 포지셔닝


def extract_positioning(db: Session, competitor_id: str, req: PositioningExtractRequest) -> PositioningExtractResponse:
    """소개 글에서 측면별 요약과 근거 인용을 뽑는다. 저장하지 않는다.

    근거 인용이 없는 측면은 내보내지 않는다. 인용이 원문에 없거나 지시 문장이거나 요약의 숫자가 인용에 없으면
    quoteVerified=false 로 두고 unverified 에 aspect 를 넣는다.
    """
    comp = _competitor(db, competitor_id)
    trace = Trace(agent="market_radar", owner_id=comp.id)
    out, ai = run_task("extract_positioning",
                       ExtractPositioningInput(competitor_name=comp.name or comp.id, raw_text=req.raw_text),
                       ExtractPositioningOutput, trace=trace)
    # 가상 소개 글은 그 경쟁사 사이트에서 온 글이 아니므로 출처를 사이트 주소로 채우지 않는다
    source_url = req.source_url or (None if req.is_hypothetical else comp.site_url) or None
    items: list[PositioningItem] = []
    unverified: list[str] = []
    no_quote = 0
    for d in out.items:
        text, quote = (d.text or "").strip(), (d.quote or "").strip()
        if not text or not quote:
            no_quote += 1  # 근거가 없는 측면은 내보내지 않는다
            continue
        ok = verify_positioning(text, quote, req.raw_text)
        items.append(PositioningItem(aspect=d.aspect, text=text[:300], quote=quote[:2000], quote_verified=ok,
                                     source_url=source_url))
        if not ok:
            unverified.append(d.aspect)
    trace.guard("positioning_quote_check", dropped=no_quote + len(unverified), total=len(out.items))
    trace.finish()
    return PositioningExtractResponse(items=items, unverified=unverified, ai=ai)


def save_positioning(db: Session, competitor_id: str, req: SavePositioningRequest, actor_id: str) -> CompetitorOut:
    """저장된 포지셔닝을 요청의 항목들로 바꾼다. 서버가 rawText 로 다시 대조하고 하나라도 확인되지 않으면 422.

    `positioning_quotes`에 `{aspect, text, quote, sourceUrl, dataLabel}`, `positioning_note`에 요약을 이어 붙인다.
    가상 소개 글이면 항목마다 dataLabel=HYPOTHETICAL 이 남고 요약 앞에 "(가상 자료)"를 붙인다.
    """
    comp = _competitor(db, competitor_id)
    bad = [i for i, it in enumerate(req.items) if not verify_positioning(it.text, it.quote, req.raw_text)]
    if bad:
        raise ApiError(422, "VALIDATION_ERROR", "원문에서 확인되지 않은 항목이 있습니다. 요약이나 인용을 고치거나 항목을 지워 주세요.",
                       details={"items": bad, "aspects": [req.items[i].aspect for i in bad]})
    label = "HYPOTHETICAL" if req.is_hypothetical else "REAL"
    default_url = "" if req.is_hypothetical else (comp.site_url or "")
    rows = [{"aspect": it.aspect, "text": it.text.strip(), "quote": it.quote.strip(),
             "sourceUrl": (it.source_url or default_url), "dataLabel": label} for it in req.items]
    note = " ".join(r["text"] for r in rows)
    comp.positioning_quotes = rows
    comp.positioning_note = (f"(가상 자료) {note}" if req.is_hypothetical else note) if rows else None
    db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="COMPETITOR_POSITIONING_SAVE", entity="competitor",
                    entity_id=comp.id, detail={"aspects": [r["aspect"] for r in rows], "dataLabel": label}))
    db.flush()
    return _competitor_out(comp)


# ---------------------------------------------------------------- 저장과 변경


def _fmt(value: Decimal | float | None) -> str:
    return pricing.fmt(value)


def describe(o: CompetitorOffer) -> str:
    """조건 한 줄. 숫자는 저장된 값으로 코드가 쓴다."""
    parts = []
    if o.benefit_text:
        parts.append(o.benefit_text)
    elif o.discount_usd is not None:
        parts.append(f"{_fmt(o.discount_usd)} 할인")
    elif o.discount_pct is not None:
        parts.append(f"{float(o.discount_pct):g}% 할인")
    if o.price_usd is not None:
        parts.append(f"가격 {_fmt(o.price_usd)}")
    if o.min_order_usd is not None:
        parts.append(f"최소 구매액 {_fmt(o.min_order_usd)}")
    if o.free_shipping_threshold_usd is not None and "무료 배송" not in (o.benefit_text or ""):
        parts.append(f"무료 배송 기준 {_fmt(o.free_shipping_threshold_usd)}")
    if o.condition_text:
        parts.append(o.condition_text)
    return ", ".join(parts) or "조건 없음"


def _same_terms(a: CompetitorOffer, b: CompetitorOffer) -> bool:
    def norm(v):
        return float(v) if isinstance(v, Decimal) else v

    return all(norm(getattr(a, f)) == norm(getattr(b, f)) for f in _COMPARE_FIELDS)


def affected_signal_count(db: Session, comp: Competitor) -> int:
    items = insights.list_signals(db, SegmentFilter(), weeks=SIGNAL_WEEKS, page=1, size=1_000_000).items
    name = comp.name or comp.id
    return sum(1 for s in items if s.category in PRICE_CATEGORIES or s.competitor_name == name)


def _impact_reasons(db: Session, exp: Experiment, comp: Competitor) -> list[str]:
    """영향이 있으면 그 이유들. 없으면 빈 목록."""
    reasons = []
    cats = set((exp.target_rule or {}).get("signalCategories") or [])
    hit = sorted(cats & set(PRICE_CATEGORIES))
    if hit:
        reasons.append("대상 조건에 " + "·".join(missions.CATEGORY_LABELS[c] for c in hit) + " 사유")
    strategy = db.get(StrategyRow, exp.strategy_id) if exp.strategy_id else None
    labels = {missions.CATEGORY_LABELS[c]: c for c in PRICE_CATEGORIES}
    for e in (strategy.evidence if strategy else None) or []:
        if not isinstance(e, dict):
            continue
        kind, ref, text = e.get("kind"), e.get("refId"), e.get("text") or ""
        if kind == "SIGNALS":
            cat = ref if ref in PRICE_CATEGORIES else next(
                (c for label, c in labels.items() if text.startswith(label + " 사유")), None)
            if cat:
                reasons.append(f"근거에 {missions.CATEGORY_LABELS[cat]} 사유")
        elif kind == "COMPETITOR":
            offer = db.get(CompetitorOffer, ref) if ref else None
            if (offer is not None and offer.competitor_id == comp.id) or (comp.name and comp.name in text):
                reasons.append(f"근거에 {comp.name} 조건")
    return list(dict.fromkeys(reasons))


def affected_experiments(db: Session, comp: Competitor) -> list[tuple[Experiment, list[str]]]:
    exps = db.scalars(select(Experiment).where(Experiment.status == "ACTIVE")
                      .order_by(Experiment.started_at, Experiment.id).with_for_update()).all()
    out = []
    for exp in exps:
        reasons = _impact_reasons(db, exp, comp)
        if reasons:
            out.append((exp, reasons))
    return out


def save_offer(db: Session, req: SaveOfferRequest, actor_id: str) -> SaveOfferResponse:
    comp = _competitor(db, req.competitor_id)
    values = _row_values(req.model_dump())
    if all(values.get(f) is None for f in VALUE_FIELDS):
        raise ApiError(422, "VALIDATION_ERROR", "저장할 조건 값이 없습니다.")
    quotes = _quotes_for(values, req.source_quotes)
    verified = verify_offer(values, quotes, req.raw_text)
    bad = [f for f, ok in verified.items() if not ok]
    if bad:
        raise ApiError(422, "VALIDATION_ERROR", "원문에서 확인되지 않은 칸이 있습니다. 값이나 인용을 고쳐 주세요.",
                       details={"fields": bad})
    now = _now()
    befores = db.scalars(select(CompetitorOffer).where(
        CompetitorOffer.competitor_id == comp.id, CompetitorOffer.offer_type == req.offer_type,
        CompetitorOffer.status == "ACTIVE").order_by(CompetitorOffer.checked_at.desc(), CompetitorOffer.id)
        .with_for_update()).all()
    row = CompetitorOffer(id=new_id("off"), competitor_id=comp.id, offer_type=req.offer_type, **values,
                          source_url=(req.source_url or comp.site_url or ""), source_quotes=quotes,
                          quotes_verified=verified, checked_at=req.checked_at, status="ACTIVE",
                          data_label=req.data_label)
    db.add(row)
    for b in befores:
        b.status = "SUPERSEDED"
    db.flush()
    db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="COMPETITOR_OFFER_SAVE", entity="competitor_offer",
                    entity_id=row.id, detail={"competitorId": comp.id, "offerType": req.offer_type,
                                              "dataLabel": req.data_label,
                                              "superseded": [b.id for b in befores]}))
    item_price = _item_price(db)
    change_out = None
    rechecked: list[str] = []
    if befores:
        before = befores[0]
        kind = OFFER_TYPE_NAMES.get(req.offer_type, req.offer_type)
        same = _same_terms(before, row)
        hypothetical = req.data_label == "HYPOTHETICAL"
        tag = " (가상 변경안)" if hypothetical else ""
        if same:
            summary = f"{comp.name} {kind}{tag}: 조건은 그대로이고 확인 일자만 바뀌었다."
        else:
            summary = f"{comp.name} {kind}{tag}: {describe(before)} → {describe(row)}"
        count = affected_signal_count(db, comp)
        affected = [] if same else affected_experiments(db, comp)
        note = (f"집계 동의 사용자의 최근 {SIGNAL_WEEKS}주 신호 가운데 {comp.name} 언급이나 가격·최소 구매액 사유 "
                f"{count}건. 영향 받는 진행 중 실험 {len(affected)}건.")
        change = CompetitorChange(
            id=new_id("chg"), competitor_id=comp.id, before_offer_id=before.id, after_offer_id=row.id,
            summary=summary, impact={"affectedSignalCount": count, "note": note,
                                     "experimentIds": [e.id for e, _ in affected]},
            detected_at=now, data_label="HYPOTHETICAL" if hypothetical else row.data_label)
        db.add(change)
        db.flush()
        for exp, reasons in affected:
            exp.status = "NEEDS_RECHECK"
            exp.recheck_reason = f"{summary}. 영향 받는 신호 {count}건. 판단 근거: {', '.join(reasons)}."
            mission = db.get(MissionRow, exp.mission_id) if exp.mission_id else None
            if mission is not None:
                mission.status = "NEEDS_RECHECK"
                mission.updated_at = now
            db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="EXPERIMENT_NEEDS_RECHECK",
                            entity="experiment", entity_id=exp.id,
                            detail={"changeId": change.id, "competitorId": comp.id, "reasons": reasons}))
            rechecked.append(exp.id)
        db.flush()
        change_out = _change_out(db, change, item_price)
    return SaveOfferResponse(offer=_offer_out(db, row, item_price), change=change_out,
                             rechecked_experiment_ids=rechecked)


def _change_out(db: Session, ch: CompetitorChange, item_price: float | None = None) -> ChangeOut:
    comp = db.get(Competitor, ch.competitor_id)
    price = item_price if item_price is not None else _item_price(db)
    before = db.get(CompetitorOffer, ch.before_offer_id)
    after = db.get(CompetitorOffer, ch.after_offer_id)
    impact = ChangeImpact.model_validate(ch.impact) if isinstance(ch.impact, dict) else None
    return ChangeOut(
        id=ch.id, competitor_name=(comp.name if comp else "") or "", before=_offer_out(db, before, price),
        after=_offer_out(db, after, price), summary=ch.summary or "", impact=impact,
        detected_at=(ch.detected_at or ch.created_at).astimezone(timezone.utc).isoformat(), data_label=ch.data_label,
    )


def list_changes(db: Session) -> ChangeList:
    rows = db.scalars(select(CompetitorChange).order_by(CompetitorChange.detected_at.desc(),
                                                        CompetitorChange.id)).all()
    price = _item_price(db)
    return ChangeList(items=[_change_out(db, ch, price) for ch in rows])


def recheck_info(db: Session, exp: Experiment) -> ExperimentRecheck | None:
    """실험 상세의 recheck: 사유와, 이 실험을 재검토로 만든 가장 최근 변경의 전후."""
    if not exp.recheck_reason:
        return None
    rows = db.scalars(select(CompetitorChange).order_by(CompetitorChange.detected_at.desc(),
                                                        CompetitorChange.id)).all()
    hit = next((ch for ch in rows if exp.id in ((ch.impact or {}).get("experimentIds") or [])), None)
    return ExperimentRecheck(reason=exp.recheck_reason, change=_change_out(db, hit) if hit else None)
