"""맞춤 후기 고르기. 기준: docs/06 3절 `match_reviews`, 7절 4~5번, docs/04 7절.

출력: { matches: {reviewId, matchedKeys[], unmatchedKeys[], keyQuote}[] }

- 검색(services/reviews.search_reviews)이 낸 20~25건을 읽고, 후보마다 일치·불일치 조건과 핵심 문장을 고른다.
- 일치·불일치 조건은 후기에 적힌 것(reviewer_attrs, used_with)으로 코드가 미리 정해 입력에 넣는다
  (`codeMatchedKeys`, `codeUnmatchedKeys`). 모델이 그 밖의 키를 내면 버린다. 작성자 특성을 추측하지 않는다.
- keyQuote 는 후기 원문에 그대로 있어야 한다(원문 대조). 없으면 비운다. reviewId 는 입력에 있던 것이어야 한다.
- matches 의 순서가 Twin과 가까운 순서다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ai.guards import keep_known_ids, quote_in_source, split_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "match_reviews"

# reviewer_attrs 의 키 → Twin 기준 키(docs/04 7절 matched.key)
ATTR_KEYS = {"skinType": "skin_type", "texturePref": "texture", "layersDaily": "layering_frequency",
             "scentPref": "avoid_ingredient"}
ROUTINE_KEY = "routine"

# 핵심 문장을 고를 때 찾는 낱말. 규칙 대체와 Twin Test 근거 고르기가 같이 쓴다
HINTS: dict[str, tuple[str, ...]] = {
    "skinType": ("건성", "지성", "복합성", "dry", "oily", "combination", "당기", "버석"),
    "texturePref": ("가벼", "촉촉", "무겁", "light", "moist", "heavy", "제형"),
    "layersDaily": ("겹쳐", "겹치", "여러 단계", "하나만", "레이어", "layer", "only one"),
    "scentPref": ("향", "scent", "fragrance"),
}
_HINTS_BY_KEY = {ATTR_KEYS[k]: v for k, v in HINTS.items()}


def pick_key_sentence(text: str, used_texts: list[str], keys: list[str]) -> str:
    """원문의 한 문장. 같이 쓴 제품을 적은 문장 → 일치한 조건의 낱말이 든 첫 문장 → 첫 문장."""
    sentences = split_sentences(text)
    if not sentences:
        return ""
    for used in used_texts:
        for s in sentences:
            if used and quote_in_source(used, s):
                return s
    for key in keys:
        hints = _HINTS_BY_KEY.get(key) or HINTS.get(key, ())
        for s in sentences:
            if any(h in s.casefold() for h in hints):
                return s
    return sentences[0]


class ReviewCandidate(TaskModel):
    review_id: str
    text: str
    code_matched_keys: list[str] = Field(default_factory=list)    # 후기에 적힌 것과 Twin 기준이 같은 키
    code_unmatched_keys: list[str] = Field(default_factory=list)  # 후기에 적혔지만 Twin 기준과 다른 키
    routine_texts: list[str] = Field(default_factory=list)        # used_with 중 내 루틴의 카테고리를 적은 글


class MatchReviewsInput(TaskModel):
    twin_labels: list[str] = Field(default_factory=list)   # 확인된 기준을 사람이 읽는 말로
    routine_categories: list[str] = Field(default_factory=list)
    question: str | None = None
    lang: Literal["ko", "en"] = "ko"
    candidates: list[ReviewCandidate]


class ReviewMatch(TaskModel):
    review_id: str
    matched_keys: list[str] = Field(default_factory=list)
    unmatched_keys: list[str] = Field(default_factory=list)
    key_quote: str = ""


class MatchReviewsOutput(TaskModel):
    matches: list[ReviewMatch] = Field(default_factory=list)


def build_messages(inp: MatchReviewsInput) -> list[dict[str, str]]:
    header = (
        f"Twin 기준: {', '.join(inp.twin_labels) or '없음'}\n"
        f"지금 쓰는 제품의 카테고리: {', '.join(inp.routine_categories) or '없음'}\n"
        f"답할 언어: {inp.lang}"
    )
    blocks = []
    for c in inp.candidates:
        blocks.append(
            f"reviewId={c.review_id}\n"
            f"codeMatchedKeys={c.code_matched_keys}\ncodeUnmatchedKeys={c.code_unmatched_keys}\n{c.text}"
        )
    parts = [header]
    if inp.question:
        parts.append(wrap_data("사용자 질문", inp.question))
    parts.append(wrap_data("후기 원문", "\n\n".join(blocks)))
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def allowed_keys(c: ReviewCandidate) -> tuple[set[str], set[str]]:
    matched = set(c.code_matched_keys)
    if c.routine_texts:
        matched.add(ROUTINE_KEY)
    return matched, set(c.code_unmatched_keys)


def check_output(inp: MatchReviewsInput, out: MatchReviewsOutput, trace=None) -> MatchReviewsOutput:
    """reviewId 확인, 조건 키는 코드가 허락한 것만, keyQuote 원문 대조. 걸러 낸 건수를 trace 에 남긴다."""
    by_id = {c.review_id: c for c in inp.candidates}
    known, dropped_ids = keep_known_ids(out.matches, lambda m: m.review_id, by_id)
    matches: list[ReviewMatch] = []
    seen: set[str] = set()
    dropped_keys = dropped_quotes = total_quotes = 0
    for m in known:
        if m.review_id in seen:
            dropped_ids += 1
            continue
        seen.add(m.review_id)
        c = by_id[m.review_id]
        ok_matched, ok_unmatched = allowed_keys(c)
        matched = [k for k in dict.fromkeys(m.matched_keys) if k in ok_matched]
        unmatched = [k for k in dict.fromkeys(m.unmatched_keys) if k in ok_unmatched]
        dropped_keys += len(set(m.matched_keys)) - len(matched) + len(set(m.unmatched_keys)) - len(unmatched)
        quote = m.key_quote.strip()
        if quote:
            total_quotes += 1
            if not quote_in_source(quote, c.text):
                dropped_quotes += 1
                quote = ""
        matches.append(ReviewMatch(review_id=m.review_id, matched_keys=matched, unmatched_keys=unmatched,
                                   key_quote=quote))
    if trace is not None:
        trace.guard("id_check", dropped=dropped_ids, total=len(out.matches))
        trace.guard("quote_check", dropped=dropped_quotes, total=total_quotes)
        trace.guard("attr_check", dropped=dropped_keys, total=sum(len(m.matched_keys) + len(m.unmatched_keys)
                                                                  for m in out.matches))
    return MatchReviewsOutput(matches=matches)
