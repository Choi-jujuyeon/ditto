"""출시 시뮬레이션의 전후 비교 설명. 기준: docs/06 3절 `explain_launch_change`, 11절. docs/03 4-4절 `LaunchComparison`.

출력: { explanation }
나아진 사람, 풀린 이유, 남은 이유의 수는 코드가 센다. 모델은 두세 문장의 설명만 쓴다.
문장에 숫자나 금지 표현(효능, 피부 반응)이 있으면 규칙 문장으로 바꾼다. 세 문장을 넘으면 앞의 세 문장만 쓴다.
"""

from __future__ import annotations

import json

from ai.guards import has_forbidden_expression, has_money_or_number, split_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "explain_launch_change"
MAX_SENTENCES = 3


class ReasonCountFact(TaskModel):
    key: str
    value: str
    count: int


class ChangeFact(TaskModel):
    field: str
    op: str
    value: str


class ExplainLaunchChangeInput(TaskModel):
    concept_name: str
    compared: int
    improved: int
    unchanged: int
    worsened: int
    unknown: int
    low_before: int
    low_after: int
    resolved: list[ReasonCountFact]
    remaining: list[ReasonCountFact]
    introduced: list[ReasonCountFact]
    changes: list[ChangeFact]


class ExplainLaunchChangeOutput(TaskModel):
    explanation: str


def build_messages(inp: ExplainLaunchChangeInput) -> list[dict[str, str]]:
    facts = inp.model_dump(by_alias=True)
    # 콘셉트 이름과 성분 이름은 관리자가 적은 글이라 자료 구분 안에 넣는다
    content = wrap_data("코드가 센 전후 비교와 적용한 변경", json.dumps(facts, ensure_ascii=False))
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": content}]


def check_output(inp: ExplainLaunchChangeInput, out: ExplainLaunchChangeOutput, trace=None) -> ExplainLaunchChangeOutput:
    from ai.rules.launch import explain_launch_change as rule_fn  # 순환 import 를 피한다

    sentences = split_sentences(out.explanation or "")
    bad = [s for s in sentences if has_money_or_number(s) or has_forbidden_expression(s)]
    if trace is not None:
        trace.guard("number_and_claim_filter", dropped=len(bad), total=len(sentences))
    if bad or not sentences:
        return rule_fn(inp)
    return ExplainLaunchChangeOutput(explanation=" ".join(sentences[:MAX_SENTENCES]))
