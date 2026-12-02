"""Twin 에이전트 대화의 요청과 응답. 기준: docs/04 4절 `POST /twin/chat`."""

from pydantic import Field

from schemas.common import AiMeta, ApiModel, SignalCategory, SignalKind
from schemas.reco import Evidence, RecommendationOut
from schemas.twin import Criterion, CriterionChange


class ChatContext(ApiModel):
    product_id: str | None = Field(default=None, max_length=64)
    promotion_id: str | None = Field(default=None, max_length=64)


class ChatRequest(ApiModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)
    context: ChatContext | None = None


class ChatSignal(ApiModel):
    id: str
    kind: SignalKind
    category: SignalCategory


class ChatResponse(ApiModel):
    conversation_id: str
    reply: str
    proposed_criteria: list[Criterion]          # confirmed=false 로 저장된 새 기준
    changed_criteria: list[CriterionChange]     # 기존 기준을 고친 제안
    evidence: list[Evidence]
    follow_up_question: str | None = None
    signal: ChatSignal | None = None            # 보류 이유를 말했으면
    recommendation: RecommendationOut | None = None  # recommend 도구가 돌았으면 코드가 낸 결과 그대로
    ai: AiMeta
