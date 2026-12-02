"""사용자 문장에서 Twin 기준 뽑기. 기준: docs/06 3절 `extract_criteria`.

출력: { proposals: {key, value, condition?, required, sourceSpan}[], updates: {criterionId, newValue, sourceSpan}[] }

- sourceSpan 은 입력 문장의 일부를 그대로 옮긴 것이어야 한다(코드가 원문 대조).
- updates 의 criterionId 는 입력의 기존 기준 ID 여야 한다(ID 확인).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ai.guards import keep_known_ids, quote_in_source, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "extract_criteria"

CriterionKey = Literal[
    "skin_type", "skin_concern", "sensitivity", "texture", "scent", "finish", "avoid_ingredient",
    "prefer_ingredient", "brand", "budget_usd", "price_sensitivity", "size_pref", "benefit_pref",
    "routine_style", "layering_frequency", "owned_category", "other",
]
CriterionValue = str | float | bool | list[str]


class ExistingCriterion(TaskModel):
    id: str
    key: CriterionKey
    value: CriterionValue | None = None
    condition: str | None = None


class ExtractCriteriaInput(TaskModel):
    text: str = Field(min_length=1, max_length=2000)
    lang: Literal["ko", "en"] | None = None
    # 어디서 나온 문장인지: BOOTSTRAP, FEEDBACK, VALIDATION, CHAT
    context: Literal["BOOTSTRAP", "FEEDBACK", "VALIDATION", "CHAT"] = "FEEDBACK"
    existing: list[ExistingCriterion] = Field(default_factory=list)
    # 피드백을 남긴 상품의 카테고리와 (세트면) 구성품 카테고리
    product_category: str | None = None
    set_item_categories: list[str] = Field(default_factory=list)


class CriterionProposal(TaskModel):
    key: CriterionKey
    value: CriterionValue
    condition: str | None = None
    required: bool = False
    source_span: str


class CriterionUpdate(TaskModel):
    criterion_id: str
    new_value: CriterionValue
    source_span: str


class ExtractCriteriaOutput(TaskModel):
    proposals: list[CriterionProposal] = Field(default_factory=list)
    updates: list[CriterionUpdate] = Field(default_factory=list)


def build_messages(inp: ExtractCriteriaInput) -> list[dict[str, str]]:
    existing = [c.model_dump(by_alias=True) for c in inp.existing]
    header = (
        f"문장이 나온 곳: {inp.context}\n"
        f"상품 카테고리: {inp.product_category or '없음'}\n"
        f"세트 구성품 카테고리: {', '.join(inp.set_item_categories) or '없음'}\n"
        f"기존 기준(JSON): {existing}"
    )
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": header + "\n\n" + wrap_data("사용자 문장", inp.text)},
    ]


# ---------------------------------------------------------------- 값의 낱말(어휘)
# 추천(services/fit)과 출시 시뮬레이션은 이 낱말로 상품 표기와 대조한다. 기준: docs/03 5절의 시드 분포와
# 상품 표기(products.json), services/twin.py 의 값 이름표.
VOCAB: dict[str, tuple[str, ...]] = {
    "skin_type": ("dry", "oily", "combination", "normal"),
    "texture": ("light", "moist", "rich", "gel", "gel_cream", "light_cream", "milky", "watery"),
    "scent": ("none", "floral", "herbal"),
    "finish": ("natural", "dewy", "matte"),
}
# 어휘 밖의 값을 옮기는 낱말(앞의 것부터 본다). 부정 표현은 따로 적은 것만 옮긴다.
_SYNONYMS: dict[str, tuple[tuple[tuple[str, ...], str], ...]] = {
    "skin_type": (
        (("복합", "combination", "combo"), "combination"),
        (("건성", "건조한 피부", "dry"), "dry"),
        (("지성", "oily"), "oily"),
        (("중성", "normal"), "normal"),
    ),
    "texture": (
        (("젤 크림", "젤크림", "gel cream", "gel-cream"), "gel_cream"),
        (("가벼운 크림", "light cream"), "light_cream"),
        (("젤", "gel"), "gel"),
        (("워터리", "watery"), "watery"),
        (("로션", "milky", "lotion"), "milky"),
        (("꾸덕", "리치", "진한", "무거운", "무겁", "되직", "쫀쫀", "rich", "heavy", "thick", "dense", "buttery"), "rich"),
        (("촉촉", "보습감", "수분감", "moist", "hydrating"), "moist"),
        (("가벼", "가볍", "산뜻", "묽", "흡수가 빠", "빨리 흡수", "light", "lightweight", " thin ", "fast-absorbing",
          "absorbs quickly", "fresh"), "light"),
    ),
    "scent": (
        (("무향", "향 없", "향이 없", "향없", "향이 안", "무취", "unscented", "fragrance-free", "fragrance free",
          "scent-free", "no scent", "no fragrance", "without fragrance"), "none"),
        (("꽃", "플로럴", "장미", "floral", "flower", "rose"), "floral"),
        (("허브", "풀향", "풀 냄새", "숲", "herbal", "herb", "green"), "herbal"),
    ),
    "finish": (
        (("끈적이지 않", "끈적임 없", "끈적임이 없", "보송", "뽀송", "매트", "non-sticky", "not sticky", "matte",
          "powdery", "velvet"), "matte"),
        (("윤기", "윤광", "광채", "촉촉", "물광", "dewy", "glow", "radiant", "luminous"), "dewy"),
        (("자연스러", "세미", "natural", "satin", "semi"), "natural"),
    ),
}
_NEGATION = ("않", "싫", "말고", "없", "아닌", "not ", "no ", "non-", "without")


def vocab_value(key: str, value: str) -> str | None:
    """어휘 안의 낱말로 옮긴 값. 옮길 수 없으면 None."""
    raw = value.strip()
    low = raw.lower().replace("_", " ")
    padded = f" {low} "  # 앞뒤 공백이 붙은 낱말(" thin ")은 온전한 낱말로만 맞춘다("something" 안의 thin 은 아니다)
    allowed = VOCAB[key]
    if raw.lower() in allowed:
        return raw.lower()
    for words, target in _SYNONYMS.get(key, ()):
        for w in words:
            if w in padded:
                negated_phrase = any(n in w for n in _NEGATION)
                if negated_phrase or not any(n in low for n in _NEGATION):
                    return target
                return None  # "가볍지 않은" 같은 부정은 옮기지 않는다
    return None


def _vocab_proposal(p: CriterionProposal) -> CriterionProposal | None:
    """어휘가 정해진 키의 값을 어휘로 옮긴다. 옮길 수 없으면 other 키로 돌린다(사용자 말은 남긴다)."""
    if p.key not in VOCAB:
        return p
    values = p.value if isinstance(p.value, list) else [p.value]
    if not values or not all(isinstance(v, str) for v in values):
        return None
    mapped = [vocab_value(p.key, v) for v in values]
    if all(m is not None for m in mapped):
        value = mapped[0] if not isinstance(p.value, list) else list(dict.fromkeys(mapped))
        return p.model_copy(update={"value": value})
    text = ", ".join(str(v) for v in values).strip()
    if not text:
        return None
    return p.model_copy(update={"key": "other", "value": text})


def _vocab_update(u: CriterionUpdate, existing: dict[str, ExistingCriterion]) -> CriterionUpdate | None:
    """어휘가 정해진 기준의 새 값을 어휘로 옮긴다. 옮길 수 없으면 버린다."""
    c = existing.get(u.criterion_id)
    if c is None or c.key not in VOCAB:
        return u
    if not isinstance(u.new_value, str):
        return None
    mapped = vocab_value(c.key, u.new_value)
    return u.model_copy(update={"new_value": mapped}) if mapped is not None else None


def check_output(inp: ExtractCriteriaInput, out: ExtractCriteriaOutput, trace=None) -> ExtractCriteriaOutput:
    """sourceSpan 원문 대조, criterionId 확인, 어휘가 정해진 키의 값 정리."""
    proposals = [p for p in out.proposals if quote_in_source(p.source_span, inp.text)]
    span_ok = [u for u in out.updates if quote_in_source(u.source_span, inp.text)]
    updates, dropped_ids = keep_known_ids(span_ok, lambda u: u.criterion_id, [c.id for c in inp.existing])
    if trace is not None:
        total = len(out.proposals) + len(out.updates)
        dropped = total - len(proposals) - len(updates)
        trace.guard("source_span_check", dropped=dropped, total=total)

    existing = {c.id: c for c in inp.existing}
    vocab_total = sum(1 for p in proposals if p.key in VOCAB) + sum(
        1 for u in updates if (existing.get(u.criterion_id) and existing[u.criterion_id].key in VOCAB))
    vocab_proposals = [x for x in (_vocab_proposal(p) for p in proposals) if x is not None]
    vocab_updates = [x for x in (_vocab_update(u, existing) for u in updates) if x is not None]
    if trace is not None and vocab_total:
        moved = sum(1 for p in vocab_proposals if p.key == "other") - sum(1 for p in proposals if p.key == "other")
        dropped = (len(proposals) - len(vocab_proposals)) + (len(updates) - len(vocab_updates))
        trace.guard("vocab_check", dropped=dropped + max(moved, 0), total=vocab_total)
    return ExtractCriteriaOutput(proposals=vocab_proposals, updates=vocab_updates)
