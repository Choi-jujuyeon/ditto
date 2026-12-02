"""혜택 금액 계산. 기준: docs/04 8절(BENEFIT 의 금액은 코드가 계산), docs/06 1절.

모델은 금액을 쓰지 않는다. 화면의 금액은 여기서 계산한 값으로 채운다. 단위는 미국 달러, 소수 둘째 자리.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from core.language import copy_text
from db.models import Product, Promotion

CENT = Decimal("0.01")


def money(value: Decimal | float | int | None) -> Decimal:
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def fmt(value: Decimal) -> str:
    """12.6 → "12.60달러", 18 → "18달러"."""
    v = money(value)
    text = f"{v:.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    return copy_text(f"{text}달러", f"${text}")


@dataclass(frozen=True)
class OfferCalc:
    list_price: Decimal
    final_price: Decimal          # 내는 돈
    units: int                    # 받는 개수(1+1 이면 2)
    unit_price: Decimal           # 개당 값
    saving: Decimal               # 정가 대비 아끼는 돈(개수 기준)
    gift_text: str | None
    promotion_type: str | None

    @property
    def saving_ratio(self) -> float:
        base = self.list_price * self.units
        return float(self.saving / base) if base else 0.0


def calc_offer(product: Product, promotion: Promotion | None) -> OfferCalc:
    """상품 하나와 프로모션 하나의 내는 돈, 개당 값, 아끼는 돈."""
    list_price = money(product.price_usd)
    if promotion is None:
        return OfferCalc(list_price, list_price, 1, list_price, money(0), None, None)
    ptype = promotion.type
    if ptype == "ONE_PLUS_ONE":
        final = money(promotion.price_after_usd if promotion.price_after_usd is not None else list_price)
        unit = money(final / 2)
        return OfferCalc(list_price, final, 2, unit, money(list_price * 2 - final), None, ptype)
    if promotion.price_after_usd is not None:
        final = money(promotion.price_after_usd)
    elif promotion.discount_pct is not None:
        final = money(list_price * (Decimal(100) - Decimal(str(promotion.discount_pct))) / Decimal(100))
    else:
        final = list_price
    gift = promotion.gift_text if ptype in ("GIFT", "COLLAB_GIFT") else None
    return OfferCalc(list_price, final, 1, final, money(list_price - final), gift, ptype)


def describe_offer(calc: OfferCalc) -> str:
    """BENEFIT 영역의 코드 문장. 금액은 계산 값 그대로."""
    if calc.promotion_type is None:
        return copy_text(f"지금 진행 중인 혜택은 없어요. 정가 {fmt(calc.list_price)}예요.", f"No current offer. The regular price is {fmt(calc.list_price)}.")
    if calc.promotion_type == "ONE_PLUS_ONE":
        return copy_text(f"두 개에 {fmt(calc.final_price)}, 한 개에 {fmt(calc.unit_price)}꼴이에요(정가 {fmt(calc.list_price)}).", f"Two for {fmt(calc.final_price)}, or {fmt(calc.unit_price)} each. Regular price: {fmt(calc.list_price)} each.")
    parts = []
    if calc.saving > 0:
        parts.append(copy_text(f"정가 {fmt(calc.list_price)}에서 {fmt(calc.saving)} 내린 {fmt(calc.final_price)}예요.", f"Pay {fmt(calc.final_price)}, saving {fmt(calc.saving)} off the regular price of {fmt(calc.list_price)}."))
    else:
        parts.append(copy_text(f"가격은 정가 그대로 {fmt(calc.final_price)}예요.", f"The price is {fmt(calc.final_price)}."))
    if calc.gift_text:
        parts.append(copy_text(f"증정품: {calc.gift_text}.", f"Gift with purchase: {calc.gift_text}."))
    return " ".join(parts)


@dataclass(frozen=True)
class SetCalc:
    set_final: Decimal                 # 세트를 사면 내는 돈
    components_total: Decimal          # 구성품 정가 합
    needed_total: Decimal              # 이미 가진 것을 뺀 구성품 정가 합
    overlap_names: list[str]
    needed_ids: list[str]


def calc_set(set_offer: OfferCalc, components: list[Product], owned_categories: set[str]) -> SetCalc:
    total = money(sum((money(p.price_usd) for p in components), Decimal(0)))
    overlap = [p for p in components if p.category in owned_categories]
    needed = [p for p in components if p.category not in owned_categories]
    needed_total = money(sum((money(p.price_usd) for p in needed), Decimal(0)))
    return SetCalc(set_offer.final_price, total, needed_total, [p.name or p.id for p in overlap], [p.id for p in needed])


def describe_set(calc: SetCalc) -> str:
    text = copy_text(f"세트는 {fmt(calc.set_final)}이고 구성품 정가 합은 {fmt(calc.components_total)}예요.", f"The set costs {fmt(calc.set_final)}. Its items would cost {fmt(calc.components_total)} at regular price.")
    if calc.overlap_names and calc.needed_ids:
        text += copy_text(f" 이미 가진 것을 빼고 필요한 것만 사면 정가로 {fmt(calc.needed_total)}예요.", f" The items you do not already own cost {fmt(calc.needed_total)} at regular price.")
    return text


# ---------------------------------------------------------------- 미션 (M3). docs/06 4-3절의 코드 계산


def mission_sale_price(list_price: Decimal | float, promotion_type: str, discount_pct: float | None) -> Decimal:
    """판매가. 할인 유형이면 정가에서 할인율만큼 뺀다. 나머지는 정가 그대로."""
    price = money(list_price)
    if promotion_type in ("DISCOUNT", "BUNDLE_DISCOUNT") and discount_pct:
        return money(price * (Decimal("1") - Decimal(str(discount_pct)) / Decimal("100")))
    return price


def mission_promo_cost(
    promotion_type: str,
    list_price: Decimal | float,
    sale_price: Decimal | float,
    *,
    sample_costs: list[Decimal | float] | None = None,
    unit_cost: Decimal | float | None = None,
) -> Decimal:
    """건당 부담. 할인이면 정가와 판매가의 차이, 샘플 선택이면 샘플 원가(고를 수 있는 샘플 중 가장 비싼 것),
    1+1이면 한 개의 원가. 그 밖의 유형은 값을 모르므로 0.
    """
    if promotion_type in ("DISCOUNT", "BUNDLE_DISCOUNT"):
        return money(max(Decimal("0"), money(list_price) - money(sale_price)))
    if promotion_type == "SAMPLE_CHOICE":
        costs = [money(c) for c in (sample_costs or []) if c is not None]
        return max(costs) if costs else money(0)
    if promotion_type == "ONE_PLUS_ONE":
        return money(unit_cost)
    return money(0)


def mission_estimated_units(monthly_first_time_buyers: int, target_count: int, denominator: int) -> int:
    """estimatedMonthlyUnits = monthlyFirstTimeBuyers × (대상 수 ÷ 분모), 반올림. 분모가 0이면 0."""
    if denominator <= 0 or target_count <= 0:
        return 0
    value = Decimal(monthly_first_time_buyers) * Decimal(target_count) / Decimal(denominator)
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def mission_monthly_cost(units: int, promo_cost: Decimal | float) -> Decimal:
    return money(Decimal(units) * money(promo_cost))


def mission_cap_from_budget(budget_usd: float, promo_cost: Decimal | float) -> int | None:
    """예산 상한을 수량 상한으로 바꾼다. 건당 부담이 0이면 상한을 걸 수 없다(None)."""
    cost = money(promo_cost)
    if cost <= 0:
        return None
    return int((Decimal(str(budget_usd)) / cost).to_integral_value(rounding="ROUND_FLOOR"))
