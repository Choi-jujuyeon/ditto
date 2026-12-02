"""검증 장치. 기준: docs/06-AI-에이전트-명세서.md 6절.

모델이 낸 값을 코드가 확인한다. 걸러 낸 건수는 호출한 쪽이 `Trace.guard`로 남긴다.

- 인용문 대조: `quote_in_source`, `verify_quotes`
- ID 확인: `keep_known_ids`
- 숫자 분리: `has_money_or_number`
- 금지 표현: `has_forbidden_expression`
- 문장 걸러 내기: `filter_sentences` (숫자 문장과 금지 표현 문장을 버리고, 금지 표현이 있었으면 안내 문장을 붙인다)
- 필수 제외: `AVOID_INGREDIENT_SYNONYMS`, `find_avoided_ingredients`
- 자료와 지시 분리: `wrap_data`
"""

from __future__ import annotations

import html
import re
import unicodedata
from functools import lru_cache
from typing import Callable, Iterable, Iterator, TypeVar

T = TypeVar("T")

# ---------------------------------------------------------------- 인용문 대조


def normalize_text(text: str) -> str:
    """대조용 정규화: 전각·반각 통일(NFKC), 대소문자 무시, 문장부호와 기호는 공백, 공백은 하나로."""
    text = unicodedata.normalize("NFKC", text or "").casefold()
    chars = []
    for ch in text:
        category = unicodedata.category(ch)
        if category.startswith("P") or category.startswith("S"):
            chars.append(" ")
        elif ch.isspace():
            chars.append(" ")
        else:
            chars.append(ch)
    return " ".join("".join(chars).split())


def quote_in_source(quote: str, source: str) -> bool:
    """인용문이 원문에 그대로 있는지. 공백과 문장부호 차이는 봐준다. 낱말이 하나라도 다르면 False."""
    q = normalize_text(quote)
    if not q:
        return False
    return q in normalize_text(source)


def verify_quotes(
    items: Iterable[T],
    get_quote: Callable[[T], str | None],
    sources: Iterable[str],
) -> tuple[list[T], int]:
    """인용문이 sources 중 하나에 있는 항목만 남긴다. (남은 것, 버린 건수)."""
    normalized_sources = [normalize_text(s) for s in sources if s]
    kept: list[T] = []
    dropped = 0
    for item in items:
        q = normalize_text(get_quote(item) or "")
        if q and any(q in s for s in normalized_sources):
            kept.append(item)
        else:
            dropped += 1
    return kept, dropped


# ---------------------------------------------------------------- ID 확인


def keep_known_ids(
    items: Iterable[T],
    get_id: Callable[[T], str | None],
    allowed_ids: Iterable[str],
) -> tuple[list[T], int]:
    """출력의 ID가 입력에 있던 것인 항목만 남긴다. (남은 것, 버린 건수)."""
    allowed = set(allowed_ids)
    kept: list[T] = []
    dropped = 0
    for item in items:
        if get_id(item) in allowed:
            kept.append(item)
        else:
            dropped += 1
    return kept, dropped


# ---------------------------------------------------------------- 숫자 분리

# 숫자(전각 포함), 통화 기호, 금액·비율 낱말. 금액, 비율, 건수는 코드 값만 화면에 낸다(AGENTS.md).
_NUMBER_RE = re.compile(
    r"[0-9０-９]"
    r"|[$¢£€¥₩＄￠￡￥￦]"
    r"|%|％|퍼센트|프로\b|달러|센트"
    r"|\b(?:usd|dollars?|cents?|percent)\b",
    re.IGNORECASE,
)


def has_money_or_number(sentence: str) -> bool:
    return bool(_NUMBER_RE.search(sentence or ""))


# ---------------------------------------------------------------- 금지 표현

