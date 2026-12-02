"""경쟁사 조건 뽑기와 포지셔닝 뽑기의 규칙 대체. 기준: docs/06 3절 `extract_competitor_offer`의 "규칙 대체" 칸,
docs/05 3절 포지셔닝("규칙 대체는 확신이 없으면 빈 목록").

조건: 정규식으로 `$N off`, `N% off`, `orders of $N or more`, `over $N`(무료 배송), `spend $N`(증정)을 읽는다.
값마다 그 값이 나온 문장을 그대로 인용으로 붙인다. 지시처럼 보이는 문장은 읽지 않는다.
혜택과 조건 문장은 코드가 숫자로 만든다. 예외를 던지지 않는다.

포지셔닝: 보수적으로 두 측면만 읽는다. 가격대는 `under $N`, `$N-$M`이 든 문장, 타깃은 `for ... skin`,
`beginners`, `first-time`이 든 문장. 할인·배송 문장과 지시 문장은 읽지 않는다. 큐레이션과 메시지는 낱말로
확신할 수 없어 내보내지 않는다. 요약 문장은 고정 틀로 쓰고, 숫자는 인용 문장에서 읽은 값만 쓴다.
"""

from __future__ import annotations

import re
from typing import Any

from ai.fallback import rule
from ai.tasks.extract_competitor_offer import (
    ExtractCompetitorOfferInput,
    ExtractCompetitorOfferOutput,
    ExtractedOffer,
    OfferQuotes,
    looks_like_instruction,
)
from ai.tasks.extract_positioning import ExtractPositioningInput, ExtractPositioningOutput, PositioningDraft

_N = r"(\d+(?:\.\d{1,2})?)"
_I = re.IGNORECASE
DISC_USD = re.compile(rf"\$\s?{_N}\s+off\b", _I)
DISC_PCT = re.compile(rf"{_N}\s?%\s+off\b", _I)
MIN_ORDER = (
    re.compile(rf"\borders?\s+of\s+\$\s?{_N}\s+or\s+more\b", _I),
    re.compile(rf"\bminimum\s+(?:order|purchase)\s+(?:of\s+)?\$\s?{_N}", _I),
    re.compile(rf"\b(?:orders?|purchases?)\s+of\s+\$\s?{_N}\+", _I),
)
SPEND = re.compile(rf"\bspend\s+\$\s?{_N}", _I)
US_OVER = re.compile(rf"\bU\.?S\.?\s+orders?\s+over\s+\$\s?{_N}", _I)
OVER = re.compile(rf"\bover\s+\$\s?{_N}", _I)
FREE_SHIPPING = re.compile(r"\bfree\b.*\bshipping\b", _I)
GIFT = re.compile(r"\b(?:free|complimentary)\b.*\b(?:gift|mini|minis|sample|samples|mist|deluxe)\b"
                  r"|\bgift\s+with\s+purchase\b", _I)
NO_MINIMUM = re.compile(r"\bno\s+minimum\b", _I)
ONCE_PER_CUSTOMER = re.compile(r"\b(?:one|once)\s+(?:use\s+)?per\s+customer\b|\blimit\s+one\b", _I)
FIRST_ORDER = re.compile(r"\bfirst\s+(?:order|purchase)\b", _I)

_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z가-힣\"“(])")


def sentences(text: str) -> list[str]:
    """줄과 문장으로 나눈다. "U.S. orders", "HELLOSOKO! at" 처럼 뒤가 소문자면 나누지 않는다."""
    out = []
    for line in (text or "").splitlines():
        out += [s.strip() for s in _SPLIT.split(line) if s.strip()]
    return out


def _num(m: re.Match[str]) -> float:
    return float(m.group(1))


def _first(patterns, s: str) -> re.Match[str] | None:
    for p in patterns:
        m = p.search(s)
        if m:
            return m
    return None


class _Draft:
    def __init__(self, offer_type: str) -> None:
        self.offer_type = offer_type
        self.values: dict[str, Any] = {}
        self.quotes: dict[str, str] = {}
        self.conditions: list[str] = []
        self.condition_quotes: list[str] = []

    def put(self, field: str, value: Any, quote: str) -> None:
        if field not in self.values:
            self.values[field] = value
            self.quotes[field] = quote

    def condition(self, text: str, quote: str) -> None:
        if text not in self.conditions:
            self.conditions.append(text)
        if quote not in self.condition_quotes:
            self.condition_quotes.append(quote)

    def build(self) -> ExtractedOffer:
        values = dict(self.values)
        quotes = dict(self.quotes)
        if self.conditions:
            values["condition_text"] = ", ".join(self.conditions)
            quotes["condition_text"] = " ".join(self.condition_quotes)
        return ExtractedOffer(offer_type=self.offer_type, **values, quotes=OfferQuotes(**quotes))


