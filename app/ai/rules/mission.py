"""CMO 전략 에이전트(미션)의 규칙 대체. 기준: docs/06 3절 표의 "규칙 대체" 칸, 4절, 8절.

`LLM_MODE=mock`이거나 모델이 실패하면 이 함수들이 같은 출력 구조를 낸다.
문장은 고정 틀이고 숫자를 넣지 않는다. 숫자는 화면에서 코드 값으로 채운다.
예외를 던지지 않는다.
"""

from __future__ import annotations

from typing import Any

from ai.fallback import rule
from ai.tasks.analyze_market import AnalyzeMarketInput, AnalyzeMarketOutput, Observation
from ai.tasks.generate_strategies import GenerateStrategiesInput, GenerateStrategiesOutput, StrategyDraft
from ai.tasks.plan_mission import PlanMissionInput, PlanMissionOutput
from ai.tasks.predict_choice import NONE_KEY, ChoiceOption, PredictChoiceInput, PredictChoiceOutput
from ai.tasks.recommend_strategy import Differentiation, RecommendStrategyInput, RecommendStrategyOutput
from ai.tasks.revise_strategy import (
    Constraint,
    RevisedFields,
    ReviseStrategyInput,
    ReviseStrategyOutput,
    numbers_in,
)
from ai.tasks.write_insights import InsightDraft, WriteInsightsInput, WriteInsightsOutput
from core.language import copy_text, request_language
from schemas.admin import SegmentFilter
from schemas.mission import Assumptions, MissionPlan, PanelFilters, PlanStep
from schemas.mission_steps import STEP_DEFS

DEFAULT_STRATEGY_TYPES = ("BUNDLE_DISCOUNT", "SAMPLE_CHOICE", "DISCOUNT")
DEFAULT_RECORDS = ["HOLD_REASONS", "ROUTINES", "COMPETITOR_MENTIONS"]
# 가격이 아닌 사유. 반려 처리에서 대상을 좁힐 때 쓴다(docs/06 4-5절의 예)
NON_PRICE_CATEGORIES = ["FIT_ANXIETY", "COMBO_CONCERN", "ALREADY_OWNED"]


def fixed_plan_steps() -> list[PlanStep]:
    return [PlanStep(step_no=s.no, title=s.localized_title, tools=list(s.tools)) for s in STEP_DEFS]


# ---------------------------------------------------------------- plan_mission

_CATEGORY_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("SUNSCREEN", ("선크림", "선 크림", "자외선", "sunscreen", "sunblock", "spf")),
    ("TREATMENT", ("트리트먼트", "treatment")),
    ("MASK", ("마스크팩", "페이스 마스크", "face mask", "sheet mask")),
    ("EYE_CARE", ("아이크림", "eye cream")),
    ("SERUM", ("세럼", "에센스", "serum", "essence")),
    ("TONER", ("토너", "toner")),
    ("CLEANSER", ("클렌저", "클렌징", "cleanser")),
    ("MOISTURIZER", ("수분크림", "보습", "moisturizer", "크림")),
)
_FIRST_TIME_WORDS = ("처음", "첫 구매", "첫구매", "신규", "first", "new customer")


def _goal_category(text: str) -> str | None:
    lowered = text.casefold()
    for category, words in _CATEGORY_WORDS:
        if any(w in lowered for w in words):
            return category
    return None


