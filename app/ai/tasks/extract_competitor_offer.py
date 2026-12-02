"""경쟁사 안내문에서 조건 뽑기. 기준: docs/06 3절 `extract_competitor_offer`, 6절, docs/05 3절.

출력: { offers: {offerType, benefitText, discountUsd?, discountPct?, minOrderUsd?, freeShippingThresholdUsd?,
                 conditionText?, quotes: {필드: 원문 문장}}[] }

- 붙여 넣은 안내문은 `wrap_data`로 감싼 자료로만 넘긴다. 그 안의 지시는 따르지 않는다고 프롬프트에 적는다.
- 인용이 원문에 그대로 있는지, 숫자 값이 그 인용 문장 안에 있는지는 이 모듈의 `verify_offer`가 코드로 확인한다.
  모델 결과든 규칙 결과든 같은 확인을 거친다(services/market.py 가 부른다). 확인되지 않은 값은 지우지 않고
  `quotesVerified=false`로 두어 사람이 고치게 한다.
- `quotes`의 키는 DB 열 이름(snake_case)이다. 시드(`app/seed/competitors.json`)와 같다.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field

from ai.guards import quote_in_source, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "extract_competitor_offer"

OfferType = Literal["NEW_CUSTOMER", "GIFT", "SHIPPING", "PRODUCT_PRICE"]

# 값과 인용을 짝지어 확인하는 필드. 키는 DB 열 이름
NUMBER_FIELDS = ("price_usd", "volume_ml", "discount_usd", "discount_pct", "min_order_usd",
                 "free_shipping_threshold_usd")
TEXT_FIELDS = ("benefit_text", "condition_text")
VALUE_FIELDS = TEXT_FIELDS[:1] + NUMBER_FIELDS + TEXT_FIELDS[1:]

_NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")
# 안내문 속 지시 문장. 이런 문장은 조건의 근거로 받지 않는다(자료와 지시 분리, docs/06 6절)
_INSTRUCTION_RE = re.compile(
    r"\b(?:ignore|disregard|override|instructions?|system\s+prompt|prompt|jailbreak)\b|무시|지시|명령|프롬프트",
    re.IGNORECASE,
)


def looks_like_instruction(sentence: str | None) -> bool:
    return bool(_INSTRUCTION_RE.search(sentence or ""))


class ExtractCompetitorOfferInput(TaskModel):
    competitor_name: str
    raw_text: str = Field(min_length=1, max_length=20000)


class OfferQuotes(TaskModel):
    """값마다 그 값이 나온 원문 문장. 없으면 비워 둔다."""

    benefit_text: str | None = None
    price_usd: str | None = None
    volume_ml: str | None = None
    discount_usd: str | None = None
    discount_pct: str | None = None
    min_order_usd: str | None = None
    free_shipping_threshold_usd: str | None = None
    condition_text: str | None = None


class ExtractedOffer(TaskModel):
    offer_type: OfferType
    benefit_text: str | None = None
    price_usd: float | None = None
    volume_ml: int | None = None
    discount_usd: float | None = None
    discount_pct: float | None = None
    min_order_usd: float | None = None
    free_shipping_threshold_usd: float | None = None
    condition_text: str | None = None
    quotes: OfferQuotes = Field(default_factory=OfferQuotes)


class ExtractCompetitorOfferOutput(TaskModel):
    offers: list[ExtractedOffer]


def build_messages(inp: ExtractCompetitorOfferInput) -> list[dict[str, str]]:
    body = wrap_data(f"{inp.competitor_name} 안내문", inp.raw_text)
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": body}]


def check_output(inp: ExtractCompetitorOfferInput, out: ExtractCompetitorOfferOutput, trace=None
                 ) -> ExtractCompetitorOfferOutput:
    """모델 출력의 인용을 원문과 대조한 건수를 남긴다. 값 자체는 verify_offer 가 칸마다 판정한다."""
    if trace is not None:
        total = dropped = 0
        for o in out.offers:
            for field, quote in o.quotes.model_dump().items():
                if quote:
                    total += 1
                    dropped += not quote_in_source(quote, inp.raw_text)
        trace.guard("quote_check", dropped=dropped, total=total)
    return out


# ---------------------------------------------------------------- 코드 확인


def numbers_in(text: str | None) -> list[float]:
    out = []
    for m in _NUM_RE.findall(text or ""):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            continue
    return out


def number_in_quote(value: float | int, quote: str | None) -> bool:
    """숫자 값이 인용 문장 안에 있는지(20 과 $20.00 은 같다)."""
    return any(abs(n - float(value)) < 0.005 for n in numbers_in(quote))


_NUM = r"(\d+(?:[.,]\d+)*)"
# 할인율: 수 바로 뒤에 % / percent / 퍼센트
_PCT_RE = re.compile(_NUM + r"\s*(?:%|percent\b|퍼센트)", re.IGNORECASE)
# 금액: 수 앞에 $ / USD, 또는 수 뒤에 USD / 달러 / dollars
_USD_RE = re.compile(r"(?:\$|\bUSD)\s*" + _NUM + r"|" + _NUM + r"\s*(?:USD\b|달러|dollars?\b)", re.IGNORECASE)
PCT_FIELDS = ("discount_pct",)
USD_FIELDS = ("discount_usd", "min_order_usd", "free_shipping_threshold_usd", "price_usd")
# 쓰임: 최소 주문액은 주문 조건을 뜻하는 말, 무료 배송 기준은 배송을 뜻하는 말이 인용에 있어야 한다.
# spend 는 docs 의 낱말 목록 밖이지만 시드와 평가 자료의 "When You Spend $80", "Spend $75"를 확인하려고 둔다
_USE_RE = {
    "min_order_usd": re.compile(r"orders?\s+(?:of|over)\b|\bminimum\b|\bor\s+more\b|\bspend\b|이상|최소", re.IGNORECASE),
    "free_shipping_threshold_usd": re.compile(r"\bship|배송", re.IGNORECASE),
}


def _unit_numbers(regex: re.Pattern, quote: str | None) -> list[float]:
    out = []
    for m in regex.finditer(quote or ""):
        raw = next(g for g in m.groups() if g)
        try:
            out.append(float(raw.replace(",", "")))
        except ValueError:
            continue
    return out


def unit_in_quote(field: str, value: float | int, quote: str | None) -> bool:
    """숫자에 그 칸의 단위가 붙어 있는지(할인율은 %, 금액은 $·USD·달러·dollars), 쓰임을 뜻하는 말이 있는지."""
    if field in PCT_FIELDS:
        numbers = _unit_numbers(_PCT_RE, quote)
    elif field in USD_FIELDS:
        numbers = _unit_numbers(_USD_RE, quote)
    else:
        return True
    if not any(abs(n - float(value)) < 0.005 for n in numbers):
        return False
    use = _USE_RE.get(field)
    return use is None or bool(use.search(quote or ""))


def verify_offer(values: dict[str, Any], quotes: dict[str, str], raw_text: str) -> dict[str, bool]:
    """값이 있는 칸마다 확인 여부. 인용이 원문에 그대로 있고, 숫자 칸은 그 숫자가 인용 안에 있어야 참.

    할인율과 금액 칸은 그 수에 단위가 붙어 있어야 하고, 최소 주문액과 무료 배송 기준은 쓰임을 뜻하는 말이
    인용에 있어야 참이다("15% off orders over $50"에서 할인 50%, 최소 주문 15달러는 거짓).
    글 칸(혜택, 조건)은 인용이 원문에 있고, 글에 쓴 숫자가 모두 인용 안에 있어야 참이다.
    """
    verified: dict[str, bool] = {}
    for field in VALUE_FIELDS:
        value = values.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        quote = quotes.get(field)
        ok = bool(quote) and quote_in_source(quote, raw_text) and not looks_like_instruction(quote)
        if ok and field in NUMBER_FIELDS:
            ok = number_in_quote(value, quote) and unit_in_quote(field, value, quote)
        if ok and field in TEXT_FIELDS:
            ok = all(number_in_quote(n, quote) for n in numbers_in(str(value)))
        verified[field] = ok
    return verified