# 피부 반응, 효능, 안전을 단정하는 표현. 걸리면 그 문장을 버린다.
FORBIDDEN_PATTERNS: tuple[str, ...] = (
    r"트러블[이가]?\s*(?:생기지|나지|일어나지)\s*않",
    r"트러블[이가]?\s*안\s*(?:생|나)",
    r"트러블(?:이|은|는)?\s*없(?:다|습니다|어요|을\s*거)",
    r"(?:부작용|자극)[이은는]?\s*없(?:다|습니다|어요|을\s*거)",
    r"효과가\s*있(?:다|습니다|어요|을\s*거)",
    r"효과(?:를|가)\s*보장",
    r"안전(?:하다|합니다|해요|한\s*성분입니다)",
    r"피부에\s*(?:무조건|반드시)\s*맞",
    r"\b(?:won'?t|will\s+not|doesn'?t|does\s+not|never)\s+(?:cause|give\s+you)\s+(?:any\s+)?(?:breakouts?|irritation|acne|side\s+effects?)",
    r"\bno\s+(?:breakouts?|irritation|side\s+effects?)\b",
    r"\b(?:is|it'?s|are|totally|completely|100%)\s+safe\b",
    r"\b(?:clinically\s+proven|guaranteed?\s+(?:to|results?))\b",
    r"\b(?:it|this)\s+(?:works|is\s+effective)\b",
)
_FORBIDDEN_RE = re.compile("|".join(f"(?:{p})" for p in FORBIDDEN_PATTERNS), re.IGNORECASE)

NOTICE_KO = "피부 반응과 효과는 사람마다 다를 수 있어요."
NOTICE_EN = "Skin reactions and results can differ from person to person."


def has_forbidden_expression(sentence: str) -> bool:
    return bool(_FORBIDDEN_RE.search(sentence or ""))


# ---------------------------------------------------------------- 문장 걸러 내기

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+|\n+")
_HANGUL_RE = re.compile(r"[가-힣]")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text or "") if s and s.strip()]


def filter_sentences(
    text: str,
    *,
    drop_numbers: bool = True,
    drop_forbidden: bool = True,
) -> tuple[str, int]:
    """모델이 쓴 글에서 숫자·통화 문장과 금지 표현 문장을 버린다. (남은 글, 버린 문장 수).

    금지 표현 때문에 버린 문장이 있으면 끝에 안내 문장을 붙인다.
    """
    kept: list[str] = []
    dropped = 0
    forbidden_found = False
    for sentence in split_sentences(text):
        if drop_forbidden and has_forbidden_expression(sentence):
            dropped += 1
            forbidden_found = True
            continue
        if drop_numbers and has_money_or_number(sentence):
            dropped += 1
            continue
        kept.append(sentence)
    if forbidden_found:
        kept.append(NOTICE_KO if _HANGUL_RE.search(text or "") else NOTICE_EN)
    return " ".join(kept), dropped


# ---------------------------------------------------------------- 필수 제외 (기피 성분)

# 라벨에 서로 바꿔 쓰는 이름. 대조 규칙은 아래 find_avoided_ingredients 위의 설명을 본다.
AVOID_INGREDIENT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "fragrance": ("fragrance", "parfum", "perfume", "향료"),
    "water": ("water", "aqua", "eau", "정제수"),
}
_ALIAS_GROUPS = tuple(frozenset(normalize_text(s) for s in (key, *aliases))
                      for key, aliases in AVOID_INGREDIENT_SYNONYMS.items())
_SECTION = re.compile(r"\b(?:(?:in)?active\s+|other\s+|full\s+)?ingredients?\s*:|\[[A-E]\s+[가-힣 ]+\]", re.I)
_LOCANT_LEFT = re.compile(r"(?:^|[\s(])\d{1,2}(?:,\s*\d{1,2})*$")
_LOCANT_RIGHT = re.compile(r"\s*\d{1,2}(?:,\s*\d{1,2})*\s*[-–−]")
_OPTIONAL_PREFIX = re.compile(
    r"^[\s\[(]*(?:(?:may\s+(?:also\s+)?contain|peut\s+contenir|\+\s*/\s*[-−])[\s\]\[()/:\-]*)+", re.I)
