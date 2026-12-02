"""소비자 쪽 작업의 규칙 대체. 기준: docs/06 3절. `ai/fallback.py` 끝에서 import 해 등록한다.

- extract_criteria: 낱말 사전으로 제형, 기피 성분, 보유 제품을 뽑는다. T-12(규칙만으로 통과)를 위해
  굿즈·샘플 혜택 선호(benefit_pref)도 낱말로 뽑는다.
- next_question: 비어 있는 기준을 정해진 순서로 묻는다.
- twin_test: 코드 판정에 붙여 온 고정 문장을 그대로 쓴다.
- write_pick_reasons: 일치·충돌 기준 이름을 나열한다.
- write_twin_report: 짐작의 기준 이름과 값을 고정 문장 틀에 넣는다.
"""

from __future__ import annotations

from ai.fallback import rule
from ai.guards import split_sentences
from ai.tasks.extract_criteria import (
    CriterionProposal,
    CriterionUpdate,
    ExtractCriteriaInput,
    ExtractCriteriaOutput,
)
from ai.tasks.next_question import NextQuestionInput, NextQuestionOutput
from ai.tasks.twin_test import TwinTestInput, TwinTestOutput, DimensionOutput
from ai.tasks.write_pick_reasons import PickReasonItem, WritePickReasonsInput, WritePickReasonsOutput

# ---------------------------------------------------------------- extract_criteria

_TEXTURE_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("light", ("가벼운", "가볍", "산뜻", "묽은", "lightweight", "light texture", "light ")),
    ("moist", ("촉촉", "수분감", "moist", "hydrating", "dewy")),
    ("rich", ("꾸덕", "리치", "되직", "rich", "thick")),
)
_AVOID_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Fragrance", ("향료", "향이 강한", "향이 싫", "향은 싫", "향 싫", "무향", "fragrance", "parfum", "perfume", "unscented", "scent-free")),
    ("Alcohol", ("알코올", "알콜", "alcohol")),
)
# 긴 낱말을 먼저 본다("선크림" 안에 "크림"이 있다)
_CATEGORY_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("SUNSCREEN", ("선크림", "선스틱", "선블록", "자외선 차단", "sunscreen", "sunblock", "spf")),
    ("EYE_CARE", ("아이크림", "눈가 크림", "eye cream")),
    ("MOISTURIZER", ("수분크림", "보습크림", "크림", "moisturizer", "moisturiser", "cream")),
    ("TREATMENT", ("트리트먼트", "treatment")),
    ("MASK", ("마스크팩", "페이스 마스크", "face mask", "sheet mask")),
    ("SERUM", ("세럼", "앰플", "에센스", "serum", "ampoule", "essence")),
    ("TONER", ("토너", "toner")),
    ("CLEANSER", ("클렌저", "클렌징", "폼클렌징", "cleanser")),
)
_OWNED_WORDS = (
    "남았", "남아", "이미 있", "이미 쓰", "집에", "쓰고 있", "갖고 있", "가지고 있", "있어서",
    "already have", "already own", "still have", "left over", "leftover", "i have one", "at home",
)
_BENEFIT_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("COLLAB_GIFT", ("파우치", "굿즈", "캐릭터", "콜라보", "pouch", "goods", "merch", "collab")),
    ("SAMPLE_CHOICE", ("샘플", "체험", "sample", "trial size", "tester")),
)
_SINGLE_VALUE_KEYS = ("texture", "benefit_pref")


def _first(text: str, table: tuple[tuple[str, tuple[str, ...]], ...]) -> str | None:
    for value, words in table:
        if any(w in text for w in words):
            return value
    return None


def _category_in(sentence: str) -> str | None:
    text = sentence.casefold()
    # "선크림"을 지운 뒤에 "크림"을 본다
    for value, words in _CATEGORY_WORDS:
        if any(w in text for w in words):
            return value
        if value == "SUNSCREEN":
            for w in words:
                text = text.replace(w, " ")
    return None


