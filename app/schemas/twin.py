"""My Twin, 루틴, 실행 기록의 요청과 응답. 기준: docs/04 4절, 6절, docs/03 3-3절."""

from typing import Any, Literal

from pydantic import Field

from schemas.common import AiMeta, ApiModel, ProductCategory, TwinStatus
from schemas.user import ProductBrief

CriterionKey = Literal[
    "skin_type", "skin_concern", "sensitivity", "texture", "scent", "finish", "avoid_ingredient",
    "prefer_ingredient", "brand", "budget_usd", "price_sensitivity", "size_pref", "benefit_pref",
    "routine_style", "layering_frequency", "owned_category", "other",
]
CriterionOrigin = Literal["USER_STATED", "AI_INFERRED", "VALIDATION", "FEEDBACK"]
RoutineSlot = Literal["AM", "PM", "BOTH"]
RoutineStatus = Literal["IN_USE", "OWNED", "STOPPED"]

CRITERION_KEYS: tuple[str, ...] = CriterionKey.__args__  # type: ignore[attr-defined]


class Criterion(ApiModel):
    id: str
    key: CriterionKey
    value: Any
    condition: str | None = None
    required: bool
    origin: CriterionOrigin
    confirmed: bool
    source_utterance: str | None = None
    weight: float


class CriterionChange(ApiModel):
    """기존 기준을 고친 제안. after 는 confirmed=false 로 저장된 새 기준."""

    before: Criterion
    after: Criterion


class Score(ApiModel):
    total: int
    match: int


class TwinValidation(ApiModel):
    calibration: Score
    holdout: Score


class Twin(ApiModel):
    id: str
    status: TwinStatus
    summary: str
    version: int
    criteria: list[Criterion]
    validation: TwinValidation | None = None


class BootstrapRequest(ApiModel):
    """잘 맞았던 제품(likedProductIds, likedNote)과 예전 방식의 고르는 항목. 모두 선택이고 하나만 있어도 된다."""

    liked_product_ids: list[str] | None = Field(default=None, max_length=3)
    liked_note: str | None = Field(default=None, max_length=500)
    skin_type: str | None = Field(default=None, max_length=40)
    concerns: list[str] | None = Field(default=None, max_length=10)
    texture: str | None = Field(default=None, max_length=40)
    avoid_ingredients: list[str] | None = Field(default=None, max_length=10)
    budget_usd: float | None = Field(default=None, ge=0, le=10000)
    layering_frequency: str | None = Field(default=None, max_length=40)
    first_time_categories: list[ProductCategory] | None = None
    free_text: str | None = Field(default=None, max_length=2000)


class ReportBasis(ApiModel):
    """짐작의 근거: 어느 제품의 어떤 표기인지."""

    product_id: str
    product_name: str
    field: Literal["texture", "scent", "finish", "ingredient"]
    value: str


class ReportFinding(ApiModel):
    criterion_id: str
    text: str
    basis: list[ReportBasis]


class TwinReport(ApiModel):
    """잘 맞았던 제품에서 찾은 짐작. basis 는 코드가, summary 와 text 는 write_twin_report 가 쓴다."""

    summary: str
    findings: list[ReportFinding]


class BootstrapResponse(ApiModel):
    twin: Twin
    report: TwinReport | None = None
    follow_up_question: str | None = None
    ai: AiMeta


class CriterionPatch(ApiModel):
    """보낸 필드만 고친다. condition 에 null 을 보내면 조건을 지운다."""

    value: Any = None
    condition: str | None = Field(default=None, max_length=200)
    required: bool | None = None
    confirmed: bool | None = None


# ---------------------------------------------------------------- 루틴 (docs/04 6절)


class RoutineItem(ApiModel):
    id: str
    product: ProductBrief | None = None
    custom_name: str | None = None
    category: ProductCategory
    slot: RoutineSlot
    step_order: int
    status: RoutineStatus
    note: str | None = None


class RoutineList(ApiModel):
    items: list[RoutineItem]


class RoutineItemCreate(ApiModel):
    product_id: str | None = Field(default=None, max_length=64)
    custom_name: str | None = Field(default=None, max_length=100)
    category: ProductCategory
    slot: RoutineSlot
    step_order: int | None = Field(default=None, ge=0, le=100)
    status: RoutineStatus | None = None


class RoutineItemPatch(ApiModel):
    product_id: str | None = Field(default=None, max_length=64)
    custom_name: str | None = Field(default=None, max_length=100)
    category: ProductCategory | None = None
    slot: RoutineSlot | None = None
    step_order: int | None = Field(default=None, ge=0, le=100)
    status: RoutineStatus | None = None
    note: str | None = Field(default=None, max_length=200)


# ---------------------------------------------------------------- 실행 기록 (docs/04 4절 GET /traces/{traceId})


class TraceStep(ApiModel):
    seq: int
    type: Literal["tool", "model", "guard"]
    name: str
    input_summary: str
    output_summary: str
    ms: int
    ok: bool


class TraceOut(ApiModel):
    id: str
    agent: str
    steps: list[TraceStep]