_PRINT_CODE = re.compile(r"<ILN[\w.-]+>|\[V\d+[A-Z]?\]", re.I)
_CI_CODE = re.compile(r"\bC\.?\s*I\.?\s*(\d{5})\b", re.I)
_DOT_BEFORE_NAME = re.compile(r"\s*[A-Za-z]")
_PERCENT = r"\d+(?:[.,]\d+)?\s*(?:%|percent)(?:\s*w/w)?"
_CONCENTRATION = re.compile(rf"^\s*{_PERCENT}\s+|\s*\(?{_PERCENT}\)?[.*\s]*$", re.I)
_BOTANICAL = re.compile(r"([a-z][a-z-]+ [a-z][a-z-]+)\s*\(([^()]+)\)\s+"
                        r"((?:(?:seed|root|flower|fruit|leaf|bark|kernel) )?(?:oil|extract|juice|water|butter))", re.I)


def ingredient_terms(name: str) -> set[str]:
    key = normalize_text(name)
    return next((set(group) for group in _ALIAS_GROUPS if key in group), {key} if key else set())


def ingredient_declarations(label: str) -> Iterator[str]:
    text = unicodedata.normalize("NFKC", html.unescape(label))
    text = _OPTIONAL_PREFIX.sub("", _SECTION.sub(";", text))
    text = _PRINT_CODE.sub("", text)
    start = depth = 0
    for i, char in enumerate(text):
        if char in "([":
            depth += 1
        elif char in ")]":
            depth = max(depth - 1, 0)
        elif (char == "." and not depth and _DOT_BEFORE_NAME.match(text, i + 1)
              and not re.search(r"(?:\b[a-z]{1,2}|\bdenat|\bext)\s*$", text[start:i], re.I)):
            yield text[start:i]
            start = i + 1
        elif not depth and char in ",;|•·、\r\n":
            # The punctuation between numeric locants belongs to the compound.
            if (char == "," and _LOCANT_RIGHT.match(text, i + 1)
                    and _LOCANT_LEFT.search(text[start:i].strip())):
                continue
            yield text[start:i]
            start = i + 1
    yield text[start:]


# docs/06 6절 "기피 성분 대조 규칙". 필수 제외는 놓치지 않는 쪽으로 판정한다.
# 선언 이름(쉼표로 나눈 한 항목)과 그것을 `/`와 괄호로 다시 나눈 조각 가운데 하나라도
# 기피 성분의 이름이나 동의어를 온전한 낱말로 포함하면 일치다. 낱말 일부만 겹치는 것은 일치가 아니다.
# 다른 원료의 이름에 낱말로 들어가는 경우는 성분마다 아래 제외 목록으로 뺀다.
AVOID_INGREDIENT_EXCLUSIONS: dict[str, tuple[str, ...]] = {
    "alcohol": (
        "cetyl alcohol", "cetearyl alcohol", "stearyl alcohol", "behenyl alcohol", "benzyl alcohol",
        "myristyl alcohol", "lauryl alcohol", "oleyl alcohol", "isostearyl alcohol", "arachidyl alcohol",
        "cetostearyl alcohol", "isocetyl alcohol", "lanolin alcohol", "phenethyl alcohol", "polyvinyl alcohol",
    ),
}
_NUMBER_NOTE = re.compile(r"\(\s*[\d\s/.,:;%#-]*\d[\d\s/.,:;%#-]*\)")   # (098/131), (13.2%)
_WORD_BREAK = re.compile(r"([^\W\d_])-\s+([^\W\d_])")                # Fra- Grance
_LOCANT_SPACE = re.compile(r"(\d),\s+(\d)")                          # 1, 2-Hexanediol
_PIECES = re.compile(r"[/\\()\[\]{}]")
_WORD_EDGE = ".,;:!?'\"`“”‘’•·<>()[]{}+†‡§^°#"   # 각주 표시(Fragrance+)도 낱말 끝에서 지운다
_ISOMER = re.compile(r"^(?:dl|d|l)-(?=[^\W\d_])")                     # D-Limonene, DL-Panthenol
_NEGATION = re.compile(r"^(?:no|non|not|without|free\s+(?:of|from))\b|\bfree\b", re.I)


def _fold(text: str) -> str:
    """대조용으로 접는다: 소문자, 별표 지움, 괄호 안의 번호 지움, 줄바꿈으로 끊긴 낱말 잇기."""
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = _WORD_BREAK.sub(r"\1\2", text.replace("*", " "))
    return _LOCANT_SPACE.sub(r"\1,\2", _NUMBER_NOTE.sub(" ", text))


