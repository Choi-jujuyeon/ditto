"""상품 하나를 Twin 기준으로 판정한다(코드). Twin Test 와 Twin Pick 이 같이 쓴다. 기준: docs/04 8절·9절.

영역은 셋: product(제품), routine(루틴), benefit(혜택). 판정 한 칸(Item)은 MATCH, CONFLICT, NEUTRAL 중 하나다.
판단할 근거가 없는 기준은 칸을 만들지 않는다(건수에 넣지 않는다).

- 영역 점수 = Σ(부호 × 가중치) ÷ Σ(가중치). 부호는 MATCH +1, CONFLICT −1, NEUTRAL 0. 가중치는 기준의 weight
  (유사 조합 후기로 판정한 칸은 그 절반).
- 총점 = 0.4 × product + 0.3 × routine + 0.3 × benefit. 칸이 없는 영역은 0.
- FitLevel: 일치 비율 0.75 이상이고 충돌이 없으면 HIGH, 0.4 이상이면 MEDIUM, 그 아래 LOW, 칸이 없으면 CHECK.

후기로 판정하는 기준(skin_type, layering_frequency)은 그 특성이 적힌 후기의 평균 별점으로 정한다:
4 이상 MATCH, 2.5 이하 CONFLICT, 그 사이 NEUTRAL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.guards import find_avoided_ingredients
from db.models import Product, Promotion, Review, RoutineItem, TwinCriterion
from services import conditions, pricing
from core.language import copy_text
from services.catalog_sources import possible_ingredients, unresolved_label
from services.conditions import ConditionalNote, ConditionalNotes, UseContext
from services.reviews import TEXTURE_CLASS, Partner, find_evidence
from services.twin import category_word, ingredient_word, josa, value_label

AREA_WEIGHTS = {"product": 0.4, "routine": 0.3, "benefit": 0.3}
SIMILAR_STRENGTH = 0.5
# 같은 피부에 겹쳐 바르는 카테고리. 이것들끼리 조합을 본다
LAYER_CATEGORIES = frozenset({"SUNSCREEN", "MOISTURIZER", "TREATMENT", "EYE_CARE", "SERUM", "TONER"})
MATCH, CONFLICT, NEUTRAL = "MATCH", "CONFLICT", "NEUTRAL"
# 이 판정이 점수에 쓰는 키. 조건이 붙은 owned_category 는 지금처럼 쓰지 않는다(owned_categories)
CONDITIONAL_KEYS = frozenset({
    "avoid_ingredient", "texture", "skin_type", "layering_frequency", "scent", "finish", "prefer_ingredient", "brand",
    "budget_usd", "benefit_pref", "price_sensitivity",
})


@dataclass
class Item:
    area: str
    key: str
    label: str
    outcome: str
    weight: float = 1.0
    criterion_id: str | None = None


@dataclass
class ComboResult:
    partner: Partner
    level: str          # DIRECT_COMBO | SIMILAR_COMBO | NONE
    avg_rating: float | None
    review_ids: list[str] = field(default_factory=list)


@dataclass
class Judgment:
    product: Product
    components: list[Product]
    promotion: Promotion | None
    offer: pricing.OfferCalc
    avoided: list[str]
    possibly_avoided: list[str]
    unresolved_avoid: list[str]
    required_hit: list[str]
    items: list[Item]
    combos: list[ComboResult]
    overlap: list[Product]
    review_count: int
    # 조건이 붙은 기준을 어떻게 다뤘는지(docs/06 12절). 조건 없는 기준은 여기 없다
    conditional: ConditionalNotes = field(default_factory=ConditionalNotes)
    context: UseContext | None = None

    def area_items(self, area: str) -> list[Item]:
        return [i for i in self.items if i.area == area]

    def area_score(self, area: str) -> float:
        items = self.area_items(area)
        total = sum(i.weight for i in items)
        if not total:
            return 0.0
        signed = sum(i.weight * (1 if i.outcome == MATCH else -1 if i.outcome == CONFLICT else 0) for i in items)
        return signed / total

    def score(self) -> float:
        return sum(w * self.area_score(a) for a, w in AREA_WEIGHTS.items())

    def level(self, area: str) -> str:
        return fit_level(self.area_items(area))

    def counts(self) -> tuple[int, int, int]:
        matched = sum(1 for i in self.items if i.outcome == MATCH)
        conflicts = sum(1 for i in self.items if i.outcome == CONFLICT)
        return matched, conflicts, len(self.items)

    @property
    def evidence_level(self) -> str:
        levels = {c.level for c in self.combos}
        if "DIRECT_COMBO" in levels:
            return "DIRECT_COMBO"
        if "SIMILAR_COMBO" in levels:
            return "SIMILAR_COMBO"
        if self.review_count:
            return "PRODUCT_REVIEW"
        if self.product.usage_note and not self.product.id.startswith("prod_kaggle_"):
            return "OFFICIAL_INFO"
        return "NONE"

    @property
    def excluded(self) -> bool:
        return bool(self.required_hit)


def fit_level(items: Iterable[Item]) -> str:
    items = list(items)
    if not items:
        return "CHECK"
    matched = sum(1 for i in items if i.outcome == MATCH)
    conflicts = sum(1 for i in items if i.outcome == CONFLICT)
    ratio = matched / len(items)
    if ratio >= 0.75 and conflicts == 0:
        return "HIGH"
    if ratio >= 0.4:
        return "MEDIUM"
    return "LOW"


def rating_outcome(ratings: list[int]) -> tuple[str, float] | None:
    if not ratings:
        return None
    avg = sum(ratings) / len(ratings)
    if avg >= 4:
        return MATCH, avg
    if avg <= 2.5:
        return CONFLICT, avg
    return NEUTRAL, avg


def active_promotion(db: Session, product_id: str) -> Promotion | None:
    """실험이 아닌 진행 중 프로모션 하나(ID 순 첫째). 실험 선택지는 /offers 로만 보인다."""
    return db.scalar(
        select(Promotion)
        .where(Promotion.product_id == product_id, Promotion.active.is_(True), Promotion.experiment_id.is_(None))
        .order_by(Promotion.id)
    )


def set_components(db: Session, product: Product) -> list[Product]:
    if not product.set_items:
        return []
    ids = [i.get("productId") for i in product.set_items]
    found = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(ids)))}
    return [found[i] for i in ids if i in found]


def owned_categories(criteria: Iterable[TwinCriterion], routine: Iterable[RoutineItem]) -> set[str]:
    owned: set[str] = set()
    for c in criteria:
        if c.key == "owned_category" and not c.condition:
            owned |= set(c.value if isinstance(c.value, list) else [c.value])
    for r in routine:
        if r.category and (r.status or "IN_USE") in ("IN_USE", "OWNED"):
            owned.add(r.category)
    return owned


def routine_partners(db: Session, routine: Iterable[RoutineItem]) -> list[Partner]:
    partners = []
    for r in routine:
        if (r.status or "IN_USE") != "IN_USE" or r.category not in LAYER_CATEGORIES:
            continue
        product = db.get(Product, r.product_id) if r.product_id else None
        name = (product.name if product else None) or r.custom_name or category_word(r.category)
        partners.append(Partner(product_id=r.product_id, category=r.category,
                                texture=product.texture if product else None, name=name, in_routine=True))
    return partners


def product_partner(p: Product, *, in_routine: bool) -> Partner:
    return Partner(product_id=p.id, category=p.category, texture=p.texture, name=p.name or p.id, in_routine=in_routine)


def combo_result(db: Session, product: Product, partner: Partner) -> ComboResult:
    direct = find_evidence(db, product.id, partners=[partner], limit=0, levels=["DIRECT_COMBO"])
    if direct:
        ratings = [e.review.rating for e in direct if e.review.rating is not None]
        avg = sum(ratings) / len(ratings) if ratings else None
        return ComboResult(partner, "DIRECT_COMBO", avg, [e.review.id for e in direct])
    similar = find_evidence(db, product.id, partners=[partner], limit=0, levels=["SIMILAR_COMBO"])
    if similar:
        ratings = [e.review.rating for e in similar if e.review.rating is not None]
        avg = sum(ratings) / len(ratings) if ratings else None
        return ComboResult(partner, "SIMILAR_COMBO", avg, [e.review.id for e in similar])
    return ComboResult(partner, "NONE", None, [])


def _texture_of(product: Product, components: list[Product], requested_category: str | None) -> str | None:
    if product.texture:
        return product.texture
    for c in components:
        if requested_category and c.category == requested_category and c.texture:
            return c.texture
    for c in components:
        if c.texture:
            return c.texture
    return None


@dataclass
class FitInputs:
    count: int = 0
    has_combo: bool = False
    mean_ratings: dict[str, float] = field(default_factory=dict)
    promotion: Promotion | None = None


def load_fit_inputs(db: Session, product_ids: list[str], criteria: list[TwinCriterion]) -> dict[str, FitInputs]:
    """Aggregate the same evidence for a single product or an entire candidate category."""
    result = {pid: FitInputs() for pid in product_ids}
    if not result:
        return result
    attrs = {}
    for criterion in criteria:
        if criterion.key == "skin_type":
            attrs[criterion.id] = {"skinType": criterion.value}
        elif criterion.key == "layering_frequency" and criterion.value in ("daily", "rarely"):
            attrs[criterion.id] = {"layersDaily": criterion.value == "daily"}
    ratings = [func.avg(Review.rating).filter(Review.reviewer_attrs.contains(value)) for value in attrs.values()]
    rows = db.execute(select(
        Review.product_id, func.count(), func.bool_or(func.jsonb_array_length(Review.used_with) > 0), *ratings
    ).where(Review.product_id.in_(product_ids), Review.source.is_distinct_from("KAGGLE_ARCHIVE"))
      .group_by(Review.product_id))
    for pid, count, combo, *means in rows:
        result[pid] = FitInputs(count, bool(combo), {k: float(v) for k, v in zip(attrs, means) if v is not None})
    offers = db.scalars(select(Promotion).where(Promotion.product_id.in_(product_ids), Promotion.active.is_(True),
                                               Promotion.experiment_id.is_(None)).order_by(Promotion.id))
    for offer in offers:
        if result[offer.product_id].promotion is None:
            result[offer.product_id].promotion = offer
    return result


def judge(
    db: Session,
    product: Product,
    *,
    criteria: list[TwinCriterion],
    routine: list[RoutineItem],
    partners: list[Partner] | None = None,
    requested_category: str | None = None,
    promotion: Promotion | None = None,
    inputs: FitInputs | None = None,
    context: UseContext | None = None,
) -> Judgment:
    """partners 를 주지 않으면 내 루틴(쓰는 중)의 겹쳐 바르는 제품을 같이 쓸 제품으로 본다.

    context 를 주지 않으면 상품 종류의 기본값(선크림은 아침)만으로 상황을 만든다. 조건이 없는 기준의 판정은
    context 와 상관없이 같다.
    """
    components = set_components(db, product)
    if inputs is None:
        inputs = load_fit_inputs(db, [product.id], criteria)[product.id]
    promo = promotion if promotion is not None else inputs.promotion
    offer = pricing.calc_offer(product, promo)
    items: list[Item] = []

    # 조건이 붙은 기준: 적용(그대로 판정), 적용 안 함(칸을 만들지 않음), 모름(중립 칸, 필수 제외 안 함)
    kind = requested_category if product.category == "SET" and requested_category else product.category
    if context is None:
        context = conditions.build_context(kind)
    notes = ConditionalNotes()
    skipped_ids: set[str] = set()
    neutral_ids: set[str] = set()
    applied_ids: set[str] = set()
    if any(c.condition and c.key in CONDITIONAL_KEYS and c.id for c in criteria):
        owned_now = owned_categories(criteria, routine)
        kinds = {kind}  # 세트는 요청한 종류로 본다(한 번의 추천 안에서 모든 후보가 같은 상황)
        for c in criteria:
            if not (c.condition and c.key in CONDITIONAL_KEYS and c.id):
                continue
            status, slot, reason = conditions.evaluate(c.condition, context, kinds=kinds, owned=owned_now)
            label = f"{conditions.frame_label(c.condition)} {value_label(c.key, c.value)}".strip()
            notes.add(ConditionalNote(criterion_id=c.id, label=label, reason=reason, slot=slot, status=status))
            {conditions.APPLIED: applied_ids, conditions.SKIPPED: skipped_ids,
             conditions.UNKNOWN: neutral_ids}[status].add(c.id)
        criteria = [c for c in criteria if c.id not in skipped_ids]

    def add(item: Item) -> None:
        if item.criterion_id in neutral_ids:
            item.outcome = NEUTRAL
        elif item.criterion_id in applied_ids:
            c = by_id[item.criterion_id]
            item.label = f"{conditions.frame_label(c.condition)} {item.label}"
        items.append(item)

    by_id = {c.id: c for c in criteria}

    # 필수 제외와 기피 성분 (문자열 대조, docs/06 6절). 모르는 조건의 기피 성분은 제외에 쓰지 않는다
    avoid_all = [c for c in criteria if c.key == "avoid_ingredient"]
    avoid = [c for c in avoid_all if c.id not in neutral_ids]
    avoided = find_avoided_ingredients([str(c.value) for c in avoid], product.full_ingredients or "")
    conditional = possible_ingredients(product.id)
    possible = find_avoided_ingredients([str(c.value) for c in avoid if str(c.value) not in avoided], conditional)
    unknown = [str(c.value) for c in avoid if str(c.value) not in avoided + possible] if unresolved_label(product.id) else []
    required_hit = [str(c.value) for c in avoid if c.required and str(c.value) in avoided + possible + unknown]
    for c in avoid_all:
        word = ingredient_word(c.value)
        if c.id in neutral_ids:
            hit = bool(find_avoided_ingredients([str(c.value)], product.full_ingredients or ""))
            add(Item("product", "avoid_ingredient", copy_text(f"{word} 들어 있음", f"contains {word}") if hit else copy_text(f"등록된 성분표에서 {word} 미발견", f"the available label does not list {word}"),
                     NEUTRAL, _w(c), c.id))
            continue
        if str(c.value) in unknown:
            add(Item("product", "avoid_ingredient", copy_text(f"원문에서 {word} 구분 불명확", f"the label is unclear about {word}"), NEUTRAL, _w(c), c.id))
            continue
        if str(c.value) in possible:
            add(Item("product", "avoid_ingredient", copy_text(f"옵션별 {word} 함유 가능", f"some variants may contain {word}"), NEUTRAL, _w(c), c.id))
            continue
        hit = str(c.value) in avoided
        add(Item("product", "avoid_ingredient", copy_text(f"{word} 들어 있음", f"contains {word}") if hit else copy_text(f"등록된 성분표에서 {word} 미발견", f"the available label does not list {word}"),
                          CONFLICT if hit else MATCH, _w(c), c.id))

    texture = _texture_of(product, components, requested_category)
    for c in criteria:
        w = _w(c)
        if c.key == "texture" and texture:
            same = TEXTURE_CLASS.get(texture) == TEXTURE_CLASS.get(str(c.value), str(c.value))
            add(Item("product", "texture", value_label("texture", c.value), MATCH if same else NEUTRAL, w, c.id))
        elif c.key in ("skin_type", "layering_frequency"):
            avg = inputs.mean_ratings.get(c.id)
            if avg is not None:
                outcome = MATCH if avg >= 4 else CONFLICT if avg <= 2.5 else NEUTRAL
                add(Item("product", c.key, copy_text(f"{value_label(c.key, c.value)} 후기", f"reviews for {value_label(c.key, c.value)}"), outcome, w, c.id))
        elif c.key == "scent" and product.scent:
            unscented = str(c.value).casefold() in ("none", "unscented", "무향")
            ok = (product.scent == "none") if unscented else (product.scent == c.value)
            add(Item("product", "scent", value_label("scent", c.value), MATCH if ok else NEUTRAL, w, c.id))
        elif c.key == "finish" and product.finish:
            add(Item("product", "finish", value_label("finish", c.value),
                              MATCH if product.finish == c.value else NEUTRAL, w, c.id))
        elif c.key == "prefer_ingredient":
            ok = bool(find_avoided_ingredients([str(c.value)], product.full_ingredients or ""))
            add(Item("product", "prefer_ingredient", copy_text(f"{c.value} 포함", f"contains {c.value}"), MATCH if ok else NEUTRAL, w, c.id))
        elif c.key == "brand":
            ok = str(c.value).casefold() in (product.brand or "").casefold()
            add(Item("product", "brand", copy_text(f"{c.value} 브랜드", f"brand: {c.value}"), MATCH if ok else NEUTRAL, w, c.id))

    # 루틴: 가진 제품과의 중복, 같이 쓸 제품과의 조합 후기
    owned = owned_categories(criteria, routine)
    own_criterion = next((c for c in criteria if c.key == "owned_category" and not c.condition), None)
    pieces = components or [product]
    overlap = [p for p in components if p.category in owned]
    if own_criterion is not None or overlap:
        w = _w(own_criterion) if own_criterion is not None else 1.0
        cid = own_criterion.id if own_criterion is not None else None
        if overlap:
            names = ", ".join(category_word(p.category) for p in overlap)
            add(Item("routine", "owned_category", copy_text(f"가진 {josa(names, "과", "와")} 겹침", f"overlaps with products you own: {names}"), CONFLICT, w, cid))
        else:
            add(Item("routine", "owned_category", copy_text("가진 제품과 겹치지 않음", "no overlap with products you own"), MATCH, w, cid))

    own_categories = {p.category for p in pieces}
    if partners is None:
        partners = [p for p in routine_partners(db, routine) if p.category not in own_categories]
    combos = [combo_result(db, product, partner) if inputs.has_combo else ComboResult(partner, "NONE", None)
              for partner in partners]
    for combo in combos:
        if combo.level == "NONE" or combo.avg_rating is None:
            continue
        outcome = MATCH if combo.avg_rating >= 4 else CONFLICT if combo.avg_rating <= 2.5 else NEUTRAL
        strength = 1.0 if combo.level == "DIRECT_COMBO" else SIMILAR_STRENGTH
        kind = copy_text("같이 쓴 후기", "reviews of this combination with") if combo.level == "DIRECT_COMBO" else copy_text("비슷한 제품과 쓴 후기", "reviews of a similar combination with")
        add(Item("routine", "routine", copy_text(f"{josa(combo.partner.name, "과", "와")} {kind}", f"{kind} {combo.partner.name}"), outcome, strength))

    # 혜택: 예산, 혜택 선호, 가격 민감도
    for c in criteria:
        w = _w(c)
        if c.key == "budget_usd":
            if product.price_usd is None or product.id.startswith("prod_kaggle_"):
                continue
            try:
                budget = pricing.money(float(c.value))
            except (TypeError, ValueError):
                continue
            ok = offer.unit_price <= budget
            add(Item("benefit", "budget_usd", copy_text("예산 안", "within budget") if ok else copy_text("예산 넘음", "over budget"), MATCH if ok else CONFLICT, w, c.id))
        elif c.key == "benefit_pref":
            label = value_label("benefit_pref", c.value)
            if promo is not None and promo.type == c.value:
                add(Item("benefit", "benefit_pref", label, MATCH, w, c.id))
            elif product.category == "SET" and c.value != "BUNDLE_DISCOUNT":
                add(Item("benefit", "benefit_pref", copy_text(f"세트 구성은 {josa(label, "과", "와")} 다름", f"bundle differs from your preference for {label}"), CONFLICT, w, c.id))
            elif promo is not None:
                add(Item("benefit", "benefit_pref", copy_text(f"{josa(label, "과", "와")} 다른 혜택", f"offer differs from your preference for {label}"), NEUTRAL, w, c.id))
        elif c.key == "price_sensitivity" and str(c.value) == "high":
            add(Item("benefit", "price_sensitivity", copy_text("할인 있음", "discount offered") if offer.saving > 0 else copy_text("할인 없음", "no discount"),
                              MATCH if offer.saving > 0 else NEUTRAL, w, c.id))

    return Judgment(product=product, components=components, promotion=promo, offer=offer, avoided=avoided,
                    possibly_avoided=possible, unresolved_avoid=unknown,
                    required_hit=required_hit, items=items, combos=combos, overlap=overlap,
                    review_count=inputs.count, conditional=notes, context=context)


def _w(c: TwinCriterion | None) -> float:
    if c is None or c.weight is None:
        return 1.0
    return float(c.weight)
