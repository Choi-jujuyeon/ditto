"""Twin Test 문장 쓰기. 기준: docs/06 3절 `twin_test`, docs/04 8절.

단계(level), 금액, 중복, 제안(suggestion)은 코드가 정해 입력으로 넘긴다. 모델은 영역별 한 문장과
근거 인용, 후회 위험 문장만 쓴다. 금액이 들어가는 영역(BENEFIT)과 중복(OVERLAP)은 코드 문장을 그대로 쓴다.

출력: { dimensions: {key, summary, evidence: {reviewId, quote}[]}[], regretRisks[], suggestion? }
suggestion 은 받더라도 쓰지 않는다(코드가 정한다).
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import Field

from ai.guards import filter_sentences, keep_known_ids, quote_in_source, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "twin_test"

DimensionKey = Literal["PRODUCT_FIT", "COMBO_FIT", "LIFESTYLE_FIT", "OVERLAP", "BENEFIT", "REGRET_RISK"]
FitLevel = Literal["HIGH", "MEDIUM", "LOW", "CHECK"]
# 모델이 문장을 고치지 않는 영역(금액·중복은 코드 문장)
CODE_ONLY_KEYS = ("OVERLAP", "BENEFIT")


class CandidateReview(TaskModel):
    review_id: str
    text: str


class EvidenceQuote(TaskModel):
    review_id: str
    quote: str


class DimensionInput(TaskModel):
    key: DimensionKey
    level: FitLevel
    matched_labels: list[str] = Field(default_factory=list)
    conflict_labels: list[str] = Field(default_factory=list)
    no_direct_review: bool = False
    default_summary: str
    default_evidence: list[EvidenceQuote] = Field(default_factory=list)
    candidates: list[CandidateReview] = Field(default_factory=list)


class TwinTestInput(TaskModel):
    kind: str
    product_name: str
    with_names: list[str] = Field(default_factory=list)
    question: str | None = None
    lang: Literal["ko", "en"] = "ko"
    dimensions: list[DimensionInput]
    default_regret_risks: list[str] = Field(default_factory=list)


class DimensionOutput(TaskModel):
    key: DimensionKey
    summary: str
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class TwinTestOutput(TaskModel):
    dimensions: list[DimensionOutput]
    regret_risks: list[str] = Field(default_factory=list)
    suggestion: Literal["BUY", "BUY_SINGLE_INSTEAD", "LOOK_FOR_OTHERS", "HOLD"] | None = None


def build_messages(inp: TwinTestInput) -> list[dict[str, str]]:
    judgments = []
    reviews = []
    for d in inp.dimensions:
        judgments.append({
            "key": d.key, "level": d.level, "matched": d.matched_labels, "conflicts": d.conflict_labels,
            "noDirectReview": d.no_direct_review, "codeSummary": d.default_summary,
        })
        for c in d.candidates:
            reviews.append(f"[{d.key}] reviewId={c.review_id}\n{c.text}")
    header = (
        f"테스트 종류: {inp.kind}\n상품: {inp.product_name}\n같이 쓸 제품: {', '.join(inp.with_names) or '없음'}\n"
        f"답할 언어: {inp.lang}\n코드 판정(JSON): {json.dumps(judgments, ensure_ascii=False)}"
    )
    parts = [header]
    if inp.question:
        parts.append(wrap_data("사용자 질문", inp.question))
    if reviews:
        parts.append(wrap_data("후기 원문", "\n\n".join(reviews)))
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def check_output(inp: TwinTestInput, out: TwinTestOutput, trace=None) -> TwinTestOutput:
    """영역 키, 인용 원문 대조, 리뷰 ID, 숫자·금지 표현을 거른다. 빠진 영역은 코드 문장으로 채운다."""
    by_key = {d.key: d for d in out.dimensions}
    dims: list[DimensionOutput] = []
    dropped_quotes = total_quotes = dropped_sentences = 0
    for d in inp.dimensions:
        model_dim = by_key.get(d.key)
        if model_dim is None or d.key in CODE_ONLY_KEYS:
            dims.append(DimensionOutput(key=d.key, summary=d.default_summary, evidence=d.default_evidence))
            continue
        summary, n = filter_sentences(model_dim.summary)
        dropped_sentences += n
        texts = {c.review_id: c.text for c in d.candidates}
        known, _ = keep_known_ids(model_dim.evidence, lambda e: e.review_id, texts)
        evidence = [e for e in known if quote_in_source(e.quote, texts[e.review_id])]
        total_quotes += len(model_dim.evidence)
        dropped_quotes += len(model_dim.evidence) - len(evidence)
        if model_dim.evidence and not evidence:
            evidence = d.default_evidence  # 모델 인용이 모두 걸러지면 코드가 고른 근거로 돌아간다
        dims.append(DimensionOutput(key=d.key, summary=summary or d.default_summary, evidence=evidence))

    risks = []
    for risk in out.regret_risks:
        text, n = filter_sentences(risk)
        dropped_sentences += n
        if text:
            risks.append(text)
    if trace is not None:
        trace.guard("quote_check", dropped=dropped_quotes, total=total_quotes)
        trace.guard("sentence_filter", dropped=dropped_sentences, total=len(out.dimensions) + len(out.regret_risks))
    return TwinTestOutput(dimensions=dims, regret_risks=risks or inp.default_regret_risks, suggestion=None)
