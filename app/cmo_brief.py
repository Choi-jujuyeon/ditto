"""Editable survey inputs and conservative natural-language draft extraction."""

import re
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

import cmo_llm


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True, allow_inf_nan=False)


class Price(InputModel):
    amount: float = Field(gt=0, le=1_000_000_000)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class PriceRange(InputModel):
    minAmount: float = Field(gt=0, le=1_000_000_000)
    maxAmount: float = Field(gt=0, le=1_000_000_000)
    currency: str = Field(pattern=r"^[A-Z]{3}$")

    @model_validator(mode="after")
    def ordered(self):
        if self.minAmount >= self.maxAmount:
            raise ValueError("가격대의 상한은 하한보다 커야 합니다.")
        return self


class Brief(InputModel):
    category: str | None = Field(None, min_length=1, max_length=80)
    market: str | None = Field(None, pattern=r"^[A-Z]{2}$")
    targetAudience: str | None = Field(None, min_length=1, max_length=500)
    valueProposition: str | None = Field(None, min_length=1, max_length=500)
    featureTags: list[str] = Field(default_factory=list, max_length=3)
    workingName: str | None = Field(None, min_length=1, max_length=120)
    price: Price | PriceRange | None = None

    @field_validator("featureTags")
    @classmethod
    def normalized_tags(cls, tags):
        values = [re.sub(r"[ -]+", "_", tag.lower()) for tag in tags]
        if any(not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", tag) for tag in values):
            raise ValueError("featureTags에는 표준 영문 코드를 입력해 주세요.")
        if len(set(values)) != len(values):
            raise ValueError("특성 태그가 중복됩니다.")
        return values


FIELD_QUESTIONS = {
    "category": "어떤 제품군을 출시할 계획인가요?",
    "market": "어느 국가 시장에서 먼저 평가할까요?",
    "targetAudience": "어떤 고객이나 사용 상황을 대상으로 하나요?",
    "valueProposition": "사용자가 이 제품을 선택할 구체적인 이유는 무엇인가요?",
    "featureTags": "설문에서 확인할 제품 특징을 1~3개 선택해 주세요.",
}
TAG_PATTERNS = {
    "lightweight": r"가볍|가벼|워터\s?젤|워터\s?겔|lightweight|weightless",
    "hydration": r"보습|촉촉|수분|hydrat|moisturi",
    "low_stickiness": r"끈적(?:임|이지|거림)?\s*(?:이\s*)?(?:적|않|없)|산뜻|non.?sticky",
    "low_scent": r"무향|향(?:기|료)?\s*(?:이|가)?\s*(?:없|무첨가)|향료(?:를)?\s*(?:뺀|(?:넣지|쓰지|사용하지)\s*않)|fragrance.free|unscented",
    "no_white_cast": r"백탁\s*(?:이\s*)?(?:없는|없이|적)|no white cast",
    "low_irritation": r"저자극|순한|자극이 적",
    "fast_absorption": r"빠른 흡수|빠르게 흡수|흡수가 빠",
    "non_greasy": r"보송|기름지지|번들거리지",
    "no_pilling": r"밀리지|밀림 없는",
    "long_wear": r"지속력|롱웨어|long.wear",
    "blendability": r"발림성|고르게 펴",
    "high_coverage": r"커버력|높은 커버",
    "color_payoff": r"발색|선명한 색",
    "frizz_control": r"부스스|곱슬 완화",
    "detangling": r"엉킴|빗질",
    "ease_of_use": r"사용하기 쉬운|간편",
    "value_for_money": r"가성비|합리적인 가격",
}
CATEGORIES = {
    "sun-care": r"선크림|선케어|선쿠션|자외선\s*차단|sunscreen|sun.?care",
    "serum": r"세럼|앰플|serum", "moisturizer": r"수분\s?크림|보습\s?크림|로션|moisturizer",
    "cleanser": r"클렌[징저]|세안|cleanser", "lip-care": r"립밤|립케어|lip.?balm",
    "makeup": r"파운데이션|립스틱|쿠션|마스카라|메이크업",
    "hair-care": r"샴푸|트리트먼트|헤어|shampoo",
}
MARKETS = {"KR": r"한국|국내|대한민국|한국시장|\bKR\b", "US": r"미국|\bUS\b",
           "JP": r"일본|\bJP\b", "CN": r"중국|\bCN\b", "GB": r"영국|\bGB\b"}

# Keep Korean connective endings on the preceding clause so that "보습은 빼고
# 무향으로" applies the exclusion to hydration alone. Preserve decimal and thousands separators.
CLAUSE_BREAK = re.compile(
    r"[!?。;\n]|(?<!\d)[.,]|[.,](?!\d)|(?<=고)\s+|(?<=지만)\s+|(?<=하되)\s+|(?<=대신)\s+|"
    r"(?=(?:이번\s*제품|신제품|우리\s*제품)(?:은|에는|에서는|에선))"
)
REFERENCE = re.compile(
    r"(?:기존|종전|이전|타사|경쟁사)\s*(?:제품|상품|모델|시안|선크림|가격|판매가)"
    r"(?!\s*(?:보다|대비|에\s*비해|과\s*달리))|경쟁사(?:는|의)|reference product", re.I
)
EXCLUDED = re.compile(
    r"제외|말고|대신|빼(?:고|기|자|\s*주)|뺀|뺐|제거|생략|아니|아닌|아님|아닙|원치\s*않|"
    r"(?:포함|강조|원|반영|추가|적용|채택)하?지\s*않|(?:넣|쓰)지\s*않|필요(?:가|는)?\s*없"
)
# Patterns sometimes match a stem (e.g. 가벼 in 가벼움). Only explicit
# coordination lets a subsequent exclusion apply to the preceding mention.
TAG_JOIN = re.compile(r"\s*(?:움|움감|감|력|성|함)?\s*(?:과|와|랑|이랑|및|하고|·|/|and)\s*", re.I)

PRICE_UNITS = {"원": "KRW", "달러": "USD", "엔": "JPY", "파운드": "GBP", "위안": "CNY", "유로": "EUR"}
PRICE_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
PRICE_AMOUNT = rf"{PRICE_NUMBER}(?:\s*만(?:\s*{PRICE_NUMBER}\s*천)?|\s*천)?"
PRICE_UNIT = "|".join(PRICE_UNITS)
PRICE_CODES = {code: unit for unit, code in PRICE_UNITS.items()}
PRICE_CODES.update({"₩": "원", "$": "달러", "£": "파운드", "€": "유로"})
PRICE_CODE = "|".join(re.escape(code) for code in PRICE_CODES)


def missing_info(brief):
    missing = [field for field in FIELD_QUESTIONS if not brief.get(field)]
    return missing, [FIELD_QUESTIONS[field] for field in missing]


def _price_in_clause(text):
    # Normalize common ISO / symbol forms to the existing postfix parser. ¥ is
    # shared by JPY and CNY and therefore requires an explicit currency code.
    text = re.sub(rf"({PRICE_AMOUNT})\s*({PRICE_CODE})(?![a-z])",
                  lambda m: m[1] + PRICE_CODES[m[2].upper()], text, flags=re.I)
    text = re.sub(rf"(?<![a-z])({PRICE_CODE})\s*({PRICE_AMOUNT})",
                  lambda m: m[2] + PRICE_CODES[m[1].upper()], text, flags=re.I)
    # A ceiling or vague price band alone gives no confirmed endpoints.
    if re.search(rf"(?:{PRICE_UNIT})\s*(?:이하|이상|미만|초과|대|정도|안팎|할인|저렴|비싸|높|낮|or (?:less|more)|and up)|"
                 rf"\b(?:under|below|above|over|around|approximately|about|up to|at (?:least|most)|"
                 rf"less than|more than)\s*{PRICE_AMOUNT}|[<>≤≥]", text, re.I):
        return None

    def value(raw):
        parts = re.findall(rf"({PRICE_NUMBER})\s*(만|천)?", raw)
        return sum(Decimal(n.replace(",", "")) * {"만": 10000, "천": 1000, "": 1}[unit] for n, unit in parts)

    priced = rf"({PRICE_AMOUNT})\s*({PRICE_UNIT})"
    ranges = re.finditer(rf"({PRICE_AMOUNT})\s*({PRICE_UNIT})?\s*(?:~|∼|–|-|에서|부터|to)\s*"
                         rf"({PRICE_AMOUNT})\s*({PRICE_UNIT})?", text, re.I)
    for pair in ranges:
        left, first_unit, right, last_unit = pair.groups()
        if not first_unit and not last_unit:
            continue
        if not last_unit and re.match(r"\s*(?:ml|mg|kg|oz|g\b|그램|밀리)", text[pair.end():], re.I):
            return None
        if re.search(priced, text[:pair.start()] + " " + text[pair.end():]):
            return None
        if first_unit and last_unit and first_unit != last_unit:
            return None
        if not first_unit and re.fullmatch(PRICE_NUMBER, left) and re.fullmatch(rf"{PRICE_NUMBER}\s*[만천]", right):
            left += right[-1]
        lo, hi = value(left), value(right)
        if 0 < lo < hi <= 1_000_000_000:
            return {"minAmount": float(lo), "maxAmount": float(hi), "currency": PRICE_UNITS[first_unit or last_unit]}
        return None
    singles = re.findall(priced, text)
    if len(singles) == 1:
        raw_amount, currency = singles[0]
        amount = value(raw_amount)
        if 0 < amount <= 1_000_000_000:
            return {"amount": float(amount), "currency": PRICE_UNITS[currency]}
    return None


def _explicit_price(text):
    candidates = []
    for clause in CLAUSE_BREAK.split(text):
        if REFERENCE.search(clause) or re.search(r"원가|배송비|구매\s*예산|기존가|\b(?:competitor|shipping|cost|budget)\b", clause, re.I):
            continue
        if re.search(rf"가격|판매가|출시가|정가|\bprice|[\d만천]\s*(?:{PRICE_UNIT})|{PRICE_CODE}", clause, re.I) and re.search(
            r"미정|미확정|정하지\s*않|정해지지\s*않|결정되지\s*않|논의\s*중|검토\s*중|\b(?:TBD|undecided|not (?:yet )?(?:set|decided))\b", clause, re.I
        ):
            return None
        price = _price_in_clause(clause)
        if price is not None and price not in candidates:
            candidates.append(price)
    return candidates[0] if len(candidates) == 1 else None


def _feature_tags(text):
    supported, excluded = set(), set()
    for clause in CLAUSE_BREAK.split(text):
        if REFERENCE.search(clause):
            continue
        mentions = sorted((match.start(), match.end(), tag) for tag, pattern in TAG_PATTERNS.items()
                          for match in re.finditer(pattern, clause, re.I))
        group = set()
        group_excluded = False
        for index, (start, end, tag) in enumerate(mentions):
            previous_end = mentions[index - 1][1] if index else 0
            next_start = mentions[index + 1][0] if index + 1 < len(mentions) else len(clause)
            prefix, suffix = clause[previous_end:start], clause[end:next_start]
            group.add(tag)
            if (EXCLUDED.search(suffix) or re.match(r"지\s*않", suffix)
                    or re.search(r"(?:제외할|제외\s*대상|뺄|원하지 않는)(?:\s*특징)?\s*[:：]?\s*$", prefix)
                    or re.search(r"\b(?:not|without|exclude)\s+(?:a\s+)?$", prefix, re.I)):
                group_excluded = True
            if index + 1 == len(mentions) or not TAG_JOIN.fullmatch(suffix):
                (excluded if group_excluded else supported).update(group)
                group = set()
                group_excluded = False
    return [tag for tag in TAG_PATTERNS if tag in supported - excluded]


def _local_draft(text):
    tags = _feature_tags(text)
    category = next((c for c, pattern in CATEGORIES.items() if re.search(pattern, text, re.I)), None)
    markets = [code for code, pattern in MARKETS.items() if re.search(pattern, text, re.I)]
    audience = re.search(r"(?:타깃|타겟|대상)\s*[:：]\s*([^.;\n]{1,100})", text)
    if audience is None:
        audience = re.search(r"((?:[1-6]0대\s*)?(?:직장인|청소년|대학생|민감성 피부|건성 피부|지성 피부))", text)
    name = re.search(r"(?:가칭|제품명)\s*[:：]\s*([^,.;\n]{1,100})", text)
    return {"category": category, "market": markets[0] if len(markets) == 1 else None,
            "targetAudience": audience[1].strip() if audience else None,
            "featureTags": tags[:3], "workingName": name[1].strip() if name else None,
            "valueProposition": text[:500] if category and tags else None, "price": _explicit_price(text)}


def make_draft(idea_text):
    model = cmo_llm.configured_model()
    raw = cmo_llm.extract_brief(model, idea_text, list(TAG_PATTERNS)) if model else _local_draft(idea_text)
    try:
        brief = Brief.model_validate(raw).model_dump()
    except ValidationError as exc:
        raise cmo_llm.ProviderError("기획안 초안의 입력 형식을 확인하지 못했습니다.") from exc
    if model:
        # A well-formed provider response can still invent an amount, reverse a
        # negation or miss a synonym. Apply the same source checks in both modes.
        supported = _feature_tags(idea_text)
        ranked = dict.fromkeys([*brief["featureTags"], *supported])
        brief["featureTags"] = [tag for tag in ranked if tag in supported][:3]
        brief["price"] = _explicit_price(idea_text)
    missing, questions = missing_info(brief)
    return {"brief": brief, "missingFields": missing, "clarifyingQuestions": questions}
