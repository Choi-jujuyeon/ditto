"""반려 사유를 읽고 전략 다시 짜기. 기준: docs/06 3절 `revise_strategy`, 4-5절.

출력: { constraints: {type, value?, text}[], revised: {targetRule?, quantityCap?, benefitText?, composition?}, changes[] }
요청에 constraints 가 있으면 코드가 그 값을 우선한다. 모델이 사유에서 뽑은 수는 사유 글에 그 수가 있을 때만 쓴다.
예상 수량과 상한 판정은 코드가 한다.
"""

from __future__ import annotations

import json
import re
from typing import Literal

from ai.guards import has_money_or_number, wrap_data
from ai.tasks import TaskModel, load_prompt
from schemas.admin import SegmentFilter

TASK = "revise_strategy"

ConstraintType = Literal["STOCK_LIMIT", "BUDGET_LIMIT", "POLICY", "OTHER"]


class RejectedStrategy(TaskModel):
    label: str
    composition: str
    promotion_type: str
    benefit_text: str
    target_rule: SegmentFilter | None = None


class CategoryFact(TaskModel):
    category: str
    count: int


class ReviseStrategyInput(TaskModel):
    rejected: RejectedStrategy
    reason: str
    stock_limit: int | None = None
    budget_usd: float | None = None
    by_category: list[CategoryFact]
    market_notes: list[str]


class Constraint(TaskModel):
    type: ConstraintType
    value: float | None = None
    text: str


class RevisedFields(TaskModel):
    target_rule: SegmentFilter | None = None
    quantity_cap: int | None = None
    benefit_text: str | None = None
    composition: str | None = None


class ReviseStrategyOutput(TaskModel):
    constraints: list[Constraint]
    revised: RevisedFields
    changes: list[str]


def build_messages(inp: ReviseStrategyInput) -> list[dict[str, str]]:
    data = inp.model_dump(by_alias=True, exclude={"reason"})
    body = wrap_data("반려 사유", inp.reason) + "\n\n자료: " + json.dumps(data, ensure_ascii=False)
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": body}]


def numbers_in(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text or "")}


def check_output(inp: ReviseStrategyInput, out: ReviseStrategyOutput, trace=None) -> ReviseStrategyOutput:
    """사유 글에 없는 수는 버린다. 숫자가 든 혜택·구성 문장은 버린다."""
    seen = numbers_in(inp.reason)
    dropped = 0
    constraints = []
    for c in out.constraints:
        if c.value is not None and c.value not in seen:
            dropped += 1
            c = c.model_copy(update={"value": None})
        constraints.append(c)
    revised = out.revised
    cap = revised.quantity_cap if revised.quantity_cap is not None and float(revised.quantity_cap) in seen else None
    if revised.quantity_cap is not None and cap is None:
        dropped += 1
    revised = revised.model_copy(update={
        "quantity_cap": cap,
        "benefit_text": None if revised.benefit_text and has_money_or_number(revised.benefit_text) else revised.benefit_text,
        "composition": None if revised.composition and has_money_or_number(revised.composition) else revised.composition,
    })
    if trace is not None:
        trace.guard("number_check", dropped=dropped, total=len(out.constraints) + 1)
    return ReviseStrategyOutput(constraints=constraints, revised=revised, changes=[])
