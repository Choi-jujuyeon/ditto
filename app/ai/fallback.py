"""규칙 대체. 기준: docs/06-AI-에이전트-명세서.md 2절, 3절.

작업마다 같은 이름의 규칙 함수를 둔다. `@rule`을 붙이면 함수 이름으로 등록된다.
`run_task`는 `LLM_MODE=mock`이거나 모델이 실패하면 `get_rule(task)(input)`을 부른다.
규칙 함수는 예외를 던지지 않고 그 작업의 출력 모델을 돌려준다.
"""

from __future__ import annotations

import re
from typing import Callable, TypeVar

from pydantic import BaseModel

from ai.guards import normalize_text
from ai.tasks.classify_signal import ClassifySignalInput, ClassifySignalOutput
from ai.tasks.translate import TranslateInput, TranslateOutput

RuleFn = Callable[[BaseModel], BaseModel]
F = TypeVar("F", bound=Callable[..., BaseModel])

_RULES: dict[str, RuleFn] = {}


def rule(fn: F) -> F:
    """함수 이름을 작업 이름으로 등록한다."""
    if fn.__name__ in _RULES:
        raise ValueError(f"규칙 함수가 이미 있습니다: {fn.__name__}")
    _RULES[fn.__name__] = fn
    return fn


def get_rule(task: str) -> RuleFn:
    try:
        return _RULES[task]
    except KeyError:
        raise KeyError(f"규칙 함수가 없습니다: {task}") from None


def registered_tasks() -> list[str]:
    return sorted(_RULES)


# ---------------------------------------------------------------- classify_signal

# 일부러 단순하게 둔다. 평가의 기준선이다(docs/06 3절). 위에서부터 처음 맞는 것을 고른다.
# "가격"이 들어 있으면 가격이 괜찮다는 문장도 PRICE가 된다.
_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("PRICE", ("가격", "비싸", "예산", "할인", "세일", "price", "expensive", "budget", "cost", "sale", "cheaper", "pricey")),
    ("MIN_ORDER_SHIPPING", ("배송", "최소 구매", "최소 주문", "shipping", "minimum", "order min")),
    ("ALREADY_OWNED", ("남았", "남아", "이미 있", "집에", "already", "still have", "left over", "leftover")),
    ("COMBO_CONCERN", ("밀릴", "밀려", "같이 쓰", "함께 쓰", "위에 바르", "트리트먼트", "아이크림", "pill", "when layered", "under my", "layer")),
    ("SIZE", ("용량", "크기", "양이 많", "미니", "size", "a lot of product", "too big", "mini", "travel")),
    ("FIT_ANXIETY", ("안 맞", "맞을까", "맞을지", "트러블", "자극", "피부", "걱정", "work for my skin", "break out", "breakout", "irritat", "sensitive", "not sure")),
)

# 경쟁사 별칭 → 시드(competitors.json)의 이름
_COMPETITOR_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Soko Glam", ("soko glam", "sokoglam", "소코글램", "소코 글램")),
    ("Ulta Beauty", ("ulta", "울타")),
    ("Amazon", ("amazon", "아마존")),
    ("Target", ("target", "타겟")),
)

_COMPARE_BASIS_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("free_shipping", ("free shipping", "무료 배송", "무료배송", "shipping", "배송")),
    ("min_order", ("minimum", "최소")),
    ("mini_size", ("mini", "travel size", "미니", "소용량")),
    ("coupon", ("coupon", "code", "쿠폰")),
    ("points", ("point", "reward", "포인트", "적립")),
    ("price", ("price", "cheaper", "가격", "싸")),
)


def _first_match(text: str, table: tuple[tuple[str, tuple[str, ...]], ...]) -> str | None:
    for value, words in table:
        if any(word in text for word in words):
            return value
    return None


def _contains_word(text: str, word: str) -> bool:
    if re.fullmatch(r"[a-z ]+", word):
        return re.search(rf"\b{re.escape(word)}\b", text) is not None
    return word in text


@rule
def classify_signal(inp: ClassifySignalInput) -> ClassifySignalOutput:
    text = inp.text.casefold()
    category = _first_match(text, _CATEGORY_KEYWORDS)

    competitor = None
    for name, aliases in _COMPETITOR_ALIASES:
        if any(_contains_word(text, alias) for alias in aliases):
            competitor = name
            break
    if competitor and inp.competitor_names:
        by_key = {normalize_text(n): n for n in inp.competitor_names}
        competitor = by_key.get(normalize_text(competitor))
    compare_basis = _first_match(text, _COMPARE_BASIS_KEYWORDS) if competitor else None

    return ClassifySignalOutput(
        category=category or "OTHER",
        confidence=0.5 if category else 0.2,
        competitor_name=competitor,
        compare_basis=compare_basis,
    )


# ---------------------------------------------------------------- translate


@rule
def translate(inp: TranslateInput) -> TranslateOutput:
    """번역하지 않고 원문을 그대로 돌려준다. 번역 안 됨 표시는 ai.mode=FALLBACK_RULE."""
    return TranslateOutput(translated=inp.text)


from ai.rules import consumer  # noqa: E402,F401  소비자 작업 규칙 (M2)
from ai.rules import mission as _mission_rules  # noqa: E402,F401  미션 작업의 규칙(M3)
from ai.rules import market as _market_rules  # noqa: E402,F401  경쟁사 조건 뽑기의 규칙(M5)
from ai.rules import launch as _launch_rules  # noqa: E402,F401  출시 시뮬레이션의 규칙(M8)
from ai.rules import photo as _photo_rules  # noqa: E402,F401  사진 읽기의 규칙(사진으로 찾기)
