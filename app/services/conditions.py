"""조건이 붙은 기준의 적용. 기준: docs/06 12절, docs/04 9절.

조건 글(`twin_criteria.condition`)은 글 그대로 저장한다. 쓸 때 이 파일이 낱말로 틀을 읽는다. 모델을 부르지 않는다.

- 틀은 넷: time_of_day(AM, PM), first_time(true), season(summer, winter). 읽지 못한 조건은 틀이 없는 조건이다.
- 쓰는 상황(UseContext): time_of_day 는 요청 → 질문 글 → 상품 종류의 기본값(선크림은 AM) 순서. season 은 요청 →
  질문 글. 오늘 날짜로 짐작하지 않는다. first_time 은 상품마다 정한다(처음 사 보는 종류면 참, 루틴에 같은 종류가
  있으면 거짓, 둘 다 아니면 모름).
- 판정: 틀과 상황이 같으면 APPLIED, 다르면 SKIPPED, 상황을 모르거나 틀이 없으면 UNKNOWN.
"""

from __future__ import annotations

from core.language import copy_text, request_language

import re
from dataclasses import dataclass, field

APPLIED, SKIPPED, UNKNOWN = "APPLIED", "SKIPPED", "UNKNOWN"
SLOTS = ("time_of_day", "first_time", "season")

# 위에서부터 본다. 한 틀 안에서 서로 다른 값의 낱말이 함께 나오면 그 틀은 읽지 않는다("아침저녁").
_WORDS: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "time_of_day": (
        ("AM", ("아침", "오전", "낮에", "낮 동안", "낮엔", "한낮", "외출 전", "출근 전", "화장 전", "메이크업 전",
                "morning", "daytime", "day time", "during the day", "before going out")),
        ("PM", ("밤", "저녁", "자기 전", "잠들기 전", "자기전", "취침", "잘 때", "night", "evening", "bedtime",
                "before bed")),
    ),
    "first_time": (
        ("true", ("처음", "첫 구매", "첫구매", "첫 제품", "new brand", "first time", "first-time", "trying a new",
                  "never tried", "never used")),
    ),
    "season": (
        ("summer", ("여름", "더울 때", "더운 날", "더운 계절", "summer", "hot weather")),
        ("winter", ("겨울", "추울 때", "추운 날", "추운 계절", "winter", "cold weather")),
    ),
}

# 화면과 이유 문장에 붙이는 말
FRAME_LABELS = {
    ("time_of_day", "AM"): "아침에", ("time_of_day", "PM"): "밤에",
    ("season", "summer"): "여름에", ("season", "winter"): "겨울에",
    ("first_time", "true"): "처음 쓰는 제품이면",
}
VALUE_WORDS = {"AM": "아침", "PM": "밤", "summer": "여름", "winter": "겨울"}
CATEGORY_DEFAULT_TIME = {"SUNSCREEN": "AM"}

QUESTIONS = {
    "time_of_day": ("아침에 쓸 건가요, 밤에 쓸 건가요?", (("AM", "아침"), ("PM", "밤"))),
    "season": ("여름에 쓸 건가요, 겨울에 쓸 건가요?", (("summer", "여름"), ("winter", "겨울"))),
}


_NUM = r"(\d[\d,]*(?:\.\d+)?)"
# 통화 표시가 붙은 수만 예산으로 본다. 표시가 없는 수("2개", "50mL")는 예산이 아니다
_MONEY = (
    re.compile(r"\$\s?" + _NUM),
    re.compile(r"\busd\s?" + _NUM, re.IGNORECASE),
    re.compile(_NUM + r"\s?(?:달러|dollars?\b|usd\b|bucks\b)", re.IGNORECASE),
    re.compile(_NUM + r"불"),
)


def read_budget(text: str | None) -> float | None:
    """질문 글에서 이번 한 번의 예산(달러)을 읽는다. 통화 표시가 붙은 수가 하나일 때만. 둘 이상이면 모호해 읽지 않는다."""
    if not text:
        return None
    found: dict[tuple[int, int], float] = {}
    for pattern in _MONEY:
        for m in pattern.finditer(text):
            try:
                value = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            found[m.span(1)] = value
    if len(found) != 1:
        return None
    value = next(iter(found.values()))
    return value if value > 0 else None


def read_slot(text: str | None, slot: str) -> str | None:
    """글에서 한 틀의 값을 읽는다. 없거나 서로 다른 값이 함께 있으면 None."""
    if not text:
        return None
    low = text.casefold()
    found = [value for value, words in _WORDS[slot] if any(w in low for w in words)]
    return found[0] if len(found) == 1 else None


def parse_condition(text: str | None) -> tuple[str, str] | None:
    """조건 글을 (slot, value) 틀로 읽는다. 읽지 못하면 None."""
    for slot in SLOTS:
        value = read_slot(text, slot)
        if value is not None:
            return slot, value
    return None