def _words(text: str) -> tuple[str, ...]:
    return tuple(w for w in (_ISOMER.sub("", t.strip(_WORD_EDGE)) for t in text.split()) if w)


def _derived_names(name: str) -> set[str]:
    """라벨에 함께 적힌 다른 이름(식물의 학명과 일반명, 색소 번호)."""
    names = set()
    botanical = _BOTANICAL.fullmatch(name)
    if botanical:
        latin, common, part = botanical.groups()
        names.update(f"{plant} {part}" for plant in (latin, common))
    codes = _CI_CODE.findall(name)
    if codes:
        names.update(f"ci {code}" for code in codes)
        names.update(f"ci{code}" for code in codes)
        names.add(_CI_CODE.sub(" ", name))
    return names


@lru_cache(maxsize=512)
def _label_pieces(label: str) -> tuple[tuple[str, ...], ...]:
    """선언 이름마다 대조할 낱말 묶음: 선언 이름 전체, `/`·괄호로 나눈 조각, 함께 적힌 다른 이름."""
    pieces: set[tuple[str, ...]] = set()
    for declaration in ingredient_declarations(label):
        name = _CONCENTRATION.sub("", declaration.strip(" .*\t\r\n"))
        folded = _fold(name)
        if not folded.strip():
            continue
        candidates = {folded, *_PIECES.split(folded), *(_fold(n) for n in _derived_names(name))}
        for text in candidates:
            words = _words(text)
            if words and not _NEGATION.search(" ".join(words)):
                pieces.add(words)
    return tuple(pieces)


def _contains(words: tuple[str, ...], term: tuple[str, ...], exclusions: tuple[tuple[str, ...], ...]) -> bool:
    masked: list[str | None] = list(words)
    for phrase in exclusions:
        for i in range(len(masked) - len(phrase) + 1):
            if tuple(masked[i:i + len(phrase)]) == phrase:
                masked[i:i + len(phrase)] = [None] * len(phrase)
    n = len(term)
    return any(tuple(masked[i:i + n]) == term for i in range(len(masked) - n + 1))


@lru_cache(maxsize=256)
def _avoid_terms(name: str) -> tuple[tuple[tuple[str, ...], tuple[tuple[str, ...], ...]], ...]:
    """기피 성분 하나 → (동의어의 낱말 묶음, 그 이름의 제외 목록)."""
    out = []
    for term in ingredient_terms(name) | {normalize_text(name)}:
        words = _words(_fold(term))
        exclusions = tuple(_words(e) for e in AVOID_INGREDIENT_EXCLUSIONS.get(" ".join(words), ()))
        if words:
            out.append((words, exclusions))
    # 동의어 표의 낱말은 문장부호를 지운 꼴이라, 사용자가 적은 그대로의 꼴(1,2-Hexanediol)도 본다
    words = _words(_fold(name))
    if words:
        out.append((words, tuple(_words(e) for e in AVOID_INGREDIENT_EXCLUSIONS.get(" ".join(words), ()))))
    return tuple(dict.fromkeys(out))


def find_avoided_ingredients(avoid: Iterable[str], label: str) -> list[str]:
    """라벨(전성분 글)에 들어 있는 기피 성분을 돌려준다. 순서와 글자는 avoid 그대로."""
    pieces = _label_pieces(label or "")
    return [name for name in avoid
            if any(_contains(words, term, exclusions) for term, exclusions in _avoid_terms(name) for words in pieces)]

# ---------------------------------------------------------------- 자료와 지시 분리

DATA_OPEN = "<<<자료 시작"
DATA_CLOSE = "<<<자료 끝>>>"
_MARKER_RE = re.compile(r"<{3,}|>{3,}")


def wrap_data(label: str, text: str) -> str:
    """사용자 문장, 후기, 안내문을 구분 표시 안에 넣는다. 원문 속 구분 표시는 지운다."""
    clean = _MARKER_RE.sub(" ", text or "")
    return f"{DATA_OPEN}: {label}>>>\n{clean}\n{DATA_CLOSE}"