@rule
def plan_mission(inp: PlanMissionInput) -> PlanMissionOutput:
    goal = inp.goal_text.strip()
    lowered = goal.casefold()
    category = _goal_category(goal)
    first_time = True if any(w in lowered for w in _FIRST_TIME_WORDS) else None
    plan = MissionPlan(
        objective=goal,
        # 시작은 넓은 대상. 관리자가 1단계에서 좁힐 수 있다(docs/03 4-2절의 예)
        segment=SegmentFilter(country="US", category=category, first_time_buyer=None),
        records=list(DEFAULT_RECORDS),
        competitor_ids=[c.id for c in inp.competitors],
        strategy_types=list(DEFAULT_STRATEGY_TYPES),
        panel_filters=PanelFilters(country="US", category=category, first_time_buyer=first_time),
        assumptions=Assumptions(monthly_first_time_buyers=inp.default_monthly_first_time_buyers),
        steps=fixed_plan_steps(),
    )
    notes = [
        copy_text("목표의 카테고리 낱말로 세운 기본 계획이다.", "The product category in the goal sets the initial plan."),
        copy_text(
            "대상은 넓게 잡았다. 첫 구매 고객으로 좁히려면 대상 조건을 고친다.",
            "The audience starts broad. Edit the filters to focus on first-time buyers."),
        copy_text(
            "월 첫 구매자 수는 예상 수량 계산에만 쓰는 가정 값이다.",
            "Monthly first-time buyers are an assumption used to estimate demand."),
    ]
    if category is None:
        notes.insert(0, copy_text("목표에서 상품 카테고리를 찾지 못해 카테고리 조건을 비웠다.", "The goal did not specify a product category."))
    return PlanMissionOutput(plan=plan, notes=notes)


# ---------------------------------------------------------------- write_insights

_CATEGORY_SENTENCES = {
    "FIT_ANXIETY": (
        "자기 피부에 맞을지 몰라 구매를 미루는 고객이 많다. 먼저 써 보고 고를 수 있는 혜택이 이 불안을 줄일 수 있다.",
        "Some shoppers hold off because they are unsure about fit. A sample could help them decide."),
    "ALREADY_OWNED": (
        "같은 종류의 제품이 이미 있어 세트 구성을 망설이는 고객이 많다.",
        "Some shoppers already own similar products and hesitate to buy a bundle."),
    "PRICE": ("가격이나 할인 때문에 미룬 고객도 있다.", "Some shoppers held off because of the price or discount."),
    "MIN_ORDER_SHIPPING": (
        "최소 구매액과 무료 배송 기준 때문에 단품 구매를 미룬 고객이 있다.",
        "Order minimums and shipping thresholds discouraged single-item purchases."),
    "COMBO_CONCERN": (
        "지금 쓰는 기초 제품과 같이 쓸 때를 걱정하는 고객이 있다.",
        "Some shoppers are unsure how the product fits their routine."),
    "SIZE": ("처음 써 보는 제품인데 용량이 많아 망설이는 고객이 있다.", "Some first-time buyers hesitate because of the size."),
    "OTHER": ("위 사유에 들지 않는 기타 사유도 있다.", "Other reasons also appear in the responses."),
}
_ROUTINE_SENTENCES = {
    "ownsMoisturizer": (
        "수분크림을 이미 쓰는 고객이 많아 수분크림이 든 세트는 구성이 겹칠 수 있다.",
        "A bundle with moisturizer may duplicate products that shoppers already use."),
    "layersBeforeSunscreen": (
        "아침에 여러 기초 제품을 쓰는 고객의 조합 후기를 확인한다.",
        "Check reviews from shoppers who layer products in their morning routine."),
}


@rule
def write_insights(inp: WriteInsightsInput) -> WriteInsightsOutput:
    """건수가 많은 사유 셋과 루틴 수치에 고정 문장을 붙인다."""
    if inp.denominator <= 0:
        return WriteInsightsOutput(insights=[])
    cats = sorted((f for f in inp.facts if f.key in _CATEGORY_SENTENCES and f.value > 0), key=lambda f: -f.value)
    out = [InsightDraft(text=copy_text(*_CATEGORY_SENTENCES[f.key]), supporting_labels=[f.key]) for f in cats[:3]]
    for f in inp.facts:
        if f.key in _ROUTINE_SENTENCES and f.value * 2 > inp.denominator:
            out.append(InsightDraft(text=copy_text(*_ROUTINE_SENTENCES[f.key]), supporting_labels=[f.key]))
    return WriteInsightsOutput(insights=out)


# ---------------------------------------------------------------- analyze_market

_OFFER_TYPE_NAMES = {
    "NEW_CUSTOMER": ("신규 고객 혜택", "new customer benefit"),
    "GIFT": ("증정 조건", "gift offer"),
    "SHIPPING": ("무료 배송 기준", "free shipping"),
    "PRODUCT_PRICE": ("상품 가격", "product price"),
}


