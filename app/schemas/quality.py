"""Dashboard와 품질 응답. 기준: docs/05-API-명세서-ADMIN.md 2절 `GET /dashboard`, 8절 `GET /quality`.

관리자 응답에는 사용자의 이메일, 이름, ID를 넣지 않는다. 모든 수는 코드가 센다.
품질의 평가 값은 `app/eval_results/latest.json`(eval/run.py가 쓴다)에서 읽는다. 모델 값이 없으면 null이다.

05 문서에 없는 필드(M6 지시서와 08 문서 2-8절 때문에 더한 것):
- `labelsReviewed`, `reviewedCount`: 정답을 사람이 확인했는지. 하나라도 확인 전이면 false("정답 검토 전").
- `misses`: 틀린 문장 보기(문장, 기대값, 나온 값).
- `breakdown`: 함정 문장, 조건이 붙은 문장처럼 부분 집합의 맞은 수.
- `modelRanAt`, `modelFallbackCount`: 모델로 잰 시각과 규칙으로 내려간 문장 수. 재지 않았으면 null.
- `notMeasured`: 아직 잴 수 없는 작업과 이유.
- `resultsFound`: 결과 파일을 읽었는지.
"""

from typing import Any

from schemas.common import ApiModel, SignalCategory
from schemas.mission import ExperimentStatus, StepKey
from schemas.twin import Score
from schemas.launch import BrandChoice, LaunchWaiting

# ---------------------------------------------------------------- Dashboard


class HoldCategoryCount(ApiModel):
    category: SignalCategory
    count: int


class ActiveExperiment(ApiModel):
    id: str
    title: str
    status: ExperimentStatus
    shown: int
    chosen: int
    held: int


class RecheckNotice(ApiModel):
    experiment_id: str
    summary: str
    detected_at: str


class MissionWaiting(ApiModel):
    id: str
    goal_text: str
    step_no: int
    step_key: StepKey


class DashboardDataLabels(ApiModel):
    real: int
    sample: int


class Dashboard(ApiModel):
    consented_users: int
    signals_last4_weeks: int
    top_hold_categories: list[HoldCategoryCount]
    active_experiments: list[ActiveExperiment]
    recheck_notices: list[RecheckNotice]
    missions_waiting: list[MissionWaiting]
    launch_tests_waiting: list[LaunchWaiting]
    brand_choice: BrandChoice
    data_labels: DashboardDataLabels


# ---------------------------------------------------------------- 품질


class EvalMiss(ApiModel):
    text: str
    expected: Any
    got: Any
    note: str | None = None
    tags: list[str] = []


class EvalMisses(ApiModel):
    rule: list[EvalMiss]
    model: list[EvalMiss] | None = None  # 모델로 재지 않았으면 null


class EvalBreakdown(ApiModel):
    key: str
    label: str
    total: int
    rule_correct: int
    model_correct: int | None = None


class EvalItem(ApiModel):
    task: str
    label: str
    total: int
    model_correct: int | None = None  # null 이면 화면에 "아직 재지 않음"
    rule_correct: int
    ran_at: str
    model_ran_at: str | None = None
    model_fallback_count: int | None = None
    labels_reviewed: bool
    reviewed_count: int
    breakdown: list[EvalBreakdown]
    misses: EvalMisses


class NotMeasured(ApiModel):
    task: str
    label: str
    reason: str


class TwinValidationQuality(ApiModel):
    participants: int
    calibration: Score
    holdout: Score


class QuoteChecks(ApiModel):
    total: int
    verified: int


class LlmCallStat(ApiModel):
    task: str
    calls: int
    fallback_count: int
    avg_latency_ms: int


class Quality(ApiModel):
    evals: list[EvalItem]
    not_measured: list[NotMeasured]
    twin_validation: TwinValidationQuality
    quote_checks: QuoteChecks
    llm_calls: list[LlmCallStat]
    model_name: str | None = None
    labels_reviewed: bool
    results_found: bool
