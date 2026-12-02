"""Survey totals and anonymous, run-local Twin responses."""

from typing import Literal

from pydantic import Field

from schemas.common import ApiModel


class SurveyQuestion(ApiModel):
    question_id: str
    kind: str
    prompt: str
    trend_evidence_ids: list[str]


class SurveyPanel(ApiModel):
    metric: str
    questions: list[SurveyQuestion]
    invited_count: int
    valid_count: int
    refused_count: int
    invalid_or_missing_count: int
    rating_histogram: list[int]
    score: float | None


class SurveyTrend(ApiModel):
    market: str | None
    category: str
    feature_tags: list[str]
    eligible_tagged_reviews: int | None
    matched_unique_reviews: int | None
    score: float | None
    data_status: str
    reason: str | None


class SurveyEvidence(ApiModel):
    evidence_id: str
    source: Literal["agent_survey", "internal_trend"]
    snapshot_id: str
    observed_at: str
    measure: str
    numerator: int
    denominator: int


class SurveyFinding(ApiModel):
    text: str
    evidence_ids: list[str]


class ArchiveReviewReference(ApiModel):
    review_id: str
    source_file: str
    record_number: int
    submitted_on: str
    topics: list[str]


class SurveySources(ApiModel):
    brand: str
    panel_country: str | None
    eligible_twin_count: int
    panel_limit: int
    review_dataset: str
    review_scope: str
    review_market: str | None
    review_count: int
    date_from: str | None
    date_to: str | None
    review_examples: list[ArchiveReviewReference]
    review_topic_labels: dict[str, str]


class TwinSurveyResponse(ApiModel):
    ordinal: int = Field(ge=1)
    mode: Literal["model", "profile_rules"]
    verdict: Literal["positive", "mixed", "negative", "abstained"]
    rating: int | None = Field(ge=1, le=5)
    buy_reason: str | None
    hesitation_reason: str | None
    abstain_reason: str | None
    suggested_change: str | None
    evidence: dict[str, str] = Field(default_factory=dict)


class LaunchSurvey(ApiModel):
    status: Literal["completed", "insufficient_data"]
    agent_mode: Literal["profile_rules", "model", "mixed"]
    fallback_reason: str | None = None
    finished_at: str
    total_score: float | None
    panel: SurveyPanel
    trend: SurveyTrend
    evidence: list[SurveyEvidence]
    explanations: list[SurveyFinding]
    improvements: list[SurveyFinding]
    insufficiency_reasons: list[str]
    sources: SurveySources
    responses: list[TwinSurveyResponse] = Field(default_factory=list)
