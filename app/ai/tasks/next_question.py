"""부족한 기준 하나를 되묻기. 기준: docs/06 3절 `next_question`, docs/01 FR-U-02.

출력: { question, targetKey }. 이미 아는 기준은 다시 묻지 않는다. 한 번에 질문 하나.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ai.guards import has_forbidden_expression, split_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt
from ai.tasks.extract_criteria import CriterionKey

TASK = "next_question"


class NextQuestionInput(TaskModel):
    known_keys: list[CriterionKey] = Field(default_factory=list)
    lang: Literal["ko", "en"] = "ko"
    # 사용자가 방금 쓴 글(있으면). 자료로만 넘긴다
    last_text: str | None = Field(default=None, max_length=2000)


class NextQuestionOutput(TaskModel):
    question: str | None = None
    target_key: CriterionKey | None = None


def build_messages(inp: NextQuestionInput) -> list[dict[str, str]]:
    header = f"이미 아는 기준: {', '.join(inp.known_keys) or '없음'}\n답할 언어: {inp.lang}"
    user = header
    if inp.last_text:
        user += "\n\n" + wrap_data("사용자가 방금 쓴 글", inp.last_text)
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": user},
    ]


def check_output(inp: NextQuestionInput, out: NextQuestionOutput, trace=None) -> NextQuestionOutput:
    """이미 아는 기준을 다시 묻거나 질문이 여럿이면 규칙 질문으로 바꾼다."""
    from ai.fallback import get_rule  # 순환 import 를 피한다

    question = (out.question or "").strip()
    bad = (
        out.target_key is None
        or out.target_key in inp.known_keys
        or not question
        or has_forbidden_expression(question)
    )
    if not bad and len(split_sentences(question)) > 1:
        question = split_sentences(question)[0]
    if trace is not None:
        trace.guard("question_check", dropped=1 if bad else 0, total=1)
    if bad:
        return get_rule(TASK)(inp)  # type: ignore[return-value]
    return NextQuestionOutput(question=question, target_key=out.target_key)