@rule
def analyze_market(inp: AnalyzeMarketInput) -> AnalyzeMarketOutput:
    """최소 구매액·무료 배송 기준과 단품 가격을 비교한 고정 문장."""
    out: list[Observation] = []
    for o in inp.offers:
        kind = copy_text(*_OFFER_TYPE_NAMES.get(o.offer_type, ("조건", "offer")))
        if o.short_of_min_order_usd and o.short_of_min_order_usd > 0:
            if o.is_own:
                text = copy_text(
                    f"자사의 {kind}도 {inp.item_name} 하나만 사면 못 미친다.",
                    f"Buying {inp.item_name} alone falls below our {kind} threshold.")
            else:
                text = copy_text(
                    f"{o.competitor_name}의 {kind}은 {inp.item_name} 하나만 사는 고객에게는 닿지 않는다.",
                    f"Buying {inp.item_name} alone falls below the {kind} threshold at {o.competitor_name}.")
            out.append(Observation(text=text, ref_offer_ids=[o.id]))
        elif o.is_own and o.offer_type == "NEW_CUSTOMER":
            out.append(Observation(text=copy_text(
                "자사는 가입 고객에게 샘플 키트를 준다. 단품 구매에도 체험 혜택을 붙일 여지가 있다.",
                "New members receive a sample kit. A trial benefit could also accompany a single item."),
                                   ref_offer_ids=[o.id]))
    if inp.unverified_competitors:
        out.append(Observation(text=copy_text(
            f"{', '.join(inp.unverified_competitors)}는 값을 확인하지 못해 비교에서 뺐다.",
            f"The comparison excludes unverified terms from {', '.join(inp.unverified_competitors)}."),
                               ref_offer_ids=[]))
    return AnalyzeMarketOutput(observations=out)


# ---------------------------------------------------------------- generate_strategies


@rule
def generate_strategies(inp: GenerateStrategiesInput) -> GenerateStrategiesOutput:
    """계획의 strategyTypes 마다 시드 틀을 채운다. 가격과 건당 부담은 코드가 따로 계산한다."""
    products = {p.id: p for p in inp.products}
    focus = products.get(inp.focus_product_id)
    if focus is None:
        return GenerateStrategiesOutput(strategies=[])
    refs = {r.ref for r in inp.evidence_refs}

    def ev(*names: str) -> list[str]:
        return [n for n in names if n in refs]

    drafts: list[StrategyDraft] = []
    for t in inp.strategy_types:
        label = "ABCDEF"[len(drafts)]
        if t == "BUNDLE_DISCOUNT":
            bundle = next((p for p in inp.products if p.category == "SET" and focus.id in p.set_item_ids), None)
            if bundle is None:
                continue
            others = [products[i].name for i in bundle.set_item_ids if i in products and i != focus.id]
            drafts.append(StrategyDraft(
                label=label, composition=" + ".join([focus.name, *others]) + copy_text(" 기획 세트", " bundle"),
                product_ids=[bundle.id], promotion_type=t, benefit_text=copy_text(
                    "기획 세트 15% 할인",
                    "15% off the bundle"), discount_pct=15.0,
                rationale=copy_text(
                    "함께 쓸 제품까지 한 번에 사려는 고객을 겨냥한다. 같은 종류를 이미 가진 고객에게는 구성이 겹친다.",
                    "The bundle suits shoppers buying products together. Some items may overlap with their routine."),
                evidence_refs=ev("ALREADY_OWNED", "ownsMoisturizer"),
            ))
        elif t == "SAMPLE_CHOICE":
            samples = [p.id for p in inp.products if p.sample_available and p.id != focus.id]
            if not samples:
                continue
            drafts.append(StrategyDraft(
                label=label, composition=copy_text(f"{focus.name} 단품", f"{focus.name} individually"),
                product_ids=[focus.id, *samples], promotion_type=t,
                benefit_text=copy_text("원하는 샘플 하나 증정", "Choice of a free sample"), discount_pct=None,
                rationale=copy_text(
                    "피부에 맞을지 몰라 망설이는 고객이 다른 제품을 먼저 써 볼 수 있다. 단품 구매에도 붙는다.",
                    "Shoppers unsure about product fit can try another product with a single-item purchase."),
                evidence_refs=ev("FIT_ANXIETY", "MIN_ORDER_SHIPPING"),
            ))
        elif t == "DISCOUNT":
            drafts.append(StrategyDraft(
                label=label, composition=copy_text(f"{focus.name} 단품", f"{focus.name} individually"),
                product_ids=[focus.id], promotion_type=t,
                benefit_text=copy_text("단품 10% 할인", "10% off one item"), discount_pct=10.0,
                rationale=copy_text(
                    "가격 때문에 미룬 고객을 겨냥한다. 경쟁사가 쉽게 따라 할 수 있다.",
                    "This targets price-sensitive shoppers. Competitors can match the discount."),
                evidence_refs=ev("PRICE"),
            ))
        elif t == "ONE_PLUS_ONE":
            drafts.append(StrategyDraft(
                label=label, composition=copy_text(
                    f"{focus.name} 두 개",
                    f"Two units of {focus.name}"), product_ids=[focus.id], promotion_type=t,
                benefit_text="1+1", discount_pct=None,
                rationale=copy_text(
                    "많이 쓰는 고객을 겨냥한다. 처음 사는 고객에게는 양이 많다.",
                    "This suits frequent users. First-time buyers may find the quantity large."),
                evidence_refs=ev("SIZE"),
            ))
        else:  # GIFT, COLLAB_GIFT
            drafts.append(StrategyDraft(
                label=label, composition=copy_text(f"{focus.name} 단품", f"{focus.name} individually"),
                product_ids=[focus.id], promotion_type=t,
                benefit_text=(copy_text("구매 시 증정품", "Gift with purchase") if t == "GIFT" else
                              copy_text("구매 시 캐릭터 협업 증정품", "Character collaboration gift with purchase")),
                discount_pct=None,
                rationale=copy_text("증정품을 모으는 고객을 겨냥한다.", "This targets shoppers who collect gifts."), evidence_refs=[],
            ))
    return GenerateStrategiesOutput(strategies=drafts)


