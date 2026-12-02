"""출시 시뮬레이션, 트렌드, 우리 브랜드를 고른 비율. 기준: docs/05 2절·10절, docs/03 3-9절·4-4절.

관리자 응답에는 사용자의 이메일, 이름, ID를 넣지 않는다. 다른 브랜드의 이름도 내보내지 않는다.
모든 수는 코드가 센다. 모델은 `plan.note`와 `proposal.explanation`만 쓰고, 그 안에 숫자를 쓰지 않는다.
"""

from typing import Literal

from pydantic import Field, model_validator

from schemas.admin import AdminBrief, SegmentFilter
from schemas.common import AiMeta, AiMode, ApiModel, DataLabel, PlainModel, ProductCategory, SignalCategory
from schemas.launch_survey import LaunchSurvey
from schemas.mission import DecisionAction
from schemas.reco import FitLevel
from schemas.twin import CriterionKey, TraceStep

LaunchTestStatus = Literal["WAITING_PLAN", "WAITING_PROPOSAL", "WAITING_CONFIRM", "CONFIRMED"]
LaunchStage = Literal["PLAN", "PROPOSAL", "CONFIRM"]
ChangeField = Literal["fullIngredients", "keyIngredients", "texture", "finish", "scent"]
ChangeOp = Literal["REMOVE", "ADD", "SET"]
LabelStatus = Literal["FULL", "KEY_ONLY"]   # 전성분 표기가 없으면 KEY_ONLY(주요 성분만 있음)


class AdminMe(AdminBrief):
    """GET /admin/me. brand 는 이 관리자가 맡은 브랜드 이름(OWN_BRAND)."""

    brand: str


# ---------------------------------------------------------------- 4-4. 값의 구조


class ProductConcept(ApiModel):
    """신제품 콘셉트. 낱말은 products 와 같다."""

    name: str = Field(min_length=1, max_length=200)
    category: ProductCategory
    texture: str | None = Field(default=None, max_length=50)
    finish: str | None = Field(default=None, max_length=50)
    scent: str | None = Field(default=None, max_length=50)
    full_ingredients: str | None = Field(default=None, max_length=5000)
    key_ingredients: list[str] | None = Field(default=None, max_length=30)
    price_usd: float | None = Field(default=None, ge=0, le=10000)
    volume_ml: int | None = Field(default=None, ge=0, le=100000)

    @property
    def has_price(self) -> bool:
        """A zero price on a legacy concept represents an undecided selling price."""
        return self.price_usd is not None and self.price_usd > 0


class TrendItem(ApiModel):
    key: CriterionKey
    value: str
    count: int
    selected: bool


class LaunchPlan(ApiModel):
    segment: SegmentFilter
    trend_items: list[TrendItem]
    note: str | None = None
    eligible_survey_twins: int | None = Field(default=None, ge=0)
    survey_panel_only: bool = False
    sample_fallback: bool = False  # 패널 전용을 요청했지만 동의한 실제 Twin 이 5명 미만이라 샘플을 포함해 평가함
    fit_twins: "TwinCounts | None" = None  # 적합도 평가 대상의 실제·샘플 수. 옛 기록에는 없다


class TwinCounts(ApiModel):
    real: int
    sample: int


class Verdict(ApiModel):
    level: FitLevel
    count: int
    share: float


class LaunchReason(ApiModel):
    key: CriterionKey
    value: str
    count: int
    ingredient: bool


class SkinTypeRow(ApiModel):
    skin_type: str
    evaluated: int
    low: int


class LaunchResult(ApiModel):
    evaluated: int
    twins: TwinCounts
    label_status: LabelStatus
    ingredient_unknown: int   # 전성분 표기가 없어 기피 성분을 확인하지 못한 사람 수
    verdicts: list[Verdict]
    reasons: list[LaunchReason]
    by_skin_type: list[SkinTypeRow]

    @model_validator(mode="before")
    @classmethod
    def _stored_before_label_status(cls, data):
        """M9-C 전에 저장한 결과에는 두 칸이 없다. 그때는 전성분처럼 대조했으므로 FULL, 0 으로 읽는다."""
        if isinstance(data, dict):
            data = dict(data)
            if "labelStatus" not in data and "label_status" not in data:
                data["labelStatus"] = "FULL"
            if "ingredientUnknown" not in data and "ingredient_unknown" not in data:
                data["ingredientUnknown"] = 0
        return data


