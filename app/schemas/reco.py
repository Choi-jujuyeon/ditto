"""Twin Test 와 Twin Pick(추천, 피드백)의 요청과 응답. 기준: docs/04 8절, 9절, docs/03 4-3절."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from schemas.common import (
    AiMeta,
    ApiModel,
    ClassifiedBy,
    DataLabel,
    ProductCategory,
    SignalCategory,
    SignalKind,
)
from schemas.twin import Criterion, CriterionChange
from schemas.user import ProductBrief, Promotion

TestKind = Literal["PRODUCT", "COMBINATION", "ROUTINE", "SET", "PROMOTION"]
FitLevel = Literal["HIGH", "MEDIUM", "LOW", "CHECK"]
EvidenceLevel = Literal["DIRECT_COMBO", "SIMILAR_COMBO", "PRODUCT_REVIEW", "OFFICIAL_INFO", "AI_INFERENCE", "NONE"]
DimensionKey = Literal["PRODUCT_FIT", "COMBO_FIT", "LIFESTYLE_FIT", "OVERLAP", "BENEFIT", "REGRET_RISK"]
Suggestion = Literal["BUY", "BUY_SINGLE_INSTEAD", "LOOK_FOR_OTHERS", "HOLD"]


class Evidence(ApiModel):
    level: EvidenceLevel
    review_id: str | None = None
    quote: str | None = None
    quote_translated: str | None = None
    quote_verified: bool
    note: str | None = None


# ---------------------------------------------------------------- Twin Test (docs/03 4-3절)


class TwinTestDimension(ApiModel):
    key: DimensionKey
    level: FitLevel
    matched: int | None = None
    conflicts: int | None = None
    summary: str
    evidence: list[Evidence] = Field(default_factory=list)
    no_direct_review: bool | None = None


class TwinTestResult(ApiModel):
    dimensions: list[TwinTestDimension]
    regret_risks: list[str]
    suggestion: Suggestion
    alternatives: list[str]


class TwinTestRequest(ApiModel):
    kind: TestKind
    product_id: str = Field(min_length=1, max_length=64)
    with_product_ids: list[str] | None = Field(default=None, max_length=10)  # 비우면 COMBINATION·ROUTINE 은 내 루틴
    promotion_id: str | None = Field(default=None, max_length=64)
    question: str | None = Field(default=None, max_length=500)


class TwinTestOut(ApiModel):
    id: str
    kind: TestKind
    product: ProductBrief
    result: TwinTestResult
    ai: AiMeta
    created_at: datetime | None = None


class TwinTestList(ApiModel):
    items: list[TwinTestOut]


# ---------------------------------------------------------------- 맞춤 후기 (docs/04 7절의 MatchedReview. PickItem.topReviews 에 쓴다)


class ReviewTag(ApiModel):
    key: str
    label: str


class KeyQuote(ApiModel):
    text: str
    verified: bool


class UsedWith(ApiModel):
    category: ProductCategory
    text: str
    is_in_my_routine: bool


class MatchedReview(ApiModel):
    review_id: str
    lang: Literal["ko", "en", "und"]
    original_text: str
    translated_text: str | None = None
    rating: int | None = None
    matched: list[ReviewTag]
    unmatched: list[ReviewTag]
    key_quote: KeyQuote
    used_with: list[UsedWith]
    source: str
    data_label: DataLabel


# ---------------------------------------------------------------- Twin Pick (docs/04 9절)


class PickFit(ApiModel):
    product: FitLevel
    routine: FitLevel
    benefit: FitLevel


class PickCounts(ApiModel):
    matched: int
    conflicts: int
    total: int


class PickItem(ApiModel):
    rank: int
    product: ProductBrief
    fit: PickFit
    counts: PickCounts
    evidence_level: EvidenceLevel
    reasons: list[str]
    expected_downsides: list[str]
    top_reviews: list[MatchedReview]
    promotion: Promotion | None = None


class Excluded(ApiModel):
    product_id: str
    reason: str


class UseContextIn(ApiModel):
    """쓰는 상황. 비우면 질문 글의 낱말, 상품 종류의 기본값(선크림은 아침) 순서로 정한다(docs/06 12절)."""

    time_of_day: Literal["AM", "PM"] | None = None
    season: Literal["summer", "winter"] | None = None
    # 이번 한 번의 예산(달러). 비우면 질문 글의 통화 표시가 붙은 수. Twin 의 기준은 바꾸지 않는다
    budget_usd: float | None = Field(default=None, gt=0, le=10000)


class RecommendationRequest(ApiModel):
    category: ProductCategory
    question: str | None = Field(default=None, max_length=500)
    limit: int = Field(default=5, ge=1, le=5)
    context: UseContextIn | None = None


ContextSource = Literal["REQUEST", "QUESTION", "CATEGORY"]


class TimeOfDayContext(ApiModel):
    value: Literal["AM", "PM"]
    source: ContextSource


class SeasonContext(ApiModel):
    value: Literal["summer", "winter"]
    source: Literal["REQUEST", "QUESTION"]


class BudgetContext(ApiModel):
    value: float
    source: Literal["REQUEST", "QUESTION"]


class PickContext(ApiModel):
    """적용한 상황과 그 출처."""

    time_of_day: TimeOfDayContext | None = None
    season: SeasonContext | None = None
    budget_usd: BudgetContext | None = None


class ConditionalNote(ApiModel):
    criterion_id: str
    label: str
    reason: str


class ConditionalResult(ApiModel):
    """조건이 붙은 기준을 어떻게 다뤘는지. applied 는 점수에 넣음, skipped 는 넣지 않음, unknown 은 중립."""

    applied: list[ConditionalNote]
    skipped: list[ConditionalNote]
    unknown: list[ConditionalNote]


class ContextOption(ApiModel):
    value: str
    label: str


class ContextQuestion(ApiModel):
    slot: Literal["time_of_day", "season"]
    text: str
    options: list[ContextOption]


class RecommendationOut(ApiModel):
    id: str
    items: list[PickItem]
    hold_suggested: bool
    hold_reason: str | None = None
    excluded: list[Excluded]
    context: PickContext
    conditional: ConditionalResult
    context_question: ContextQuestion | None = None
    ai: AiMeta


class FeedbackRequest(ApiModel):
    product_id: str = Field(min_length=1, max_length=64)
    action: Literal["APPROVE", "REJECT", "HOLD"]
    reason_text: str | None = Field(default=None, max_length=2000)


class SignalBrief(ApiModel):
    id: str
    kind: SignalKind
    category: SignalCategory
    classified_by: ClassifiedBy


class FeedbackOut(ApiModel):
    # 사유 없는 APPROVE 는 분류하지 않은 ACCEPT 신호(category=OTHER, classifiedBy=RULE).
    # 사유 없는 REJECT·HOLD 는 분류할 글이 없어 저장하지 않고 null 이다
    signal: SignalBrief | None = None
    proposed_criteria: list[Criterion]
    changed_criteria: list[CriterionChange]
    follow_up_question: str | None = None
    ai: AiMeta
