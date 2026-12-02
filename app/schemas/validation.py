"""Twin Validation 의 요청과 응답. 기준: docs/04 5절, docs/03 3-4절."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from schemas.common import AiMeta, ApiModel, PlainModel
from schemas.twin import Criterion, CriterionChange, Score

ValidationKind = Literal["CALIBRATION", "HOLDOUT"]


class SessionCreate(PlainModel):
    kind: ValidationKind
    count: int = Field(default=4, ge=1, le=8)


class SessionBrief(ApiModel):
    id: str
    kind: ValidationKind
    total: int
    twin_version: int


class OptionOut(ApiModel):
    key: str
    label: str


class ItemOut(ApiModel):
    """답하기 전의 문항. Twin의 예상은 넣지 않는다."""

    id: str
    prompt: str
    options: list[OptionOut]


class SessionCreated(ApiModel):
    session: SessionBrief
    items: list[ItemOut]


class AnswerRequest(ApiModel):
    option_key: str = Field(min_length=1, max_length=8)


class SessionProgress(ApiModel):
    total: int
    answered: int
    match_count: int


class AnswerOut(ApiModel):
    predicted_option_key: str
    predicted_reason: str
    predicted_at: datetime
    answered_at: datetime
    match: bool
    session: SessionProgress


class MismatchRequest(PlainModel):
    text: str = Field(min_length=1, max_length=2000)


class MismatchOut(ApiModel):
    proposed_criteria: list[Criterion]
    changed_criteria: list[CriterionChange]
    ai: AiMeta


class VersionScore(ApiModel):
    twin_version: int
    kind: ValidationKind
    total: int
    match: int


class SessionSummary(ApiModel):
    id: str
    kind: ValidationKind
    total: int
    match_count: int
    completed_at: datetime | None = None


class ValidationSummary(ApiModel):
    calibration: Score
    holdout: Score
    by_version: list[VersionScore]
    sessions: list[SessionSummary]