class ChangeBecause(ApiModel):
    key: CriterionKey
    value: str
    count: int


class ConceptChange(ApiModel):
    id: str = Field(min_length=1, max_length=200)
    field: ChangeField
    op: ChangeOp
    value: str = Field(min_length=1, max_length=500)
    because: ChangeBecause


class LaunchProposal(ApiModel):
    round: int
    explanation: str
    changes: list[ConceptChange]


class ReasonCount(ApiModel):
    key: CriterionKey
    value: str
    count: int


class LaunchComparison(ApiModel):
    """원안과 수정안을 같은 사람들로 비교한 것. 수는 코드가 센다. explanation 만 explain_launch_change 가 쓴다.

    explanationMode 는 docs/03 4-4절에 없다. 설명에 "AI 작성"과 "규칙으로 처리"를 붙이려고 더했다.
    """

    compared: int
    evaluated_before: int | None = None
    improved: int
    unchanged: int
    worsened: int
    unknown: int
    low_before: int
    low_after: int
    resolved: list[ReasonCount]
    remaining: list[ReasonCount]
    introduced: list[ReasonCount]
    explanation: str
    explanation_mode: AiMode = "FALLBACK_RULE"


class LaunchDecisionEntry(ApiModel):
    stage: LaunchStage
    action: DecisionAction
    note: str | None = None
    at: str


class LaunchTest(ApiModel):
    id: str
    title: str
    concept: ProductConcept
    plan: LaunchPlan
    status: LaunchTestStatus
    result: LaunchResult | None = None
    proposal: LaunchProposal | None = None
    revised_concept: ProductConcept | None = None
    revised_result: LaunchResult | None = None
    comparison: LaunchComparison | None = None
    survey: LaunchSurvey | None = None
    revised_survey: LaunchSurvey | None = None
    decisions: list[LaunchDecisionEntry]
    allowed_actions: list[DecisionAction]
    ai: AiMeta
    data_label: DataLabel
    created_at: str


class CreateLaunchTestRequest(PlainModel):
    """별칭이 있는 본문 모델은 경고가 나서(schemas/common.py의 PlainModel) 필드 이름을 JSON 이름 그대로 쓴다."""

    concept: ProductConcept
    goalText: str | None = Field(default=None, max_length=2000)  # noqa: N815
    surveyPanelOnly: bool = False  # noqa: N815


class LaunchDecisionRequest(PlainModel):
    expectedVersion: int = Field(ge=0)  # noqa: N815
    stage: LaunchStage
    action: DecisionAction
    plan: LaunchPlan | None = None              # PLAN 을 REVISE 할 때
    changes: list[ConceptChange] | None = None  # PROPOSAL 을 REVISE 할 때
    note: str | None = Field(default=None, max_length=2000)  # REJECT 는 필수


class LaunchTestListItem(ApiModel):
    id: str
    title: str
    status: LaunchTestStatus
    created_at: str
    evaluated: int | None = None
    low_count: int | None = None
    revised_low_count: int | None = None


class LaunchTestList(ApiModel):
    items: list[LaunchTestListItem]


class LaunchTraceStage(ApiModel):
    stage: str
    steps: list[TraceStep]


class LaunchTrace(ApiModel):
    traces: list[LaunchTraceStage]


class LaunchPreviewRequest(PlainModel):
    concept: ProductConcept


# ---------------------------------------------------------------- 트렌드 (GET /trends)


class NameCount(ApiModel):
    name: str
    count: int


class ValueCount(ApiModel):
    value: str
    count: int


class HoldCount(ApiModel):
    category: SignalCategory
    count: int


class Trends(ApiModel):
    category: ProductCategory | None = None
    twins: TwinCounts
    prefer_ingredients: list[NameCount]
    avoid_ingredients: list[NameCount]
    texture: list[ValueCount]
    scent: list[ValueCount]
    finish: list[ValueCount]
    skin_type: list[ValueCount]
    hold_categories: list[HoldCount]
    data_labels: TwinCounts


# ---------------------------------------------------------------- 우리 브랜드를 고른 비율


class BrandChoice(ApiModel):
    brand: str
    category: ProductCategory | None = None
    weeks: int
    exposures: int
    picked_own: int
    picked_other: int
    no_pick: int
    own_share: float | None
    data_labels: TwinCounts


class LaunchWaiting(ApiModel):
    id: str
    title: str
    status: LaunchTestStatus