@rule
def extract_competitor_offer(inp: ExtractCompetitorOfferInput) -> ExtractCompetitorOfferOutput:
    drafts: dict[str, _Draft] = {}
    pending_new_customer: list[tuple[str, str]] = []

    def get(kind: str) -> _Draft:
        return drafts.setdefault(kind, _Draft(kind))

    for s in sentences(inp.raw_text):
        if looks_like_instruction(s):
            continue  # 안내문 속 지시는 따르지도, 조건으로 읽지도 않는다
        if FREE_SHIPPING.search(s):
            m = US_OVER.search(s) or OVER.search(s) or _first(MIN_ORDER, s)
            if m:
                d = get("SHIPPING")
                n = _num(m)
                d.put("free_shipping_threshold_usd", n, s)
                d.put("benefit_text", f"{n:g}달러 초과 무료 배송" if m.re in (US_OVER, OVER) else f"{n:g}달러 이상 무료 배송", s)
                if m.re is US_OVER:
                    d.condition("미국 주문 기준", s)
            continue
        disc_usd, disc_pct = DISC_USD.search(s), DISC_PCT.search(s)
        if not (disc_usd or disc_pct) and GIFT.search(s):
            m = SPEND.search(s) or _first(MIN_ORDER, s)
            if m:
                d = get("GIFT")
                n = _num(m)
                d.put("benefit_text", "증정품", s)
                d.put("min_order_usd", n, s)
                d.condition(f"{n:g}달러 이상 구매", s)
            continue
        if disc_usd or disc_pct:
            d = get("NEW_CUSTOMER")
            if disc_usd:
                d.put("discount_usd", _num(disc_usd), s)
                d.put("benefit_text", f"{_num(disc_usd):g}달러 할인", s)
            else:
                d.put("discount_pct", _num(disc_pct), s)
                d.put("benefit_text", f"{_num(disc_pct):g}% 할인", s)
            m = _first(MIN_ORDER, s)
            if m:
                d.put("min_order_usd", _num(m), s)
            if FIRST_ORDER.search(s):
                d.condition("첫 주문", s)
        if NO_MINIMUM.search(s):
            pending_new_customer.append(("최소 구매액 없음", s))
        if ONCE_PER_CUSTOMER.search(s):
            pending_new_customer.append(("고객당 한 번", s))

    if "NEW_CUSTOMER" in drafts:
        for text, quote in pending_new_customer:
            drafts["NEW_CUSTOMER"].condition(text, quote)
    order = ("NEW_CUSTOMER", "GIFT", "SHIPPING", "PRODUCT_PRICE")
    return ExtractCompetitorOfferOutput(offers=[drafts[k].build() for k in order if k in drafts])


# ---------------------------------------------------------------- extract_positioning

PRICE_UNDER = re.compile(rf"\bunder\s+\$\s?{_N}", _I)
PRICE_BETWEEN = re.compile(rf"\$\s?{_N}\s?[-–—]\s?\$\s?{_N}", _I)
TARGET_SKIN = re.compile(r"\bfor\s+((?:[a-z,-]+\s+){0,4}?)skin\b", _I)
TARGET_BEGINNER = re.compile(r"\bbeginners?\b", _I)
TARGET_FIRST_TIME = re.compile(r"\bfirst[\s-]time\b", _I)
# 이런 말이 붙은 피부 표현("for all skin types", "for your skin")은 타깃으로 읽지 않는다
_NOT_A_TARGET = {"all", "every", "any", "your", "my", "our", "healthy", "glowing", "better", "happy"}
_SKIN_WORDS = (("sensitive", "민감한 피부"), ("dry", "건조한 피부"), ("oily", "지성 피부"),
               ("combination", "복합성 피부"), ("acne-prone", "트러블이 잦은 피부"))


def _skin_labels(words: str) -> list[str]:
    tokens = set(re.findall(r"[a-z]+(?:-[a-z]+)?", words.casefold()))
    if not tokens or tokens & _NOT_A_TARGET:
        return []
    return [ko for en, ko in _SKIN_WORDS if en in tokens]


def _target_labels(s: str) -> list[str]:
    labels: list[str] = []
    if TARGET_FIRST_TIME.search(s):
        labels.append("처음 사는 고객")
    if TARGET_BEGINNER.search(s):
        labels.append("입문자")
    for m in TARGET_SKIN.finditer(s):
        labels += [x for x in _skin_labels(m.group(1)) if x not in labels]
    return labels


def _price_text(s: str) -> str | None:
    between = PRICE_BETWEEN.search(s)
    if between:
        low, high = float(between.group(1)), float(between.group(2))
        return f"소개 글이 밝힌 가격대: {low:g}~{high:g}달러." if low < high else None
    under = PRICE_UNDER.search(s)
    if under:
        return f"소개 글이 밝힌 가격대: {float(under.group(1)):g}달러 미만."
    return None


def _is_offer_sentence(s: str) -> bool:
    """할인·배송·증정 안내 문장. 포지셔닝의 근거로 읽지 않는다(조건 뽑기가 읽는다)."""
    return bool(DISC_USD.search(s) or DISC_PCT.search(s) or FREE_SHIPPING.search(s) or SPEND.search(s))


@rule
def extract_positioning(inp: ExtractPositioningInput) -> ExtractPositioningOutput:
    found: dict[str, PositioningDraft] = {}
    for s in sentences(inp.raw_text):
        if looks_like_instruction(s) or _is_offer_sentence(s):
            continue  # 소개 글 속 지시는 따르지도, 근거로 읽지도 않는다
        if "TARGET" not in found:
            labels = _target_labels(s)
            if labels:
                found["TARGET"] = PositioningDraft(aspect="TARGET", text=f"소개 글이 밝힌 타깃: {', '.join(labels)}.",
                                                   quote=s)
        if "PRICE_RANGE" not in found:
            text = _price_text(s)
            if text:
                found["PRICE_RANGE"] = PositioningDraft(aspect="PRICE_RANGE", text=text, quote=s)
    return ExtractPositioningOutput(items=[found[a] for a in ("TARGET", "PRICE_RANGE") if a in found])