@rule
def extract_criteria(inp: ExtractCriteriaInput) -> ExtractCriteriaOutput:
    proposals: list[CriterionProposal] = []
    updates: list[CriterionUpdate] = []
    existing = list(inp.existing)
    seen: set[tuple[str, str]] = set()

    def offer(key: str, value, span: str, *, required: bool = False) -> None:
        marker = (key, str(value))
        if marker in seen:
            return
        seen.add(marker)
        same_key = [c for c in existing if c.key == key and c.condition is None]
        if key == "owned_category":
            for c in same_key:
                current = c.value if isinstance(c.value, list) else [c.value] if c.value else []
                if value in current:
                    return  # 이미 아는 보유 제품
                updates.append(CriterionUpdate(criterion_id=c.id, new_value=[*current, value], source_span=span))
                return
            proposals.append(CriterionProposal(key=key, value=[value], source_span=span))
            return
        if any(str(c.value).casefold() == str(value).casefold() for c in same_key):
            return  # 이미 같은 값
        if key in _SINGLE_VALUE_KEYS and same_key:
            updates.append(CriterionUpdate(criterion_id=same_key[0].id, new_value=value, source_span=span))
            return
        proposals.append(CriterionProposal(key=key, value=value, required=required, source_span=span))

    for sentence in split_sentences(inp.text):
        low = sentence.casefold()
        texture = _first(low, _TEXTURE_WORDS)
        if texture:
            offer("texture", texture, sentence)
        avoid = _first(low, _AVOID_WORDS)
        if avoid:
            offer("avoid_ingredient", avoid, sentence, required=True)
        if any(w in low for w in _OWNED_WORDS):
            category = _category_in(sentence)
            if category:
                offer("owned_category", category, sentence)
        benefit = _first(low, _BENEFIT_WORDS)
        if benefit:
            offer("benefit_pref", benefit, sentence)
    return ExtractCriteriaOutput(proposals=proposals, updates=updates)


# ---------------------------------------------------------------- next_question

QUESTION_ORDER: tuple[str, ...] = (
    "skin_type", "texture", "avoid_ingredient", "layering_frequency", "budget_usd", "benefit_pref", "owned_category",
)
_QUESTIONS = {
    "skin_type": ("피부 타입이 어느 쪽에 가까워요? 건성, 지성, 복합성, 중성 중에서 골라 주세요.",
                  "Which is closest to your skin type: dry, oily, combination, or normal?"),
    "texture": ("가벼운 제형과 촉촉한 제형 중 어느 쪽이 좋아요?", "Do you prefer a light or a moist texture?"),
    "avoid_ingredient": ("피하고 싶은 성분이 있어요?", "Is there an ingredient you want to avoid?"),
    "layering_frequency": ("아침에 여러 기초 제품을 자주 겹쳐 바르세요?", "How often do you layer skincare before sunscreen?"),
    "budget_usd": ("한 제품에 쓰고 싶은 금액이 정해져 있어요?", "Do you have a budget per product?"),
    "benefit_pref": ("할인, 증정품, 샘플 중 어떤 혜택이 반가워요?", "Which benefit do you like most: a discount, a gift, or a sample?"),
    "owned_category": ("지금 쓰고 있는 화장품을 알려 주세요.", "Which products are you using now?"),
}


@rule
def next_question(inp: NextQuestionInput) -> NextQuestionOutput:
    known = set(inp.known_keys)
    for key in QUESTION_ORDER:
        if key not in known:
            ko, en = _QUESTIONS[key]
            return NextQuestionOutput(question=ko if inp.lang == "ko" else en, target_key=key)
    return NextQuestionOutput(question=None, target_key=None)


# ---------------------------------------------------------------- twin_test


@rule
def twin_test(inp: TwinTestInput) -> TwinTestOutput:
    return TwinTestOutput(
        dimensions=[
            DimensionOutput(key=d.key, summary=d.default_summary, evidence=d.default_evidence) for d in inp.dimensions
        ],
        regret_risks=list(inp.default_regret_risks),
        suggestion=None,
    )


# ---------------------------------------------------------------- write_pick_reasons


def _ga(word: str) -> str:
    """받침에 맞춰 이/가를 붙인다."""
    last = word.rstrip(" )")[-1:]
    final = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return f"{word}{"이" if final else "가"}"


