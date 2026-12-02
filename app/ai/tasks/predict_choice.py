"""한 사람(Twin 또는 시연용 페르소나)이 선택지 중 무엇을 고를지 예측. 기준: docs/06 3절 `predict_choice`, 8절.

출력: { optionKey, reason }   optionKey 는 입력 선택지의 key 이거나 "NONE"(구매하지 않음)
구성원끼리 서로의 답을 보지 않는다. 호출 하나에 구성원 한 명.
기피 성분 대조 같은 판정은 코드가 미리 해서 입력(`blockedByRequired`, `samplesOk`)에 넣는다.
"""

from __future__ import annotations

import json
from typing import Any

from ai.guards import filter_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "predict_choice"
NONE_KEY = "NONE"


class MemberCriterion(TaskModel):
    key: str
    value: Any = None
    required: bool = False


class ChoiceMember(TaskModel):
    label: str
    type: str
    criteria: list[MemberCriterion]
    routine: list[str]


class ChoiceOption(TaskModel):
    key: str
    composition: str
    promotion_type: str
    benefit_text: str
    price_usd: float
    includes_categories: list[str]
    blocked_by_required: bool = False      # 본 상품에 기피 성분이 있다(코드 판정)
    samples_total: int = 0                 # 고를 수 있는 샘플 수
    samples_ok: int = 0                    # 그중 기피 성분이 없는 샘플 수(코드 판정)


class PredictChoiceInput(TaskModel):
    member: ChoiceMember
    options: list[ChoiceOption]


class PredictChoiceOutput(TaskModel):
    option_key: str
    reason: str


def build_messages(inp: PredictChoiceInput) -> list[dict[str, str]]:
    member = json.dumps(inp.member.model_dump(by_alias=True), ensure_ascii=False)
    options = json.dumps([o.model_dump(by_alias=True) for o in inp.options], ensure_ascii=False)
    body = f"구성원: {member}\n선택지: {options}"
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": wrap_data("구성원과 선택지", body)}]


def check_output(inp: PredictChoiceInput, out: PredictChoiceOutput, trace=None) -> PredictChoiceOutput:
    """선택지 key 확인. 기피 성분이 있는 선택지를 고르면 규칙 결과로 바꾼다. 숫자 문장은 버린다."""
    from ai.rules.mission import predict_choice as rule  # 순환 import 를 피한다

    allowed = {o.key: o for o in inp.options}
    key = out.option_key.strip().upper()
    bad = key != NONE_KEY and (key not in allowed or allowed[key].blocked_by_required)
    if trace is not None:
        trace.guard("id_check", dropped=1 if bad else 0, total=1)
    if bad:
        return rule(inp)
    reason, _ = filter_sentences(out.reason)
    return PredictChoiceOutput(option_key=key, reason=reason or rule(inp).reason)
