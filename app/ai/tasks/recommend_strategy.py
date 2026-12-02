"""비용과 차별화 비교에서 전략 하나 추천. 기준: docs/06 3절 `recommend_strategy`, 4-3절 6단계.

출력: { recommendedLabel, reason, differentiation: {label, text}[] }
비용, 예상 수량, 가상 선택 수는 코드가 계산해 입력에 넣는다. 모델은 고르고 이유를 쓴다.
"""

from __future__ import annotations

import json

from ai.guards import filter_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "recommend_strategy"


class StrategyFact(TaskModel):
    label: str
    promotion_type: str
    composition: str
    promo_cost_usd: float
    estimated_monthly_units: int
    panel_choice_count: int


class SignalShare(TaskModel):
    category: str
    count: int
    share: float


class RecommendStrategyInput(TaskModel):
    strategies: list[StrategyFact]
    signals: list[SignalShare]
    denominator: int
    non_price_share: float
    market_notes: list[str]


class Differentiation(TaskModel):
    label: str
    text: str


class RecommendStrategyOutput(TaskModel):
    recommended_label: str
    reason: str
    differentiation: list[Differentiation]


def build_messages(inp: RecommendStrategyInput) -> list[dict[str, str]]:
    data = json.dumps(inp.model_dump(by_alias=True), ensure_ascii=False)
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": wrap_data("비교 자료", data)}]


def check_output(inp: RecommendStrategyInput, out: RecommendStrategyOutput, trace=None) -> RecommendStrategyOutput:
    from ai.rules.mission import recommend_strategy as rule  # 순환 import 를 피한다

    base = rule(inp)
    labels = {s.label for s in inp.strategies}
    bad = out.recommended_label not in labels
    reason, n = filter_sentences(out.reason)
    diffs, dropped = [], 0
    for d in out.differentiation:
        text, k = filter_sentences(d.text)
        if d.label in labels and text:
            diffs.append(Differentiation(label=d.label, text=text))
        else:
            dropped += 1
    if trace is not None:
        trace.guard("id_check", dropped=(1 if bad else 0) + dropped, total=1 + len(out.differentiation))
        trace.guard("number_and_claim_filter", dropped=n, total=1)
    have = {d.label for d in diffs}
    diffs += [d for d in base.differentiation if d.label not in have]
    return RecommendStrategyOutput(
        recommended_label=base.recommended_label if bad else out.recommended_label,
        reason=reason or base.reason,
        differentiation=diffs,
    )
