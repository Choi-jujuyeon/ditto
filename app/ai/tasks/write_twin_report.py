"""Twin 리포트 문장 쓰기. 기준: docs/06 3절 `write_twin_report`, docs/04 4절 `POST /twin/bootstrap`.

짐작(무엇을, 어느 제품의 어떤 표기에서)은 코드가 찾는다. 모델은 요약 한두 문장과 짐작마다 한 문장만 쓴다.
출력: { summary, texts: {key, text}[] }. key 는 입력 짐작의 key(f1, f2, …)다.
숫자나 단정하는 말이 든 문장은 규칙 문장으로 바꾼다(ai/guards.py).
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import Field

from ai.guards import filter_sentences, keep_known_ids, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "write_twin_report"


class ReportBasis(TaskModel):
    product_name: str
    field: Literal["texture", "scent", "finish", "ingredient"]
    value: str


class ReportFindingInput(TaskModel):
    key: str
    criterion_key: str
    # 코드가 만든 값의 말. 제형·향·마무리는 "가벼운 제형", 기피·선호 성분은 성분 이름("향료", "Niacinamide")
    label: str
    basis: list[ReportBasis] = Field(default_factory=list)


class WriteTwinReportInput(TaskModel):
    lang: Literal["ko", "en"] = "ko"
    product_names: list[str] = Field(default_factory=list)
    findings: list[ReportFindingInput] = Field(default_factory=list)


class ReportText(TaskModel):
    key: str
    text: str


class WriteTwinReportOutput(TaskModel):
    summary: str
    texts: list[ReportText] = Field(default_factory=list)


def build_messages(inp: WriteTwinReportInput) -> list[dict[str, str]]:
    data = {"productNames": inp.product_names, "findings": [f.model_dump(by_alias=True) for f in inp.findings]}
    user = f"답할 언어: {inp.lang}\n\n" + wrap_data("코드가 찾은 짐작(JSON)", json.dumps(data, ensure_ascii=False))
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": user},
    ]


def _clean(text: str) -> str | None:
    """숫자나 금지 표현 문장이 하나라도 있으면 None(규칙 문장을 쓴다)."""
    kept, dropped = filter_sentences(text or "")
    if dropped or not kept.strip():
        return None
    return kept


def check_output(inp: WriteTwinReportInput, out: WriteTwinReportOutput, trace=None) -> WriteTwinReportOutput:
    """입력에 없는 key 는 버리고, 숫자·단정 표현이 든 글은 규칙 문장으로 바꾼다. 빠진 짐작도 규칙 문장."""
    from ai.fallback import get_rule  # 순환 import 를 피한다

    rule_out: WriteTwinReportOutput = get_rule(TASK)(inp)  # type: ignore[assignment]
    rule_by_key = {t.key: t.text for t in rule_out.texts}
    known, dropped_ids = keep_known_ids(out.texts, lambda t: t.key, [f.key for f in inp.findings])
    model_by_key = {t.key: t.text for t in known}
    replaced = 0
    texts: list[ReportText] = []
    for f in inp.findings:
        text = _clean(model_by_key.get(f.key, ""))
        if text is None:
            replaced += 1
            text = rule_by_key[f.key]
        texts.append(ReportText(key=f.key, text=text))
    summary = _clean(out.summary)
    if summary is None:
        replaced += 1
        summary = rule_out.summary
    if trace is not None:
        trace.guard("id_check", dropped=dropped_ids, total=len(out.texts))
        trace.guard("sentence_filter", dropped=replaced, total=len(inp.findings) + 1)
    return WriteTwinReportOutput(summary=summary, texts=texts)
