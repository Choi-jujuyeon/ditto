"""출시 시뮬레이션의 근거와 대안: 후보 가운데서 고르고 설명 쓰기. 기준: docs/06 3절 `explain_launch_result`, 11절.

출력: { explanation, changeIds: string[] }
평가, 이유별 사람 수, 변경 후보는 코드가 만든다. 모델은 후보의 id 가운데서 고르고 숫자 없는 설명만 쓴다.
후보에 없는 id 는 버린다. 하나도 남지 않으면 규칙 결과를 쓴다. 설명에 숫자나 금지 표현이 있으면 규칙 문장으로 바꾼다.
"""

from __future__ import annotations

import json

from pydantic import Field

from ai.guards import has_forbidden_expression, has_money_or_number, split_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "explain_launch_result"
MAX_CHANGES = 3


class ReasonFact(TaskModel):
    key: str
    value: str
    count: int
    ingredient: bool


class CandidateFact(TaskModel):
    id: str
    field: str
    op: str
    value: str
    because_key: str
    because_value: str
    because_count: int


class ExplainLaunchResultInput(TaskModel):
    concept_name: str
    evaluated: int
    low: int
    reasons: list[ReasonFact]
    candidates: list[CandidateFact]
    round: int = 1
    reject_note: str | None = Field(default=None, max_length=2000)   # 자료로만 넘긴다
    label_status: str = "FULL"      # KEY_ONLY: 전성분 표기가 없어 주요 성분만으로 대조했다
    ingredient_unknown: int = 0     # 전성분 표기가 없어 기피 성분을 확인하지 못한 사람 수


class ExplainLaunchResultOutput(TaskModel):
    explanation: str
    change_ids: list[str]


def build_messages(inp: ExplainLaunchResultInput) -> list[dict[str, str]]:
    facts = {
        "conceptName": inp.concept_name, "evaluated": inp.evaluated, "low": inp.low, "round": inp.round,
        "labelStatus": inp.label_status, "ingredientUnknown": inp.ingredient_unknown,
        "reasons": [r.model_dump(by_alias=True) for r in inp.reasons],
        "candidates": [c.model_dump(by_alias=True) for c in inp.candidates],
    }
    content = "코드가 센 결과와 변경 후보: " + json.dumps(facts, ensure_ascii=False)
    if inp.reject_note:
        content += "\n\n" + wrap_data("관리자의 반려 사유", inp.reject_note)
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": content}]


def check_output(inp: ExplainLaunchResultInput, out: ExplainLaunchResultOutput, trace=None) -> ExplainLaunchResultOutput:
    from ai.rules.launch import explain_launch_result as rule_fn, explanation_for  # 순환 import 를 피한다

    known = {c.id for c in inp.candidates}
    ids = [i for i in dict.fromkeys(out.change_ids) if i in known][:MAX_CHANGES]
    sentences = split_sentences(out.explanation or "")
    bad = [s for s in sentences if has_money_or_number(s) or has_forbidden_expression(s)]
    if trace is not None:
        trace.guard("id_check", dropped=len(out.change_ids) - len(ids), total=len(out.change_ids))
        trace.guard("number_and_claim_filter", dropped=len(bad), total=len(sentences))
    if not ids and inp.candidates:
        return rule_fn(inp)
    if bad or not sentences:
        # 설명에 숫자나 금지 표현이 있으면 규칙 문장으로 바꾼다. 고른 변경은 그대로 둔다
        return ExplainLaunchResultOutput(explanation=explanation_for(inp, ids), change_ids=ids)
    return ExplainLaunchResultOutput(explanation=" ".join(sentences), change_ids=ids)
