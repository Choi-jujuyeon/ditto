"""미션 단계의 실행 내용과 응답 만들기. 기준: docs/06 4-1·4-3·4-5절, docs/05 5절.

상태 전이와 실행 순서는 `ai/mission_runner.py`가 맡는다. 여기에는 단계마다 무엇을 계산하고
무엇을 출력하는지만 둔다. 금액, 건수, 비율, 예상 수량, 상한 판정은 모두 코드가 계산한다.
모델은 문장만 쓰고, 그 문장은 각 작업의 `check_output`(ai.guards)이 거른다.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.rules.mission import NON_PRICE_CATEGORIES
from ai.tasks.analyze_market import AnalyzeMarketInput, AnalyzeMarketOutput, MarketOfferFact, MarketPositioningFact
from ai.tasks.generate_strategies import (
    EvidenceRef,
    GenerateStrategiesInput,
    GenerateStrategiesOutput,
    ProductFact,
)
from ai.tasks.plan_mission import CompetitorRef, PlanMissionInput, PlanMissionOutput
from ai.tasks.recommend_strategy import RecommendStrategyInput, RecommendStrategyOutput, SignalShare, StrategyFact
from ai.tasks.revise_strategy import CategoryFact, RejectedStrategy, ReviseStrategyInput, ReviseStrategyOutput
from ai.tasks.write_insights import InsightFact, WriteInsightsInput, WriteInsightsOutput
from ai.trace import Trace
from db.models import Competitor, CompetitorOffer, Experiment
from db.models import Mission as MissionRow
from db.models import MissionStep as StepRow
from db.models import Product, SimulationResult
from db.models import Strategy as StrategyRow
from core.language import copy_text
from schemas.admin import Insight, SegmentFilter, SupportingCount
from schemas.common import AiMeta
from schemas.mission import (
    Evidence,
    Mission,
    MissionPlan,
    MissionStep,
    PanelChoice,
    StepDecision,
    Strategy,
)
from schemas.mission_steps import ACK_STEPS, STEP_BY_NO, STEP_DEFS
from services import insights, panels, pricing
from services.products import catalog_product, catalog_scope

DEFAULT_MONTHLY_FIRST_TIME_BUYERS = 3000
# 카테고리마다 시연의 중심 상품. 없으면 그 카테고리의 첫 상품(ID 순)
FOCUS_PRODUCTS = {"SUNSCREEN": "prd_sun_a"}
CATEGORY_LABELS = {
    "FIT_ANXIETY": "피부 적합 불안", "COMBO_CONCERN": "조합 걱정", "ALREADY_OWNED": "이미 보유",
    "PRICE": "가격", "MIN_ORDER_SHIPPING": "최소 구매액·배송", "SIZE": "용량", "OTHER": "기타",
}
ROUTINE_LABELS = {"ownsMoisturizer": "수분크림 보유", "layersBeforeSunscreen": "선크림 전 기초 레이어링"}
_EN_LABELS = {
    "FIT_ANXIETY": "Product fit concerns", "COMBO_CONCERN": "Routine compatibility",
    "ALREADY_OWNED": "Already owned", "PRICE": "Price", "MIN_ORDER_SHIPPING": "Order minimum or shipping",
    "SIZE": "Size", "OTHER": "Other", "ownsMoisturizer": "Owns moisturizer",
    "layersBeforeSunscreen": "Layers products before sunscreen",
}


def _label(key: str) -> str:
    return copy_text(CATEGORY_LABELS.get(key, ROUTINE_LABELS.get(key, key)), _EN_LABELS.get(key, key))


def _count_text(key: str, count: int, denominator: int) -> str:
    label = _label(key)
    suffix = " 사유" if key in CATEGORY_LABELS else ""
    return copy_text(f"{label}{suffix} {count}명 (분모 {denominator}명)", f"{label} ({count} of {denominator})")


PRICE_CATEGORIES = ("PRICE", "MIN_ORDER_SHIPPING")
TWIN_RULE = "필수 조건에 걸리는 고객에게는 보이지 않는다"
FOLLOW_UP_PLAN = (
    "가상 선택은 실제 반응이 아니다. 실험이 열리면 대상 고객의 실제 선택과 보류 사유를 모아 "
    "가상 선택과 비교하고, 이어서 실제 소비자 조사와 A/B 테스트로 확인한다."
)
PANEL_SIZE = 12


@dataclass
class StepResult:
    output: dict[str, Any]
    ai_mode: str | None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat() if value else None


def load_plan(mission: MissionRow) -> MissionPlan | None:
    return MissionPlan.model_validate(mission.plan) if mission.plan else None


def dump(model) -> dict[str, Any]:
    return model.model_dump(by_alias=True, mode="json")


def step_rows(db: Session, mission_id: str) -> dict[int, StepRow]:
    rows = db.scalars(select(StepRow).where(StepRow.mission_id == mission_id)).all()
    return {r.step_no: r for r in rows}


def _merge_segment(*parts: SegmentFilter | dict | None) -> SegmentFilter:
    data: dict[str, Any] = {}
    for p in parts:
        if p is None:
            continue
        d = p.model_dump() if isinstance(p, SegmentFilter) else SegmentFilter.model_validate(p).model_dump()
        data.update({k: v for k, v in d.items() if v is not None})
    return SegmentFilter(**data)


def segment_text(s: SegmentFilter) -> str:
    parts = []
    if s.country:
        parts.append(s.country)
    if s.category:
        parts.append(s.category)
    if s.first_time_buyer is True:
        parts.append(copy_text("첫 구매", "First purchase"))
    elif s.first_time_buyer is False:
        parts.append(copy_text("재구매", "Repeat purchase"))
    if s.owns_category:
        parts.append(copy_text(f"{s.owns_category} 보유", f"Owns {s.owns_category}"))
    if s.signal_categories:
        parts.append(copy_text("사유 ", "Reasons: ") + "·".join(_label(c) for c in s.signal_categories))
    return " / ".join(parts) or copy_text("전체", "All")


def count_target(db: Session, segment: SegmentFilter) -> int:
    """대상 조건에 맞는 사람 수(estimate_demand의 분자). 집계의 분모와 같은 규칙으로 센다."""
    return insights.summarize(db, segment).denominator


def focus_product(db: Session, category: str | None) -> Product | None:
    pid = FOCUS_PRODUCTS.get(category or "SUNSCREEN")
    product = catalog_product(db, pid) if pid else None
    if product is None and category:
        product = db.scalars(select(Product).where(catalog_scope(), Product.category == category,
            Product.unit_cost_usd.is_not(None)).order_by(Product.id)).first()
    return product


# ---------------------------------------------------------------- 1 PLAN


def competitor_refs(db: Session) -> list[CompetitorRef]:
    rows = db.scalars(select(Competitor).where(Competitor.is_own.is_not(True)).order_by(Competitor.id)).all()
    order = {"cmp_sokoglam": 0, "cmp_ulta": 1, "cmp_amazon": 2, "cmp_target": 3}
    rows = sorted(rows, key=lambda c: (order.get(c.id, 99), c.id))
    return [CompetitorRef(id=c.id, name=c.name or c.id) for c in rows]


def plan_goal(db: Session, goal_text: str, trace: Trace | None = None, *, public_preview: bool = False):
    inp = PlanMissionInput(goal_text=goal_text, competitors=competitor_refs(db),
                           default_monthly_first_time_buyers=DEFAULT_MONTHLY_FIRST_TIME_BUYERS)
    return run_task("plan_mission", inp, PlanMissionOutput, trace=trace, public_preview=public_preview)


def run_plan(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    out, ai = plan_goal(db, mission.goal_text or "", trace)
    mission.plan = dump(out.plan)
    return StepResult({"plan": dump(out.plan), "notes": out.notes}, ai.mode)


# ---------------------------------------------------------------- 2 CONSUMER_INSIGHT


def run_consumer_insight(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    plan = load_plan(mission)
    with trace.step("tool", "aggregate_records", input_summary=segment_text(plan.segment)) as h:
        summary = insights.summarize(db, plan.segment)
        h["outputSummary"] = f"denominator={summary.denominator}, categories={len(summary.by_category)}"
    facts = [InsightFact(key=c.category, label=_label(c.category), value=c.count)
             for c in summary.by_category]
    facts += [
        InsightFact(key="ownsMoisturizer", label=_label("ownsMoisturizer"), value=summary.routine.owns_moisturizer),
        InsightFact(key="layersBeforeSunscreen", label=_label("layersBeforeSunscreen"),
                    value=summary.routine.layers_before_sunscreen),
    ]
    out, ai = run_task("write_insights", WriteInsightsInput(segment_text=segment_text(plan.segment),
                                                            denominator=summary.denominator, facts=facts),
                       WriteInsightsOutput, trace=trace)
    by_key = {f.key: f for f in facts}
    summary.insights = [
        Insight(text=i.text, supporting_counts=[SupportingCount(label=by_key[k].label, value=by_key[k].value)
                                                for k in i.supporting_labels if k in by_key])
        for i in out.insights
    ]
    output = dump(summary)
    prev = rows[2].output if rows.get(2) is not None else None
    if isinstance(prev, dict) and prev.get("denominator") is not None:
        output["previousDenominator"] = prev["denominator"]  # 화면의 "312명 → 118명"
    return StepResult(output, ai.mode)


# ---------------------------------------------------------------- 3 MARKET_ANALYSIS


def _f(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def offer_dict(o: CompetitorOffer, name: str, item_price: float | None) -> dict[str, Any]:
    price, volume = _f(o.price_usd), o.volume_ml
    out: dict[str, Any] = {
        "id": o.id, "competitorId": o.competitor_id, "competitorName": name, "offerType": o.offer_type,
        "productRef": o.product_ref, "priceUsd": price, "volumeMl": volume,
        "pricePer10mlUsd": round(price / volume * 10, 2) if price is not None and volume else None,
        "benefitText": o.benefit_text, "discountUsd": _f(o.discount_usd), "discountPct": _f(o.discount_pct),
        "minOrderUsd": _f(o.min_order_usd), "freeShippingThresholdUsd": _f(o.free_shipping_threshold_usd),
        "conditionText": o.condition_text, "sourceUrl": o.source_url, "sourceQuotes": o.source_quotes or {},
        "quotesVerified": o.quotes_verified or {}, "checkedAt": o.checked_at.isoformat() if o.checked_at else None,
        "status": o.status, "dataLabel": o.data_label, "singleItemGap": None,
    }
    threshold = out["minOrderUsd"] if out["minOrderUsd"] is not None else out["freeShippingThresholdUsd"]
    if threshold is not None and item_price is not None and threshold > item_price:
        out["singleItemGap"] = {"itemPriceUsd": item_price,
                                "shortOfMinOrderUsd": float(pricing.money(Decimal(str(threshold)) - Decimal(str(item_price))))}
    return out


def compare_retailers(
    db: Session, competitor_ids: list[str], item_price: float | None, status: str = "ACTIVE", *, seed_only: bool = False,
) -> tuple[list[dict], list[dict], list[str]]:
    """조건표(경쟁사 줄, 자사 줄, 확인 필요한 경쟁사). 3단계와 관리자 조건표(services/market.py)가 같이 쓴다."""
    comps = {c.id: c for c in db.scalars(select(Competitor)).all()}
    own_ids = [cid for cid, c in comps.items() if c.is_own]
    ids = set(competitor_ids) | set(own_ids)
    if seed_only:
        from db.seed import seed_offer_rows

        rows = [CompetitorOffer(**r) for r in seed_offer_rows() if r["status"] == status and r["competitor_id"] in ids]
        rows.sort(key=lambda row: (row.competitor_id, row.id))
    else:
        rows = db.scalars(
            select(CompetitorOffer).where(CompetitorOffer.status == status, CompetitorOffer.competitor_id.in_(ids))
            .order_by(CompetitorOffer.competitor_id, CompetitorOffer.id)
        ).all()
    offers, own = [], []
    have: set[str] = set()
    for o in rows:
        name = comps[o.competitor_id].name if o.competitor_id in comps else ""
        d = offer_dict(o, name or "", item_price)
        (own if o.competitor_id in own_ids else offers).append(d)
        if o.data_label is not None:
            have.add(o.competitor_id)
    order = {cid: i for i, cid in enumerate(competitor_ids)}
    offers.sort(key=lambda d: (order.get(d["competitorId"], 99), d["id"]))
    unverified = [comps[cid].name or cid for cid in competitor_ids if cid in comps and cid not in have]
    return offers, own, unverified


def positioning_refs(db: Session, competitor_ids: list[str]) -> list[dict[str, Any]]:
    """저장된 포지셔닝(요약과 근거 인용이 모두 있는 것만, GET /competitors 와 같은 기준). 경쟁사 순서, 자사는 끝."""
    comps = {c.id: c for c in db.scalars(select(Competitor)).all()}
    ids = [cid for cid in competitor_ids if cid in comps] + [cid for cid, c in comps.items() if c.is_own]
    out = []
    for cid in dict.fromkeys(ids):
        c = comps[cid]
        for q in c.positioning_quotes or []:
            if isinstance(q, dict) and q.get("text") and q.get("quote"):
                out.append({"competitorId": c.id, "competitorName": c.name or c.id, "aspect": q.get("aspect"),
                            "text": q["text"], "quote": q["quote"], "sourceUrl": q.get("sourceUrl") or "",
                            "dataLabel": q.get("dataLabel")})
    return out


def run_market_analysis(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    plan = load_plan(mission)
    product = focus_product(db, plan.segment.category)
    item_price = _f(product.price_usd) if product else None
    with trace.step("tool", "compare_retailers", input_summary=f"competitors={len(plan.competitor_ids)}") as h:
        offers, own, unverified = compare_retailers(db, plan.competitor_ids, item_price)
        positioning = positioning_refs(db, plan.competitor_ids)
        h["outputSummary"] = (f"offers={len(offers)}, own={len(own)}, unverified={len(unverified)}, "
                              f"positioning={len(positioning)}")
    facts = [
        MarketOfferFact(id=d["id"], competitor_name=d["competitorName"], is_own=d in own, offer_type=d["offerType"],
                        benefit_text=d["benefitText"], min_order_usd=d["minOrderUsd"],
                        free_shipping_threshold_usd=d["freeShippingThresholdUsd"],
                        short_of_min_order_usd=(d["singleItemGap"] or {}).get("shortOfMinOrderUsd"))
        for d in offers + own
    ]
    positioning_facts = [
        MarketPositioningFact(competitor_name=p["competitorName"], aspect=p["aspect"] or "", text=p["text"],
                              quote=p["quote"], is_hypothetical=p["dataLabel"] == "HYPOTHETICAL")
        for p in positioning
    ]
    out, ai = run_task("analyze_market", AnalyzeMarketInput(item_name=product.name if product else copy_text("상품", "Product"),
                                                            item_price_usd=item_price or 0.0, offers=facts,
                                                            unverified_competitors=unverified,
                                                            positioning=positioning_facts),
                       AnalyzeMarketOutput, trace=trace)
    # positioning: 저장된 경쟁사 포지셔닝(근거 인용 포함). 기존 키는 그대로 두고 더하기만 한다
    return StepResult({"offers": offers, "own": own, "observations": [dump(o) for o in out.observations],
                       "unverifiedCompetitors": unverified, "positioning": positioning}, ai.mode)


# ---------------------------------------------------------------- 전략과 계산


def strategy_out(s: StrategyRow, units: int | None = None, choice: PanelChoice | None = None) -> Strategy:
    return Strategy(
        id=s.id, round=s.round or 1, label=s.label or "", composition=s.composition or "",
        promotion_type=s.promotion_type, benefit_text=s.benefit_text or "", price_usd=float(s.price_usd or 0),
        promo_cost_usd=float(s.promo_cost_usd or 0),
        target_rule=SegmentFilter.model_validate(s.target_rule) if s.target_rule else None,
        quantity_cap=s.quantity_cap, estimated_monthly_units=units, rationale=s.rationale or "",
        evidence=[Evidence.model_validate(e) for e in (s.evidence or [])], panel_choice=choice,
    )


def calc_offer(db: Session, product_ids: list[str], promotion_type: str, discount_pct: float | None
               ) -> tuple[Decimal, Decimal]:
    """(판매가, 건당 부담). 첫 상품이 파는 상품, 샘플 선택이면 나머지가 샘플."""
    main = db.get(Product, product_ids[0])
    sale = pricing.mission_sale_price(main.price_usd, promotion_type, discount_pct)
    samples = [db.get(Product, pid) for pid in product_ids[1:]] if promotion_type == "SAMPLE_CHOICE" else []
    cost = pricing.mission_promo_cost(promotion_type, main.price_usd, sale,
                                      sample_costs=[p.sample_cost_usd for p in samples if p is not None],
                                      unit_cost=main.unit_cost_usd)
    return sale, cost


def current_strategies(db: Session, mission_id: str, rows: dict[int, StepRow]) -> list[StrategyRow]:
    out4 = rows[4].output if rows.get(4) is not None else None
    ids = [s["id"] for s in (out4 or {}).get("strategies", [])]
    if not ids:
        return []
    found = {s.id: s for s in db.scalars(select(StrategyRow).where(StrategyRow.id.in_(ids))).all()}
    return [found[i] for i in ids if i in found]


def _evidence_refs(rows: dict[int, StepRow]) -> tuple[list[EvidenceRef], dict[str, Evidence]]:
    refs: list[EvidenceRef] = []
    evid: dict[str, Evidence] = {}
    out2 = (rows.get(2).output if rows.get(2) is not None else None) or {}
    den = out2.get("denominator", 0)
    for c in out2.get("byCategory", []):
        text = _count_text(c["category"], c["count"], den)
        refs.append(EvidenceRef(ref=c["category"], text=text))
        # refId 에 사유를 넣는다. 경쟁사 조건이 바뀔 때 영향 판단(services/market.py)이 읽는다
        evid[c["category"]] = Evidence(kind="SIGNALS", text=text, ref_id=c["category"])
    routine = out2.get("routine") or {}
    for key in ROUTINE_LABELS:
        if key in routine:
            text = _count_text(key, routine[key], den)
            refs.append(EvidenceRef(ref=key, text=text))
            evid[key] = Evidence(kind="SIGNALS", text=text)
    out3 = (rows.get(3).output if rows.get(3) is not None else None) or {}
    for d in out3.get("offers", []):
        text = f"{d['competitorName']}: {d.get('benefitText') or d['offerType']}"
        refs.append(EvidenceRef(ref=d["id"], text=text))
        evid[d["id"]] = Evidence(kind="COMPETITOR", text=text, ref_id=d["id"])
    return refs, evid


# ---------------------------------------------------------------- 4 PANEL_AND_CANDIDATES


def ensure_panel(db: Session, mission: MissionRow, plan: MissionPlan, trace: Trace):
    with trace.step("tool", "build_panel", input_summary=segment_text(plan.panel_filters)) as h:
        panel = db.get(panels.Panel, mission.panel_id) if mission.panel_id else None
        if panel is None:
            panel = panels.build_panel(db, copy_text(f"미션 패널 {mission.id}", f"Mission panel {mission.id}"), plan.panel_filters, PANEL_SIZE, mission.admin_id)
            mission.panel_id = panel.id
        out = panels.panel_out(db, panel)
        h["outputSummary"] = f"size={out.size}, realValidated={out.real_validated}, demoPersona={out.demo_persona}"
    return panel, out


def run_panel_and_candidates(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    plan = load_plan(mission)
    panel, pout = ensure_panel(db, mission, plan, trace)
    # An experiment can offer only our costed inventory. Archive prices are for comparison.
    products = db.scalars(select(Product).where(catalog_scope(), Product.unit_cost_usd.is_not(None))
                          .order_by(Product.id)).all()
    focus = focus_product(db, plan.segment.category)
    refs, evid = _evidence_refs(rows)
    facts = [ProductFact(id=p.id, name=p.name or p.id, category=p.category or "", price_usd=float(p.price_usd or 0),
                         sample_available=p.sample_cost_usd is not None,
                         set_item_ids=[i.get("productId") for i in (p.set_items or []) if i.get("productId")])
             for p in products]
    out, ai = run_task("generate_strategies", GenerateStrategiesInput(
        objective=plan.objective, strategy_types=plan.strategy_types, focus_product_id=focus.id if focus else "",
        products=facts, evidence_refs=refs), GenerateStrategiesOutput, trace=trace)

    # 다시 돌면 이전 후보와 그 가상 실험을 지운다(실험이 만들어진 뒤에는 이 단계가 다시 돌지 않는다)
    db.execute(delete(SimulationResult).where(SimulationResult.mission_id == mission.id, SimulationResult.round == 1))
    db.execute(delete(StrategyRow).where(StrategyRow.mission_id == mission.id, StrategyRow.round == 1))
    created = []
    with trace.step("tool", "calc_offer", input_summary=f"strategies={len(out.strategies)}") as h:
        for d in out.strategies:
            sale, cost = calc_offer(db, d.product_ids, d.promotion_type, d.discount_pct)
            evidence = [evid[r] for r in d.evidence_refs if r in evid]
            row = StrategyRow(id=new_strategy_id(), mission_id=mission.id, round=1, label=d.label,
                              composition=d.composition, product_ids=d.product_ids, promotion_type=d.promotion_type,
                              benefit_text=d.benefit_text, price_usd=sale, promo_cost_usd=cost, target_rule=None,
                              quantity_cap=None, rationale=d.rationale, evidence=[dump(e) for e in evidence])
            db.add(row)
            created.append(row)
        h["outputSummary"] = ", ".join(f"{r.label}={r.promo_cost_usd}" for r in created)
    db.flush()
    return StepResult({
        "panel": {"id": pout.id, "size": pout.size, "realValidated": pout.real_validated,
                  "demoPersona": pout.demo_persona},
        "round": 1,
        "strategies": [dump(strategy_out(r)) for r in created],
    }, ai.mode)


def new_strategy_id() -> str:
    from core.ids import new_id

    return new_id("stg")


# ---------------------------------------------------------------- 5 SIMULATION


def strategy_options(db: Session, strategies: list[StrategyRow]) -> list[panels.StrategyOption]:
    out = []
    for s in strategies:
        ids = list(s.product_ids or [])
        main = db.get(Product, ids[0])
        if main.category == "SET":
            items = [db.get(Product, i.get("productId")) for i in (main.set_items or [])]
            cats = [p.category for p in items if p is not None]
        else:
            cats = [main.category]
        samples = [db.get(Product, pid) for pid in ids[1:]] if s.promotion_type == "SAMPLE_CHOICE" else []
        out.append(panels.StrategyOption(
            strategy_id=s.id, label=s.label, composition=s.composition or "", promotion_type=s.promotion_type,
            benefit_text=s.benefit_text or "", price_usd=float(s.price_usd or 0), includes_categories=cats,
            ingredient_labels=[main.full_ingredients or ""],
            sample_labels=[p.full_ingredients or "" for p in samples if p is not None],
        ))
    return out


def simulate(db: Session, mission: MissionRow, strategies: list[StrategyRow], round_no: int, trace: Trace
             ) -> tuple[dict[str, Any], str]:
    members = panels.run_members(db, mission.panel_id)
    options = strategy_options(db, strategies)
    with trace.step("tool", "run_panel", input_summary=f"members={len(members)}, options={len(options)}") as h:
        choices, mode = panels.run_panel(members, options, trace)
        h["outputSummary"] = f"choices={len(choices)}"
    db.execute(delete(SimulationResult).where(SimulationResult.mission_id == mission.id,
                                              SimulationResult.round == round_no))
    from core.ids import new_id

    for c in choices:
        db.add(SimulationResult(id=new_id("sim"), mission_id=mission.id, round=round_no, panel_member_id=c.member.id,
                                choice_strategy_id=c.strategy_id, reason=c.reason, ai_mode=c.mode))
    db.flush()
    n = len(choices)
    results = []
    for s in strategies + [None]:
        picked = [c for c in choices if c.strategy_id == (s.id if s else None)]
        reasons = [r for r, _ in Counter(c.reason for c in picked).most_common(3)]
        results.append({"strategyId": s.id if s else None, "label": s.label if s else "NONE", "count": len(picked),
                        "share": round(len(picked) / n, 4) if n else 0.0, "topReasons": reasons})
    by_type: dict[str, Counter] = defaultdict(Counter)
    label_of = {s.id: s.label for s in strategies}
    for c in choices:
        by_type[c.member.type][label_of.get(c.strategy_id, "NONE")] += 1
    real = sum(1 for m in members if m.kind == "REAL_VALIDATED")
    return {
        "round": round_no,
        "label": copy_text("가상 선택", "Simulated choices"),
        "results": results,
        "byType": [{"type": t, "choices": dict(cnt)} for t, cnt in by_type.items()],
        "panel": {"size": n, "realValidated": real, "demoPersona": n - real},
    }, mode


def run_simulation(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    output, mode = simulate(db, mission, current_strategies(db, mission.id, rows), 1, trace)
    return StepResult(output, mode)


# ---------------------------------------------------------------- 6 COST_AND_DIFFERENTIATION


def _choice_counts(db: Session, mission_id: str) -> dict[str, int]:
    rows = db.execute(select(SimulationResult.choice_strategy_id).where(SimulationResult.mission_id == mission_id)).all()
    return dict(Counter(r[0] for r in rows if r[0]))


def run_cost_and_differentiation(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace
                                 ) -> StepResult:
    plan = load_plan(mission)
    strategies = current_strategies(db, mission.id, rows)
    monthly = plan.assumptions.monthly_first_time_buyers
    with trace.step("tool", "estimate_demand", input_summary=segment_text(plan.segment)) as h:
        base = insights.summarize(db, plan.segment)
        den = base.denominator
        units = {s.id: pricing.mission_estimated_units(monthly, count_target(db, _merge_segment(plan.segment, s.target_rule)), den)
                 for s in strategies}
        h["outputSummary"] = f"denominator={den}, " + ", ".join(f"{s.label}={units[s.id]}" for s in strategies)
    choices = _choice_counts(db, mission.id)
    non_price = sum(c.count for c in base.by_category if c.category not in PRICE_CATEGORIES + ("OTHER",))
    out3 = (rows[3].output if rows.get(3) is not None else None) or {}
    notes = [o["text"] for o in out3.get("observations", [])]
    rec, ai = run_task("recommend_strategy", RecommendStrategyInput(
        strategies=[StrategyFact(label=s.label, promotion_type=s.promotion_type, composition=s.composition or "",
                                 promo_cost_usd=float(s.promo_cost_usd or 0), estimated_monthly_units=units[s.id],
                                 panel_choice_count=choices.get(s.id, 0)) for s in strategies],
        signals=[SignalShare(category=c.category, count=c.count, share=c.share) for c in base.by_category],
        denominator=den, non_price_share=round(non_price / den, 4) if den else 0.0, market_notes=notes,
    ), RecommendStrategyOutput, trace=trace)
    diff = {d.label: d.text for d in rec.differentiation}
    comparison = []
    with trace.step("tool", "calc_offer", input_summary=f"strategies={len(strategies)}") as h:
        for s in strategies:
            comparison.append({
                "strategyId": s.id, "label": s.label, "promoCostUsd": float(s.promo_cost_usd or 0),
                "estimatedMonthlyUnits": units[s.id],
                "estimatedMonthlyCostUsd": float(pricing.mission_monthly_cost(units[s.id], s.promo_cost_usd or 0)),
                "panelChoiceCount": choices.get(s.id, 0), "differentiation": diff.get(s.label, ""),
            })
        h["outputSummary"] = ", ".join(f"{c['label']}={c['estimatedMonthlyCostUsd']}" for c in comparison)
    picked = next((s for s in strategies if s.label == rec.recommended_label), strategies[0] if strategies else None)
    evidence: list[dict[str, Any]] = []
    for c in base.by_category:
        if c.category in NON_PRICE_CATEGORIES:
            evidence.append(dump(Evidence(kind="SIGNALS",
                                          text=_count_text(c.category, c.count, den))))
    for d in out3.get("offers", []):
        gap = d.get("singleItemGap")
        if gap and d.get("offerType") == "NEW_CUSTOMER":
            evidence.append(dump(Evidence(kind="COMPETITOR", ref_id=d["id"], text=copy_text(
                f"{d['competitorName']} {d.get('benefitText') or ''}: 단품 {gap['itemPriceUsd']:.2f}달러로는 "
                f"{gap['shortOfMinOrderUsd']:.2f}달러가 모자란다",
                f"{d['competitorName']}: an item at ${gap['itemPriceUsd']:.2f} falls "
                f"${gap['shortOfMinOrderUsd']:.2f} short of the minimum."))))
    if picked is not None:
        total = sum(1 for _ in db.execute(select(SimulationResult.id).where(
            SimulationResult.mission_id == mission.id, SimulationResult.round == 1)).all())
        evidence.append(dump(Evidence(kind="PANEL", ref_id=picked.id,
                                      text=copy_text(f"가상 선택 {total}명 중 {picked.label}안 {choices.get(picked.id, 0)}명", f"{choices.get(picked.id, 0)} of {total} participants chose option {picked.label} in the simulation."))))
    return StepResult({
        "comparison": comparison,
        "recommendedStrategyId": picked.id if picked else None,
        "reason": rec.reason,
        "evidence": evidence,
    }, ai.mode)


# ---------------------------------------------------------------- 7 REVISION


def latest_reject(rows: dict[int, StepRow]) -> StepRow | None:
    rejects = [rows[n] for n in (6, 7, 8) if rows.get(n) is not None and rows[n].decision == "REJECT"
               and rows[n].decided_at is not None]
    return max(rejects, key=lambda r: r.decided_at) if rejects else None


def _explicit_constraints(rows: dict[int, StepRow]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    rejects = sorted((rows[n] for n in (6, 7, 8) if rows.get(n) is not None and rows[n].decision == "REJECT"
                      and rows[n].decided_at is not None), key=lambda r: r.decided_at)
    for r in rejects:
        c = (r.decision_patch or {}).get("constraints") or {}
        merged.update({k: v for k, v in c.items() if v is not None})
    return merged


def _rejected_strategy_id(src: StepRow) -> str | None:
    out = src.output or {}
    if src.step_no == 6:
        return out.get("recommendedStrategyId")
    if src.step_no == 7:
        return (out.get("revisedStrategy") or {}).get("id")
    return (out.get("strategy") or {}).get("id")


def run_revision(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    plan = load_plan(mission)
    src = latest_reject(rows)
    rejected = db.get(StrategyRow, _rejected_strategy_id(src)) if src else None
    if src is None or rejected is None:
        raise RuntimeError("반려된 전략이 없다")
    reason = src.decision_reason or ""
    explicit = _explicit_constraints(rows)
    stock, budget = explicit.get("stockLimit"), explicit.get("budgetUsd")
    out2 = (rows[2].output if rows.get(2) is not None else None) or {}
    out3 = (rows[3].output if rows.get(3) is not None else None) or {}
    prev_target = _merge_segment(plan.segment, rejected.target_rule)
    out, ai = run_task("revise_strategy", ReviseStrategyInput(
        rejected=RejectedStrategy(label=rejected.label, composition=rejected.composition or "",
                                  promotion_type=rejected.promotion_type, benefit_text=rejected.benefit_text or "",
                                  target_rule=prev_target),
        reason=reason, stock_limit=stock, budget_usd=budget,
        by_category=[CategoryFact(category=c["category"], count=c["count"]) for c in out2.get("byCategory", [])],
        market_notes=[o["text"] for o in out3.get("observations", [])],
    ), ReviseStrategyOutput, trace=trace)

    # 제약: 요청 값이 앞선다
    constraints = [c.model_dump(by_alias=True) for c in out.constraints]
    for ctype, value, text in (("STOCK_LIMIT", stock, copy_text("재고 상한(요청 값)", "Requested stock limit")), ("BUDGET_LIMIT", budget, copy_text("예산 상한(요청 값)", "Requested budget limit"))):
        if value is None:
            continue
        hit = next((c for c in constraints if c["type"] == ctype), None)
        if hit is None:
            constraints.append({"type": ctype, "value": float(value), "text": text})
        else:
            hit["value"] = float(value)
    stock_value = next((c["value"] for c in constraints if c["type"] == "STOCK_LIMIT" and c["value"] is not None), None)
    budget_value = next((c["value"] for c in constraints if c["type"] == "BUDGET_LIMIT" and c["value"] is not None), None)
    caps = []
    if stock_value is not None:
        caps.append(int(stock_value))
    if budget_value is not None:
        cap_b = pricing.mission_cap_from_budget(budget_value, rejected.promo_cost_usd or 0)
        if cap_b is not None:
            caps.append(cap_b)
    if not caps and out.revised.quantity_cap is not None:
        caps.append(int(out.revised.quantity_cap))
    cap = min(caps) if caps else None

    # 대상: 계획의 대상 위에 좁힌 조건을 얹는다. 상한이 있는데 사유 조건이 없으면 비가격 사유로 좁힌다
    target = _merge_segment(prev_target, out.revised.target_rule)
    if target.signal_categories is None and cap is not None:
        target = target.model_copy(update={"signal_categories": list(NON_PRICE_CATEGORIES)})
    monthly = plan.assumptions.monthly_first_time_buyers
    with trace.step("tool", "estimate_demand", input_summary=segment_text(target)) as h:
        den = count_target(db, plan.segment)
        units = pricing.mission_estimated_units(monthly, count_target(db, target), den)
        narrowed_again = False
        if cap is not None and units > cap and target.signal_categories and len(target.signal_categories) > 1:
            counts = {c["category"]: c["count"] for c in out2.get("byCategory", [])}
            smallest = min(target.signal_categories, key=lambda c: (counts.get(c, 0), c))
            target = target.model_copy(update={"signal_categories": [c for c in target.signal_categories if c != smallest]})
            units = pricing.mission_estimated_units(monthly, count_target(db, target), den)
            narrowed_again = True
        within = cap is None or units <= cap
        h["outputSummary"] = f"units={units}, cap={cap}, withinLimit={within}"

    with trace.step("tool", "calc_offer", input_summary=f"strategy={rejected.label}") as h:
        sale, cost = calc_offer(db, list(rejected.product_ids or []), rejected.promotion_type, None) \
            if rejected.promotion_type not in ("DISCOUNT", "BUNDLE_DISCOUNT") else (rejected.price_usd, rejected.promo_cost_usd)
        h["outputSummary"] = f"promoCost={cost}"
    max_round = max([s.round or 1 for s in db.scalars(select(StrategyRow).where(StrategyRow.mission_id == mission.id)).all()]
                    or [1])
    before = segment_text(prev_target)
    after = segment_text(target)
    changes = []
    if before != after:
        changes.append(copy_text(f"대상: {before} → {after}", f"Audience: {before} → {after}"))
    if cap != rejected.quantity_cap:
        changes.append(copy_text(
            f"수량 상한: {rejected.quantity_cap if rejected.quantity_cap is not None else '없음'} → {cap if cap is not None else '없음'}",
            f"Quantity limit: {rejected.quantity_cap if rejected.quantity_cap is not None else 'none'} → {cap if cap is not None else 'none'}"))
    if narrowed_again:
        changes.append(copy_text("상한을 넘어 대상을 한 번 더 좁혔다", "The audience was narrowed again to meet the limit."))
    benefit = out.revised.benefit_text or rejected.benefit_text or ""
    composition = out.revised.composition or rejected.composition or ""
    if benefit != (rejected.benefit_text or ""):
        changes.append(copy_text(f"혜택: {rejected.benefit_text} → {benefit}", f"Benefit: {rejected.benefit_text} → {benefit}"))
    revised = StrategyRow(
        id=new_strategy_id(), mission_id=mission.id, round=max_round + 1, label=rejected.label, composition=composition,
        product_ids=list(rejected.product_ids or []), promotion_type=rejected.promotion_type, benefit_text=benefit,
        price_usd=sale, promo_cost_usd=cost, target_rule=dump(target), quantity_cap=cap,
        rationale=copy_text("반려 사유를 반영해 대상을 좁히고 수량 상한을 걸었다.", "The rejection led to a narrower audience and a quantity limit.") if cap is not None else copy_text("반려 사유를 반영해 대상을 좁혔다.", "The rejection led to a narrower audience."),
        evidence=list(rejected.evidence or []),
    )
    db.add(revised)
    db.flush()
    simulation, sim_mode = simulate(db, mission, [revised], revised.round, trace)
    mode = "MODEL" if ai.mode == "MODEL" and sim_mode == "MODEL" else "FALLBACK_RULE"
    return StepResult({
        "rejectReason": reason,
        "constraints": constraints,
        "revisedStrategy": dump(strategy_out(revised, units)),
        "changes": changes,
        "feasibility": {"estimatedMonthlyUnits": units, "withinLimit": within},
        "simulation": simulation,
    }, mode)


# ---------------------------------------------------------------- 8 FINAL_EXPERIMENT


def final_strategy_id(rows: dict[int, StepRow]) -> str | None:
    s7 = rows.get(7)
    if s7 is not None and s7.status == "DONE" and s7.decision == "APPROVE":
        return ((s7.output or {}).get("revisedStrategy") or {}).get("id")
    return ((rows[6].output if rows.get(6) is not None else None) or {}).get("recommendedStrategyId")


def run_final_experiment(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    from services import experiments

    plan = load_plan(mission)
    strategy = db.get(StrategyRow, final_strategy_id(rows) or "")
    if strategy is None:
        raise RuntimeError("실험으로 낼 전략이 없다")
    me = rows[8]
    overrides = (me.decision_patch or {}) if me.decision == "REVISE" else {}
    target = _merge_segment(plan.segment, strategy.target_rule)
    if overrides.get("targetRule") is not None:
        target = _merge_segment(plan.segment, overrides["targetRule"])
    cap = overrides["quantityCap"] if "quantityCap" in overrides else strategy.quantity_cap
    with trace.step("tool", "count_eligible", input_summary=segment_text(target)) as h:
        eligible = len(experiments.eligible_user_ids(db, target))
        h["outputSummary"] = f"eligibleUsers={eligible}"
    return StepResult({
        "strategy": dump(strategy_out(strategy)),
        "targetRule": dump(target),
        "quantityCap": cap,
        "eligibleUsers": eligible,
        "twinRule": copy_text(TWIN_RULE, "Only show this offer when it meets the customer’s required criteria."),
        "followUpPlan": copy_text(FOLLOW_UP_PLAN, "Compare simulated choices with actual choices and hold reasons, "
                                  "then follow up with consumer research and A/B tests."),
    }, None)


# ---------------------------------------------------------------- 9 ROLLOUT_FEEDBACK


def run_rollout_feedback(db: Session, mission: MissionRow, rows: dict[int, StepRow], trace: Trace) -> StepResult:
    exp = db.scalars(select(Experiment).where(Experiment.mission_id == mission.id)
                     .order_by(Experiment.started_at.desc())).first()
    if exp is None:
        raise RuntimeError("실험이 만들어지지 않았다")
    trace.add_step("tool", "create_experiment", input_summary="step=8 APPROVE",
                   output_summary=f"status={exp.status}")
    return StepResult({"experimentId": exp.id}, None)


EXECUTORS = {
    1: run_plan, 2: run_consumer_insight, 3: run_market_analysis, 4: run_panel_and_candidates, 5: run_simulation,
    6: run_cost_and_differentiation, 7: run_revision, 8: run_final_experiment, 9: run_rollout_feedback,
}


# ---------------------------------------------------------------- 응답 만들기


def allowed_actions(step: StepRow) -> list[str]:
    """WAITING_DECISION 일 때만 채운다. 7단계 반려는 세 번까지."""
    if step.status != "WAITING_DECISION":
        return []
    actions = list(STEP_BY_NO[step.step_no].actions)
    if step.step_no == 7 and (step.run_count or 0) >= 3:
        actions.remove("REJECT")
    return actions


_PLAN_FIELD_NAMES = {
    "segment": "대상 조건", "competitorIds": "경쟁사", "strategyTypes": "전략 유형", "panelFilters": "패널 조건",
    "assumptions": "가정 값", "objective": "목표", "records": "볼 기록",
}


def stale_reason(step: StepRow, rows: dict[int, StepRow]) -> str | None:
    """다시 돌아야 하거나 다시 돈 이유. 그 단계보다 앞서 내려진 가장 최근의 수정·반려 결정으로 정한다."""
    if step.status != "STALE" and (step.run_count or 0) <= 1:
        return None
    until = step.started_at if step.status != "STALE" else None
    cands = [r for r in rows.values() if r.decision in ("REVISE", "REJECT") and r.decided_at is not None
             and (until is None or r.decided_at <= until)]
    if not cands:
        return None
    src = max(cands, key=lambda r: r.decided_at)
    if src.decision == "REJECT":
        return copy_text(f"{src.step_no}단계 반려를 반영해 다시 실행", f"Rerun after rejection at step {src.step_no}")
    if src.step_no == 1:
        keys = [k for k in (src.decision_patch or {}) if k in _PLAN_FIELD_NAMES]
        what = ", ".join(_PLAN_FIELD_NAMES[k] for k in keys) or "계획"
        return copy_text(f"1단계 계획 수정({what})으로 다시 실행", f"Rerun after plan changes ({', '.join(keys)})")
    if src.step_no == 4:
        return copy_text("4단계 패널·전략 수정으로 다시 실행", "Rerun after panel or strategy changes at step four")
    return copy_text(f"{src.step_no}단계 수정으로 다시 실행", f"Rerun after changes at step {src.step_no}")


def step_out(step: StepRow, rows: dict[int, StepRow]) -> MissionStep:
    d = STEP_BY_NO[step.step_no]
    ai = None
    if step.ai_mode and d.task:
        ms = int((step.finished_at - step.started_at).total_seconds() * 1000) \
            if step.finished_at and step.started_at else 0
        ai = AiMeta(task=d.task, mode=step.ai_mode, latency_ms=max(ms, 0), trace_id=step.trace_id)
    decision = None
    if step.decision and step.decided_at:
        decision = StepDecision(action=step.decision, reason=step.decision_reason, patch=step.decision_patch,
                                decided_at=iso(step.decided_at))
    return MissionStep(
        step_no=step.step_no, key=d.key, title=d.localized_title, status=step.status, run_count=step.run_count or 0,
        allowed_actions=allowed_actions(step), output=step.output, decision=decision,
        stale_reason=stale_reason(step, rows), error=step.error, ai=ai, started_at=iso(step.started_at),
        finished_at=iso(step.finished_at),
    )


def current_step_no(rows: dict[int, StepRow]) -> int:
    for n in sorted(rows):
        if rows[n].status in ("RUNNING", "WAITING_DECISION", "FAILED", "PENDING", "STALE"):
            return n
    return max(rows) if rows else 1


def mission_out(db: Session, mission: MissionRow) -> Mission:
    rows = step_rows(db, mission.id)
    plan = load_plan(mission)
    panel = None
    if mission.panel_id:
        p = db.get(panels.Panel, mission.panel_id)
        panel = panels.panel_out(db, p) if p else None
    # 전략별 예상 수량은 6단계(1차)와 7단계(수정 전략) 출력에서, 가상 선택 수는 simulation_results 에서
    units: dict[str, int] = {}
    out6 = (rows[6].output if rows.get(6) is not None else None) or {}
    for c in out6.get("comparison", []):
        units[c["strategyId"]] = c["estimatedMonthlyUnits"]
    out7 = (rows[7].output if rows.get(7) is not None else None) or {}
    if out7.get("revisedStrategy"):
        units[out7["revisedStrategy"]["id"]] = out7["feasibility"]["estimatedMonthlyUnits"]
    sims = db.execute(select(SimulationResult.round, SimulationResult.choice_strategy_id)
                      .where(SimulationResult.mission_id == mission.id)).all()
    per_round = Counter(r[0] for r in sims)
    per_strategy = Counter(r[1] for r in sims if r[1])
    strategies = []
    for s in db.scalars(select(StrategyRow).where(StrategyRow.mission_id == mission.id)
                        .order_by(StrategyRow.round, StrategyRow.label)).all():
        total = per_round.get(s.round or 1, 0)
        choice = PanelChoice(count=per_strategy.get(s.id, 0), share=round(per_strategy.get(s.id, 0) / total, 4)) \
            if total else None
        strategies.append(strategy_out(s, units.get(s.id), choice))
    exp = db.scalars(select(Experiment.id).where(Experiment.mission_id == mission.id)
                     .order_by(Experiment.started_at.desc())).first()
    return Mission(
        id=mission.id, goal_text=mission.goal_text or "", status=mission.status, current_step=mission.current_step or 1,
        plan=plan, panel=panel, steps=[step_out(rows[n], rows) for n in sorted(rows)], strategies=strategies,
        experiment_id=exp, updated_at=iso(mission.updated_at) or iso(now_utc()),
    )


__all__ = ["ACK_STEPS", "EXECUTORS", "STEP_DEFS", "StepResult", "mission_out", "step_rows", "current_step_no"]
