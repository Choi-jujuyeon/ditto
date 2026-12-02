"""Twin 에이전트와의 대화. 기준: docs/04 4절 `POST /twin/chat`, docs/06 5절."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ai import twin_agent
from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.chat import ChatRequest, ChatResponse

router = APIRouter(tags=["user-chat"])


@router.post("/twin/chat", response_model=ChatResponse)
def chat(body: ChatRequest, user: User = Depends(require_user), db: Session = Depends(get_db)) -> ChatResponse:
    """모델이 도구를 골라 부른다(최대 6번). 답은 사용자가 쓴 언어로. 고친 제안은 확인 전 상태로 저장된다."""
    return twin_agent.chat(db, user, body)
