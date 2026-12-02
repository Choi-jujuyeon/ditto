"""미션, 패널, 전략, 실험의 요청과 응답. 기준: docs/05-API-명세서-ADMIN.md 4, 5, 6절, docs/03 3-7·4-2절.

관리자 응답에는 사용자의 이메일, 이름, ID를 넣지 않는다. 실제 Twin은 가명(U-0001)으로만 가리킨다.
단계별 출력(`output`)의 형식은 docs/06 4-3절이고, 코드가 dict로 만든다.
"""

from typing import Any, Literal

from pydantic import Field

from schemas.admin import SegmentFilter
from schemas.common import AiMeta, ApiModel, PlainModel, PromotionType, SignalCategory
from schemas.market import ExperimentRecheck

MissionStatus = Literal["RUNNING", "WAITING_DECISION", "COMPLETED", "FAILED", "NEEDS_RECHECK"]
StepKey = Literal[
    "PLAN", "CONSUMER_INSIGHT", "MARKET_ANALYSIS", "PANEL_AND_CANDIDATES", "SIMULATION",
    "COST_AND_DIFFERENTIATION", "REVISION", "FINAL_EXPERIMENT", "ROLLOUT_FEEDBACK",
]
StepStatus = Literal["PENDING", "RUNNING", "WAITING_DECISION", "DONE", "SKIPPED", "STALE", "FAILED"]
DecisionAction = Literal["APPROVE", "REVISE", "REJECT", "ACK"]
PanelMemberKind = Literal["REAL_VALIDATED", "DEMO_PERSONA"]
ExperimentStatus = Literal["ACTIVE", "PAUSED", "NEEDS_RECHECK", "ENDED"]
EvidenceKind = Literal["SIGNALS", "COMPETITOR", "PANEL"]


# ---------------------------------------------------------------- 계획 (docs/03 4-2절)


class PanelFilters(SegmentFilter):
    """패널 조건: SegmentFilter & { types?: string[] }."""

    types: list[str] | None = None


class Assumptions(ApiModel):
    # 예상 수량 계산에 쓰는 가정 값. 화면에 "가정"으로 표시한다
    monthly_first_time_buyers: int = Field(default=3000, ge=0, le=10_000_000)


class PlanStep(ApiModel):
    step_no: int
    title: str
    tools: list[str]


class MissionPlan(ApiModel):
    objective: str
    segment: SegmentFilter
    records: list[str]
    competitor_ids: list[str]
    strategy_types: list[PromotionType]
    panel_filters: PanelFilters
    assumptions: Assumptions
    steps: list[PlanStep]


# ---------------------------------------------------------------- 패널 (docs/05 4절)


class Score(ApiModel):
    total: int
    match: int


class PanelMember(ApiModel):
    id: str
    kind: PanelMemberKind
    label: str
    type: str
    holdout: Score | None = None
    key_criteria: list[str]


class Panel(ApiModel):
    id: str
    name: str
    filters: PanelFilters
    size: int
    real_validated: int
    demo_persona: int
    members: list[PanelMember]


class PanelList(ApiModel):
    items: list[Panel]


class CreatePanelRequest(ApiModel):
    name: str = Field(min_length=1, max_length=200)
    filters: PanelFilters = Field(default_factory=PanelFilters)
    size: int = Field(default=12, ge=1, le=50)


# ---------------------------------------------------------------- 전략 (docs/05 5절)


class Evidence(ApiModel):
    kind: EvidenceKind
    text: str
    ref_id: str | None = None


class PanelChoice(ApiModel):
    count: int
    share: float


class Strategy(ApiModel):
    id: str
    round: int
    label: str
    composition: str
    promotion_type: PromotionType
    benefit_text: str
    price_usd: float
    promo_cost_usd: float
    target_rule: SegmentFilter | None = None
    quantity_cap: int | None = None
    estimated_monthly_units: int | None = None
    rationale: str
    evidence: list[Evidence]
    panel_choice: PanelChoice | None = None


# ---------------------------------------------------------------- 미션


class StepDecision(ApiModel):
    action: DecisionAction
    reason: str | None = None
    patch: Any = None
    decided_at: str


class MissionStep(ApiModel):
    step_no: int
    key: StepKey
    title: str
    status: StepStatus
    run_count: int
    allowed_actions: list[DecisionAction]
    output: Any = None
    decision: StepDecision | None = None
    stale_reason: str | None = None
    error: str | None = None
    ai: AiMeta | None = None  # 단계마다 대표 작업 하나로 보여 준다
    started_at: str | None = None
    finished_at: str | None = None


class Mission(ApiModel):
    id: str
    goal_text: str
    status: MissionStatus
    current_step: int
    plan: MissionPlan | None = None
    panel: Panel | None = None
    steps: list[MissionStep]
    strategies: list[Strategy]
    experiment_id: str | None = None
    updated_at: str


class MissionBrief(ApiModel):
    id: str
    goal_text: str
    status: MissionStatus
    current_step: int
    updated_at: str


class MissionList(ApiModel):
    items: list[MissionBrief]


class CreateMissionRequest(ApiModel):
    goal_text: str = Field(min_length=1, max_length=2000)
    panel_id: str | None = Field(default=None, max_length=100)


class DecisionConstraints(ApiModel):
    stock_limit: int | None = Field(default=None, ge=1, le=10_000_000)
    budget_usd: float | None = Field(default=None, gt=0, le=100_000_000)


class DecisionRequest(ApiModel):
    action: DecisionAction
    reason: str | None = Field(default=None, max_length=2000)
    patch: Any = None
    constraints: DecisionConstraints | None = None


class TraceStep(ApiModel):
    seq: int
    type: Literal["tool", "model", "guard"]
    name: str
    input_summary: str
    output_summary: str
    ms: int
    ok: bool


class StepTrace(ApiModel):
    step_no: int
    run_count: int
    steps: list[TraceStep]


class MissionTrace(ApiModel):
    traces: list[StepTrace]


class PlanPreviewRequest(ApiModel):
    goal_text: str = Field(min_length=1, max_length=2000)


class PlanPreview(ApiModel):
    plan: MissionPlan
    notes: list[str]
    ai: AiMeta


# ---------------------------------------------------------------- 실험 (docs/05 6절)


class ExperimentCounts(ApiModel):
    eligible: int
    shown: int
    chosen: int
    held: int
    dismissed: int
    suppressed: int


class HeldReason(ApiModel):
    category: SignalCategory
    count: int
    sample_quotes: list[str]


class Experiment(ApiModel):
    id: str
    mission_id: str
    title: str
    status: ExperimentStatus
    strategy: Strategy
    target_rule: SegmentFilter
    quantity_cap: int | None = None
    counts: ExperimentCounts
    held_reasons: list[HeldReason]
    # 경쟁사 조건이 바뀌어 재검토가 필요할 때의 사유와 바뀐 조건의 전후 (M5)
    recheck: ExperimentRecheck | None = None
    started_at: str


class ExperimentList(ApiModel):
    items: list[Experiment]


class ExperimentStatusRequest(PlainModel):
    status: Literal["ACTIVE", "PAUSED", "ENDED"]


# ---------------------------------------------------------------- 사유 분류 고치기 (docs/05 2절)


class SignalCategoryPatch(PlainModel):
    category: SignalCategory
