"""추천 이유 문장 쓰기. 기준: docs/06 3절 `write_pick_reasons`, docs/04 9절.

순위, 적합도, 건수는 코드가 정한다. 모델은 상품마다 이유와 걱정되는 점 문장만 쓴다.
출력: { items: {productId, reasons[], expectedDownsides[]}[] }
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import Field

from ai.guards import filter_sentences, keep_known_ids, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "write_pick_reasons"
MAX_SENTENCES = 3


class PickReasonItemInput(TaskModel):
    product_id: str
    product_name: str
    matched_labels: list[str] = Field(default_factory=list)
    conflict_labels: list[str] = Field(default_factory=list)
    evidence_level: str
    promotion_label: str | None = None


class WritePickReasonsInput(TaskModel):
    lang: Literal["ko", "en"] = "ko"
    question: str | None = None
    items: list[PickReasonItemInput]


class PickReasonItem(TaskModel):
    product_id: str
    reasons: list[str] = Field(default_factory=list)
    expected_downsides: list[str] = Field(default_factory=list)


class WritePickReasonsOutput(TaskModel):
    items: list[PickReasonItem]


def build_messages(inp: WritePickReasonsInput) -> list[dict[str, str]]:
    items = [i.model_dump(by_alias=True) for i in inp.items]
    user = f"답할 언어: {inp.lang}\n상품별 코드 판정(JSON): {json.dumps(items, ensure_ascii=False)}"
    if inp.question:
        user += "\n\n" + wrap_data("사용자 질문", inp.question)
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": user},
    ]


def _clean(sentences: list[str]) -> tuple[list[str], int]:
    kept: list[str] = []
    dropped = 0
    for s in sentences:
        text, n = filter_sentences(s)
        dropped += n
        if text:
            kept.append(text)
    return kept[:MAX_SENTENCES], dropped


def check_output(inp: WritePickReasonsInput, out: WritePickReasonsOutput, trace=None) -> WritePickReasonsOutput:
    """ID 확인, 숫자·금지 표현 문장 걸러 내기. 빠진 상품은 규칙 문장으로 채운다."""
    from ai.fallback import get_rule  # 순환 import 를 피한다

    known, dropped_ids = keep_known_ids(out.items, lambda i: i.product_id, [i.product_id for i in inp.items])
    by_id = {i.product_id: i for i in known}
    rule_out = get_rule(TASK)(inp)
    rule_by_id = {i.product_id: i for i in rule_out.items}  # type: ignore[attr-defined]
    items = []
    dropped_sentences = 0
    for item in inp.items:
        model_item = by_id.get(item.product_id)
        fallback_item = rule_by_id[item.product_id]
        if model_item is None:
            items.append(fallback_item)
            continue
        reasons, n1 = _clean(model_item.reasons)
        downsides, n2 = _clean(model_item.expected_downsides)
        dropped_sentences += n1 + n2
        items.append(PickReasonItem(
            product_id=item.product_id,
            reasons=reasons or fallback_item.reasons,
            expected_downsides=downsides if model_item.expected_downsides else fallback_item.expected_downsides,
        ))
    if trace is not None:
        trace.guard("id_check", dropped=dropped_ids, total=len(out.items))
        trace.guard("sentence_filter", dropped=dropped_sentences, total=sum(
            len(i.reasons) + len(i.expected_downsides) for i in known))
    return WritePickReasonsOutput(items=items)