@rule
def write_pick_reasons(inp: WritePickReasonsInput) -> WritePickReasonsOutput:
    items = []
    for item in inp.items:
        if inp.lang == "en":
            reasons = [f"Matches your preferences: {label}." for label in item.matched_labels[:3]]
            if item.promotion_label:
                reasons.append(f"Current offer: {item.promotion_label}.")
            items.append(PickReasonItem(
                product_id=item.product_id,
                reasons=(reasons or ["We haven't found a match with your preferences yet."])[:3],
                expected_downsides=[f"Something to consider: {label}." for label in item.conflict_labels[:3]],
            ))
            continue
        reasons = [f"{_ga(label)} 맞아요." for label in item.matched_labels[:3]]
        if item.promotion_label:
            reasons.append(f"진행 중인 혜택: {item.promotion_label}")
        if not reasons:
            reasons = ["Twin 기준과 맞는 점을 아직 찾지 못했어요."]
        downsides = [f"{_ga(label)} 걸려요." for label in item.conflict_labels[:3]]
        items.append(PickReasonItem(product_id=item.product_id, reasons=reasons[:3], expected_downsides=downsides))
    return WritePickReasonsOutput(items=items)


# ---------------------------------------------------------------- write_twin_report (M7)

from ai.tasks.write_twin_report import ReportText, WriteTwinReportInput, WriteTwinReportOutput  # noqa: E402


def _report_text(key: str, label: str, ko: bool) -> str:
    if key == "avoid_ingredient":
        return (f"{_josa(label, '이', '가')} 없는 제품을 고르시는 편 같아요." if ko
                else f"You seem to pick products without {label}.")
    if key == "prefer_ingredient":
        # 성분 이름은 영문 표기가 많아 조사를 붙이지 않는다
        return (f"{label} 성분이 든 제품을 고르시는 편 같아요." if ko
                else f"You seem to pick products with {label}.")
    return f"{_josa(label, '을', '를')} 고르시는 편 같아요." if ko else f"You seem to pick: {label}."


@rule
def write_twin_report(inp: WriteTwinReportInput) -> WriteTwinReportOutput:
    """기준 이름과 값을 고정 문장 틀에 넣는다. 숫자는 쓰지 않는다."""
    ko = inp.lang == "ko"
    texts = [ReportText(key=f.key, text=_report_text(f.criterion_key, f.label, ko)) for f in inp.findings]
    if not inp.findings:
        summary = ("고르신 제품들의 표기가 서로 달라 공통점을 찾지 못했어요. 아래에서 직접 골라 주세요." if ko
                   else "The products you picked have no label in common. Please choose below.")
    elif len(inp.product_names) > 1:
        summary = ("고르신 제품들의 표기에서 공통점을 찾았어요. 맞는지 알려 주세요." if ko
                   else "We found what the products you picked have in common. Please tell us if it is right.")
    else:
        summary = ("고르신 제품의 표기에서 짐작한 내용이에요. 맞는지 알려 주세요." if ko
                   else "This is our guess from the product you picked. Please tell us if it is right.")
    return WriteTwinReportOutput(summary=summary, texts=texts)


# ---------------------------------------------------------------- match_reviews (M4)

from ai.tasks.match_reviews import (  # noqa: E402
    MatchReviewsInput,
    MatchReviewsOutput,
    ReviewMatch,
    allowed_keys,
    pick_key_sentence,
)


@rule
def match_reviews(inp: MatchReviewsInput) -> MatchReviewsOutput:
    """reviewer_attrs 겹침 수(내 루틴과 같이 쓴 것 포함)로 정렬하고, 핵심 문장은 낱말이 든 첫 문장."""
    ranked = []
    for order, c in enumerate(inp.candidates):
        matched, unmatched = allowed_keys(c)
        ranked.append((-len(matched), len(unmatched), order, c))
    matches = []
    for _, _, _, c in sorted(ranked, key=lambda r: r[:3]):
        matched, _ = allowed_keys(c)
        keys = [k for k in c.code_matched_keys] + (["routine"] if "routine" in matched else [])
        quote = pick_key_sentence(c.text, c.routine_texts, list(c.code_matched_keys))
        matches.append(ReviewMatch(review_id=c.review_id, matched_keys=keys,
                                   unmatched_keys=list(c.code_unmatched_keys), key_quote=quote))
    return MatchReviewsOutput(matches=matches)