# ---------------------------------------------------------------- predict_choice

# 혜택 선호가 같은 묶음이면 조금 더 끌린다
_FAMILY = {
    "BUNDLE_DISCOUNT": "bundle", "ONE_PLUS_ONE": "bundle", "GIFT": "bundle", "COLLAB_GIFT": "bundle",
    "DISCOUNT": "price", "SAMPLE_CHOICE": "trial",
}
BUY_THRESHOLD = 2


def _crit(inp: PredictChoiceInput, key: str) -> Any:
    for c in inp.member.criteria:
        if c.key == key:
            return c.value
    return None


def _owned(inp: PredictChoiceInput) -> set[str]:
    owned = set(inp.member.routine)
    for c in inp.member.criteria:
        if c.key == "owned_category":
            values = c.value if isinstance(c.value, list) else [c.value]
            owned |= {str(v) for v in values if v}
    return owned


def _score(inp: PredictChoiceInput, opt: ChoiceOption, cheapest: float) -> tuple[int, list[str]] | None:
    if opt.blocked_by_required:
        return None
    score, why = 1, []
    pref = _crit(inp, "benefit_pref")
    if pref == opt.promotion_type:
        score += 3
        why.append(copy_text("원하던 혜택이라서", "it offers my preferred benefit"))
    elif pref and _FAMILY.get(str(pref)) == _FAMILY.get(opt.promotion_type):
        score += 1
        why.append(copy_text("좋아하는 혜택과 비슷해서", "the benefit resembles one I prefer"))
    if _crit(inp, "price_sensitivity") == "high" and opt.price_usd <= cheapest:
        score += 2
        why.append(copy_text("가장 싸서", "it costs the least"))
    budget = _crit(inp, "budget_usd")
    if isinstance(budget, (int, float)) and opt.price_usd > budget:
        score -= 3
        why.append("예산을 넘어서")
    owns_moist = "MOISTURIZER" in _owned(inp)
    if "MOISTURIZER" in opt.includes_categories:
        if owns_moist:
            score -= 2
            why.append("수분크림이 이미 있어 구성이 겹쳐서")
        elif _crit(inp, "skin_type") != "oily":
            score += 1
            why.append(copy_text("수분크림까지 한 번에 살 수 있어서", "I can buy moisturizer at the same time"))
    elif owns_moist:
        score += 1
        why.append(copy_text("가진 제품과 겹치지 않아서", "it complements what I already own"))
    size = _crit(inp, "size_pref")
    if size == "small":
        score += 1 if opt.promotion_type == "SAMPLE_CHOICE" else (-1 if opt.promotion_type == "BUNDLE_DISCOUNT" else 0)
    elif size == "large" and opt.promotion_type == "BUNDLE_DISCOUNT":
        score += 1
    trial = _crit(inp, "sensitivity") == "high" or any(
        c.key == "avoid_ingredient" and c.required for c in inp.member.criteria)
    if trial and opt.promotion_type == "SAMPLE_CHOICE" and opt.samples_ok > 0:
        score += 1
        why.append(copy_text("먼저 써 보고 고를 수 있어서", "I can try a sample first"))
    style = _crit(inp, "routine_style")
    if style in ("simple", "multi_step") and opt.promotion_type == "SAMPLE_CHOICE":
        score += 1
        why.append(copy_text("지금 루틴에 맞는지 샘플로 볼 수 있어서", "I can try a sample with my routine"))
    elif style == "minimal":
        if opt.promotion_type == "BUNDLE_DISCOUNT":
            score -= 1
        elif opt.promotion_type == "DISCOUNT":
            score += 1
            why.append(copy_text("제품 하나로 끝내고 싶어서", "I only want one product"))
    return score, why


