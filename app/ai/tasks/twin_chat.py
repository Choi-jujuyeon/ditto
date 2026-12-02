"""Twin 에이전트의 마지막 답. 기준: docs/06 5절, docs/04 4절 `POST /twin/chat`.

출력: { reply, followUpQuestion?, evidenceReviewIds[] }

모델 경로는 ai/twin_agent.py 가 도구 요청에 이 출력 모델의 스키마를 함께 넘기고, 도구 없이 낸 글을 이 모델로 읽는다.
맞지 않을 때만 `call_structured`로 한 번 더 받는다.
규칙 대체(`twin_chat`, ai/rules/consumer.py)는 도구가 돌려준 값(TwinChatInput)으로 고정 문장 틀을 채운다.
`guard_output`이 모델의 답에 검증 장치를 건다: 숫자·통화 문장과 금지 표현 문장을 버리고, 따옴표 안 인용이
find_reviews 가 돌려준 후기 원문에 없으면 그 문장을 버린다. evidenceReviewIds 는 find_reviews 결과에 있던 것만 남긴다.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from ai.guards import filter_sentences, keep_known_ids, quote_in_source, split_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "twin_chat"
_QUOTED_RE = re.compile(r"[\"“”'‘’「」『』]([^\"“”'‘’「」『』]{4,})[\"“”'‘’「」『』]")


class TwinChatInput(TaskModel):
    """도구가 돌려준 값의 요약(코드 값). 규칙 대체가 문장 틀을 채운다."""

    message: str = Field(min_length=1, max_length=2000)
    lang: Literal["ko", "en"] = "ko"
    product_name: str | None = None
    label_checked: bool = False
    avoided: list[str] = Field(default_factory=list)          # 라벨에서 찾은 기피 성분(사람이 읽는 말)
    partner_names: list[str] = Field(default_factory=list)    # 같이 쓰는 제품
    direct_partner_names: list[str] = Field(default_factory=list)  # 그중 같이 쓴 후기가 있는 제품
    review_ids: list[str] = Field(default_factory=list)       # find_reviews 가 돌려준 후기(가까운 순)
    offer_text: str | None = None                             # calc_offer 의 코드 문장
    change_labels: list[str] = Field(default_factory=list)    # "세트 선호 → 특정 굿즈 선호"
    proposal_labels: list[str] = Field(default_factory=list)
    recommended: bool = False                                 # recommend 도구가 돌았으면(결과는 응답의 recommendation)


class TwinChatOutput(TaskModel):
    reply: str
    follow_up_question: str | None = None
    evidence_review_ids: list[str] = Field(default_factory=list)


def build_messages(inp: TwinChatInput) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": wrap_data("사용자 문장", inp.message)},
    ]


def guard_output(out: TwinChatOutput, *, review_texts: dict[str, str], trace=None) -> tuple[TwinChatOutput, int]:
    """모델의 답을 거른다. (거른 답, 버린 문장 수)."""
    reply, dropped = filter_sentences(out.reply)
    kept = []
    for sentence in split_sentences(reply):
        quotes = _QUOTED_RE.findall(sentence)
        if quotes and not all(any(quote_in_source(q, t) for t in review_texts.values()) for q in quotes):
            dropped += 1
            continue
        kept.append(sentence)
    follow = None
    if out.follow_up_question:
        text, n = filter_sentences(out.follow_up_question)
        dropped += n
        questions = split_sentences(text)
        follow = questions[0] if questions else None  # 한 번에 질문은 하나만
    ids, dropped_ids = keep_known_ids(list(dict.fromkeys(out.evidence_review_ids)), lambda i: i, review_texts)
    if trace is not None:
        trace.guard("sentence_filter", dropped=dropped, total=len(split_sentences(out.reply)))
        trace.guard("id_check", dropped=dropped_ids, total=len(out.evidence_review_ids))
    return TwinChatOutput(reply=" ".join(kept), follow_up_question=follow, evidence_review_ids=ids), dropped