# ---------------------------------------------------------------- twin_chat (M4)

from ai.tasks.twin_chat import TwinChatInput, TwinChatOutput  # noqa: E402


def _josa(word: str, with_final: str, without_final: str) -> str:
    last = word.rstrip(" )")[-1:]
    final = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return f"{word}{with_final if final else without_final}"


def _ro(word: str) -> str:
    """받침에 맞춰 으로/로를 붙인다(ㄹ 받침은 로)."""
    last = word.rstrip(" )")[-1:]
    final = (ord(last) - 0xAC00) % 28 if "가" <= last <= "힣" else 0
    return f"{word}{'으로' if final not in (0, 8) else '로'}"


@rule
def twin_chat(inp: TwinChatInput) -> TwinChatOutput:
    """도구가 돌려준 값으로 고정 문장 틀을 채운다. 숫자는 코드 문장(calc_offer)만 쓴다."""
    ko = inp.lang == "ko"
    parts: list[str] = []
    if inp.recommended:
        # 추천은 코드가 낸 순위(응답의 recommendation)를 화면이 표로 보여 준다. 답 글에는 숫자를 쓰지 않는다
        parts.append("내 Twin 기준으로 골라 봤어요. 아래에서 확인해 보세요." if ko
                     else "I picked products for your Twin. Please check them below.")
    name = inp.product_name
    if name and inp.label_checked:
        if inp.avoided:
            words = ", ".join(inp.avoided)
            parts.append(f"{name}에는 피하는 성분인 {_josa(words, '이', '가')} 들어 있어요." if ko
                         else f"{name} lists an ingredient you avoid: {words}.")
        else:
            parts.append(f"{name} 전성분에서 피하는 성분을 찾지 못했어요." if ko
                         else f"I did not find an ingredient you avoid on the {name} label.")
    if name:
        lacking = [p for p in inp.partner_names if p not in inp.direct_partner_names]
        if lacking:
            words = ", ".join(lacking)
            parts.append(f"{_josa(name, '과', '와')} {_josa(words, '을', '를')} 같이 쓴 후기는 아직 없어요." if ko
                         else f"There are no reviews yet from people who used {name} with {words}.")
        elif inp.direct_partner_names:
            words = ", ".join(inp.direct_partner_names)
            parts.append(f"{_josa(words, '과', '와')} 같이 쓴 후기가 있어요." if ko
                         else f"Some reviewers used it with {words}.")
        if inp.review_ids:
            parts.append("나와 조건이 비슷한 사람의 후기를 아래에 골라 뒀어요." if ko
                         else "I picked reviews from people like you below.")
        elif not lacking:
            parts.append("조건이 비슷한 후기는 아직 찾지 못했어요." if ko else "I could not find similar reviews yet.")
    if inp.offer_text:
        parts.append(inp.offer_text)
    for label in inp.change_labels:
        parts.append(f"{_ro(label)} 기준을 고치자고 제안해 뒀어요. 내 Twin에서 확인해 주세요." if ko
                     else f"I suggested updating your criteria: {label}. Please confirm it in My Twin.")
    for label in inp.proposal_labels:
        parts.append(f"새 기준 {_josa(label, '을', '를')} 제안해 뒀어요. 내 Twin에서 확인해 주세요." if ko
                     else f"I suggested a new criterion: {label}. Please confirm it in My Twin.")
    follow = None
    if not name and not inp.recommended:
        if not parts:
            parts.append("상품 화면에서 물어보면 그 상품의 후기와 라벨을 같이 볼게요." if ko
                         else "Ask me from a product page and I will check its reviews and label.")
        follow = "어떤 상품이 궁금해요?" if ko else "Which product are you curious about?"
    return TwinChatOutput(reply=" ".join(parts), follow_up_question=follow,
                          evidence_review_ids=list(inp.review_ids[:2]))