@rule
def predict_choice(inp: PredictChoiceInput) -> PredictChoiceOutput:
    """혜택 선호와 가격 민감도 점수로 고른다. 가장 높은 점수가 기준보다 낮으면 사지 않는다."""
    if not inp.options:
        return PredictChoiceOutput(option_key=NONE_KEY, reason=copy_text(
            "고를 선택지가 없다.",
            "There are no options to choose from."))
    cheapest = min(o.price_usd for o in inp.options)
    best: tuple[int, float, str, list[str]] | None = None
    for opt in inp.options:
        scored = _score(inp, opt, cheapest)
        if scored is None:
            continue
        score, why = scored
        cand = (score, -opt.price_usd, opt.key, why)
        if best is None or cand[:2] > best[:2]:
            best = cand
    if best is None:
        return PredictChoiceOutput(option_key=NONE_KEY, reason=copy_text(
            "모든 선택지에 피하는 성분이 있어 사지 않는다.",
            "Every option includes an ingredient I avoid."))
    if best[0] < BUY_THRESHOLD:
        return PredictChoiceOutput(option_key=NONE_KEY, reason=copy_text(
            "고를 만큼 맞는 선택지가 없어 사지 않는다.",
            "None of the options fits my preferences."))
    why = [w for w in best[3] if w not in ("예산을 넘어서", "수분크림이 이미 있어 구성이 겹쳐서")]
    reason = (", ".join(why[:2]) + " 고른다.") if why else "무난해서 고른다."
    if request_language.get() == "en":
        reason = "I chose it because " + " and ".join(why[:2]) + "." if why else "It fits my preferences."
    return PredictChoiceOutput(option_key=best[2], reason=reason)


# ---------------------------------------------------------------- recommend_strategy

_DIFFERENTIATION = {
    "SAMPLE_CHOICE": (
        "경쟁사의 신규 고객 혜택은 최소 구매액이 있어 단품 구매에는 닿지 않는다. 샘플 선택은 단품에도 붙는다.",
        "Competitor welcome benefits have order minimums. The sample choice also applies to a single item."),
    "BUNDLE_DISCOUNT": (
        "세트 할인은 경쟁사도 흔히 쓰는 방식이다. 같은 종류를 이미 가진 고객에게는 구성이 겹친다.",
        "Competitors also discount bundles. A bundle may duplicate products shoppers already own."),
    "DISCOUNT": ("가격 할인은 경쟁사가 바로 따라 할 수 있다.", "Competitors can match a price discount."),
    "ONE_PLUS_ONE": ("처음 사는 고객에게는 양이 많다.", "The quantity may be too large for first-time buyers."),
    "GIFT": ("증정품이 구매 불안을 줄이지는 않는다.", "A gift does not address doubts about product fit."),
    "COLLAB_GIFT": ("협업 증정품은 모으는 고객에게만 끌린다.", "A collaboration gift mainly appeals to collectors."),
}


