"""집계 결과에 인사이트 문장 붙이기. 기준: docs/06 3절 `write_insights`, docs/05 2절.

출력: { insights: {text, supportingLabels[]}[] }
수는 코드가 낸다. 모델은 문장만 쓰고 근거로 쓴 수치의 이름(supportingLabels, 입력 facts 의 key)을 고른다.
"""

from __future__ import annotations

import json

from ai.guards import filter_sentences, keep_known_ids, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "write_insights"


class InsightFact(TaskModel):
    key: str
    label: str
    value: int


class WriteInsightsInput(TaskModel):
    segment_text: str
    denominator: int
    facts: list[InsightFact]


class InsightDraft(TaskModel):
    text: str
    supporting_labels: list[str]


class WriteInsightsOutput(TaskModel):
    insights: list[InsightDraft]


def build_messages(inp: WriteInsightsInput) -> list[dict[str, str]]:
    facts = json.dumps([f.model_dump(by_alias=True) for f in inp.facts], ensure_ascii=False)
    body = f"대상: {inp.segment_text}\n분모(사람 수): {inp.denominator}\n집계: {facts}"
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": wrap_data("집계", body)}]


def check_output(inp: WriteInsightsInput, out: WriteInsightsOutput, trace=None) -> WriteInsightsOutput:
    keys = [f.key for f in inp.facts]
    kept, dropped_text, dropped_ids = [], 0, 0
    for item in out.insights:
        text, n = filter_sentences(item.text)
        dropped_text += n
        labels, d = keep_known_ids(item.supporting_labels, lambda x: x, keys)
        dropped_ids += d
        if text:
            kept.append(InsightDraft(text=text, supporting_labels=labels))
    if trace is not None:
        trace.guard("number_and_claim_filter", dropped=dropped_text, total=len(out.insights))
        trace.guard("id_check", dropped=dropped_ids, total=sum(len(i.supporting_labels) for i in out.insights))
    return WriteInsightsOutput(insights=kept)