@dataclass(frozen=True)
class UseContext:
    """지금 고르는 제품을 쓸 상황. source 는 REQUEST, QUESTION, CATEGORY."""

    time_of_day: str | None = None
    time_source: str | None = None
    season: str | None = None
    season_source: str | None = None
    # None 이면 처음 사 보는 종류를 모른다
    first_time_categories: frozenset[str] | None = None
    # 이번 한 번의 예산(달러). source 는 REQUEST, QUESTION. Twin 의 예산 기준과 따로다
    budget_usd: float | None = None
    budget_source: str | None = None

    def first_time_for(self, kinds: set[str], owned: set[str]) -> str | None:
        if self.first_time_categories is not None and kinds & self.first_time_categories:
            return "true"
        if kinds & owned:
            return "false"
        return None


def build_context(category: str | None, *, time_of_day: str | None = None, season: str | None = None,
                  question: str | None = None, first_time_categories=None,
                  budget_usd: float | None = None) -> UseContext:
    """요청의 값 → 질문 글의 낱말 → 상품 종류의 기본값 순서로 상황을 정한다."""
    time_value, time_source = None, None
    if time_of_day:
        time_value, time_source = time_of_day, "REQUEST"
    elif (q := read_slot(question, "time_of_day")) is not None:
        time_value, time_source = q, "QUESTION"
    elif category in CATEGORY_DEFAULT_TIME:
        time_value, time_source = CATEGORY_DEFAULT_TIME[category], "CATEGORY"
    season_value, season_source = None, None
    if season:
        season_value, season_source = season, "REQUEST"
    elif (q := read_slot(question, "season")) is not None:
        season_value, season_source = q, "QUESTION"
    first = frozenset(first_time_categories) if first_time_categories is not None else None
    budget_value, budget_source = None, None
    if budget_usd:
        budget_value, budget_source = float(budget_usd), "REQUEST"
    elif (b := read_budget(question)) is not None:
        budget_value, budget_source = b, "QUESTION"
    return UseContext(time_value, time_source, season_value, season_source, first, budget_value, budget_source)


@dataclass
class ConditionalNote:
    criterion_id: str
    label: str
    reason: str
    slot: str | None = None
    status: str = UNKNOWN


@dataclass
class ConditionalNotes:
    applied: list[ConditionalNote] = field(default_factory=list)
    skipped: list[ConditionalNote] = field(default_factory=list)
    unknown: list[ConditionalNote] = field(default_factory=list)

    def add(self, note: ConditionalNote) -> None:
        {APPLIED: self.applied, SKIPPED: self.skipped, UNKNOWN: self.unknown}[note.status].append(note)


def frame_label(condition: str | None) -> str:
    frame = parse_condition(condition)
    if frame and request_language.get() == "en":
        return {("time_of_day", "AM"): "In the morning:", ("time_of_day", "PM"): "At night:",
                ("season", "summer"): "In summer:", ("season", "winter"): "In winter:",
                ("first_time", "true"): "For a first purchase:"}[frame]
    return FRAME_LABELS[frame] if frame else (condition or "").strip()


def evaluate(condition: str, ctx: UseContext, *, kinds: set[str], owned: set[str]) -> tuple[str, str | None, str]:
    """(status, slot, 이유)."""
    frame = parse_condition(condition)
    if frame is None:
        return UNKNOWN, None, copy_text("조건을 읽지 못해 중립으로 두었어요.", "This condition was unclear, so it did not affect the ranking.")
    slot, value = frame
    if slot == "time_of_day":
        current = ctx.time_of_day
        if current is None:
            return UNKNOWN, slot, copy_text("아침에 쓸지 밤에 쓸지 몰라 중립으로 두었어요.", "Your time of use is unknown, so this preference did not affect the ranking.")
    elif slot == "season":
        current = ctx.season
        if current is None:
            return UNKNOWN, slot, copy_text("어느 계절에 쓸지 몰라 중립으로 두었어요.", "The season is unknown, so this preference did not affect the ranking.")
    else:
        current = ctx.first_time_for(kinds, owned)
        if current is None:
            return UNKNOWN, slot, copy_text("처음 사 보는 종류인지 몰라 중립으로 두었어요.", "We do not know whether this is your first purchase in this category.")
        if current == value:
            return APPLIED, slot, copy_text("처음 사 보는 종류라 넣었어요.", "Applied because this is your first purchase in this category.")
        return SKIPPED, slot, copy_text("이미 쓰는 종류라 넣지 않았어요.", "You already use this category, so this first-purchase preference was skipped.")
    word = VALUE_WORDS.get(current, current)
    if current == value:
        return APPLIED, slot, copy_text(f"{word}에 쓸 제품이라 넣었어요.", f"Applied for {current} use.")
    return SKIPPED, slot, copy_text(f"{word}에 쓸 제품이라 넣지 않았어요.", f"Skipped for {current} use.")


def context_question(unknown: list[ConditionalNote]) -> dict | None:
    """모르는 조건 가운데 time_of_day 나 season 틀이 있을 때 한 번 묻는다(time_of_day 먼저)."""
    slots = {n.slot for n in unknown}
    for slot in ("time_of_day", "season"):
        if slot in slots:
            text, options = QUESTIONS[slot]
            if request_language.get() == "en":
                if slot == "time_of_day":
                    text, options = "When will you use it?", (("AM", "Morning"), ("PM", "Night"))
                else:
                    text, options = "Which season are you shopping for?", (("summer", "Summer"), ("winter", "Winter"))
            return {"slot": slot, "text": text, "options": [{"value": v, "label": label} for v, label in options]}
    return None