@rule
def recommend_strategy(inp: RecommendStrategyInput) -> RecommendStrategyOutput:
    """가격이 아닌 사유의 비율이 절반 이상이면 SAMPLE_CHOICE, 아니면 가상 선택이 가장 많은 전략."""
    if not inp.strategies:
        return RecommendStrategyOutput(recommended_label="", differentiation=[],
                                       reason=copy_text("비교할 전략이 없다.", "There are no strategies to compare."))
    sample = next((s for s in inp.strategies if s.promotion_type == "SAMPLE_CHOICE"), None)
    by_panel = sorted(inp.strategies, key=lambda s: (-s.panel_choice_count, s.promo_cost_usd, s.label))[0]
    pick = sample if sample is not None and inp.non_price_share >= 0.5 else by_panel
    parts = []
    if pick is sample and inp.non_price_share >= 0.5:
        parts.append(copy_text(
            "가격이 아닌 사유로 미룬 고객이 절반을 넘는다.",
            "At least half of the reasons for holding off were unrelated to price."))
    if pick.promo_cost_usd <= min(s.promo_cost_usd for s in inp.strategies):
        parts.append(copy_text("건당 부담이 가장 낮다.", "This has the lowest cost per order."))
    if pick.panel_choice_count >= max(s.panel_choice_count for s in inp.strategies):
        parts.append(copy_text("가상 선택에서 가장 많이 골랐다.", "This received the most simulated choices."))
    unknown = ("차별점을 정리하지 못했다.", "No distinction was identified.")
    diffs = [Differentiation(label=s.label, text=copy_text(*_DIFFERENTIATION.get(s.promotion_type, unknown)))
             for s in inp.strategies]
    return RecommendStrategyOutput(
        recommended_label=pick.label, differentiation=diffs,
        reason=" ".join(parts) or copy_text("비교한 전략 중 가장 무난하다.", "This is the best fit among the options compared."))


# ---------------------------------------------------------------- revise_strategy

_STOCK_WORDS = ("재고", "수량", "stock", "inventory", "개")
_BUDGET_WORDS = ("예산", "budget", "달러", "$", "usd")


@rule
def revise_strategy(inp: ReviseStrategyInput) -> ReviseStrategyOutput:
    """숫자와 "재고", "예산" 낱말로 상한을 뽑고 대상을 비가격 사유로 좁힌다."""
    reason = inp.reason or ""
    lowered = reason.casefold()
    nums = sorted(numbers_in(reason), reverse=True)
    constraints: list[Constraint] = []
    stock = inp.stock_limit
    budget = inp.budget_usd
    if stock is None and nums and any(w in lowered for w in _STOCK_WORDS) and not any(w in lowered for w in ("예산", "budget")):
        stock = int(nums[0])
    if budget is None and nums and any(w in lowered for w in _BUDGET_WORDS) and stock is None:
        budget = nums[0]
    if stock is not None:
        constraints.append(Constraint(type="STOCK_LIMIT", value=float(stock), text=copy_text(
            "샘플 재고 상한",
            "Sample stock limit")))
    elif any(w in lowered for w in ("재고", "stock", "inventory")):
        constraints.append(Constraint(type="STOCK_LIMIT", value=None, text=reason[:200]))
    if budget is not None:
        constraints.append(Constraint(type="BUDGET_LIMIT", value=float(budget), text=copy_text(
            "프로모션 예산 상한",
            "Promotion budget limit")))
    if not constraints:
        constraints.append(Constraint(type="OTHER", value=None, text=reason[:200]))
    base = inp.rejected.target_rule or SegmentFilter()
    target = base.model_copy(update={"signal_categories": list(NON_PRICE_CATEGORIES)})
    return ReviseStrategyOutput(
        constraints=constraints,
        revised=RevisedFields(
            target_rule=target,
            quantity_cap=int(stock) if stock is not None else None,
            benefit_text=inp.rejected.benefit_text,
            composition=inp.rejected.composition,
        ),
        changes=[],
    )
