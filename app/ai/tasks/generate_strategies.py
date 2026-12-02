"""전략 후보 만들기. 기준: docs/06 3절 `generate_strategies`, 4-3절 4단계.

출력: { strategies: {label, composition, productIds, promotionType, benefitText, discountPct?, rationale, evidenceRefs[]}[] }
가격과 건당 부담은 코드(services/pricing.py)가 계산한다. 모델이 낸 상품 ID와 근거 참조는 입력에 있던 것만 남긴다.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import Field

from ai.guards import filter_sentences, has_money_or_number, keep_known_ids, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "generate_strategies"

PromotionTypeValue = Literal["DISCOUNT", "BUNDLE_DISCOUNT", "ONE_PLUS_ONE", "GIFT", "COLLAB_GIFT", "SAMPLE_CHOICE"]


class ProductFact(TaskModel):
    id: str
    name: str
    category: str
    price_usd: float
    sample_available: bool
    set_item_ids: list[str] = Field(default_factory=list)


class EvidenceRef(TaskModel):
    ref: str
    text: str


class GenerateStrategiesInput(TaskModel):
    objective: str
    strategy_types: list[PromotionTypeValue]
    focus_product_id: str
    products: list[ProductFact]
    evidence_refs: list[EvidenceRef]


class StrategyDraft(TaskModel):
    label: str
    composition: str
    product_ids: list[str]
    promotion_type: PromotionTypeValue
    benefit_text: str
    discount_pct: float | None = None
    rationale: str
    evidence_refs: list[str]


class GenerateStrategiesOutput(TaskModel):
    strategies: list[StrategyDraft]


def build_messages(inp: GenerateStrategiesInput) -> list[dict[str, str]]:
    products = json.dumps([p.model_dump(by_alias=True) for p in inp.products], ensure_ascii=False)
    refs = json.dumps([r.model_dump(by_alias=True) for r in inp.evidence_refs], ensure_ascii=False)
    body = (
        f"목표: {inp.objective}\n전략 유형(이 순서로 하나씩): {', '.join(inp.strategy_types)}\n"
        f"중심 상품: {inp.focus_product_id}\n상품: {products}\n근거로 쓸 수 있는 것: {refs}"
    )
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": wrap_data("후보 자료", body)}]


def check_output(inp: GenerateStrategiesInput, out: GenerateStrategiesOutput, trace=None) -> GenerateStrategiesOutput:
    """유형마다 하나, 입력에 있던 상품·근거만, 숫자가 든 문장은 버린다. 비면 규칙 결과로 채운다."""
    from ai.rules.mission import generate_strategies as rule  # 순환 import 를 피한다

    product_ids = [p.id for p in inp.products]
    ref_ids = [r.ref for r in inp.evidence_refs]
    fallback = {s.promotion_type: s for s in rule(inp).strategies}
    by_type: dict[str, StrategyDraft] = {}
    dropped_ids = dropped_text = 0
    for s in out.strategies:
        if s.promotion_type not in inp.strategy_types or s.promotion_type in by_type:
            dropped_ids += 1
            continue
        ids, d1 = keep_known_ids(s.product_ids, lambda x: x, product_ids)
        refs, d2 = keep_known_ids(s.evidence_refs, lambda x: x, ref_ids)
        dropped_ids += d1 + d2
        base = fallback.get(s.promotion_type)
        rationale, n = filter_sentences(s.rationale)
        dropped_text += n
        benefit = s.benefit_text if s.benefit_text and not has_money_or_number(s.benefit_text) else None
        pct = s.discount_pct if s.discount_pct is not None and 0 < s.discount_pct < 90 else None
        by_type[s.promotion_type] = StrategyDraft(
            label=s.label,
            composition=s.composition if s.composition and not has_money_or_number(s.composition)
            else (base.composition if base else s.composition),
            product_ids=ids or (base.product_ids if base else []),
            promotion_type=s.promotion_type,
            benefit_text=benefit or (base.benefit_text if base else ""),
            discount_pct=pct if pct is not None else (base.discount_pct if base else None),
            rationale=rationale or (base.rationale if base else ""),
            evidence_refs=refs,
        )
    if trace is not None:
        trace.guard("id_check", dropped=dropped_ids, total=len(out.strategies))
        trace.guard("number_and_claim_filter", dropped=dropped_text, total=len(out.strategies))
    kept = []
    for i, t in enumerate(inp.strategy_types):
        s = by_type.get(t) or fallback.get(t)
        if s is not None and s.product_ids:
            kept.append(s.model_copy(update={"label": "ABCDEF"[i]}))
    return GenerateStrategiesOutput(strategies=kept)
