"""Twin Validation. 기준: docs/04 5절."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.validation import (
    AnswerOut,
    AnswerRequest,
    MismatchOut,
    MismatchRequest,
    SessionCreate,
    SessionCreated,
    ValidationSummary,
)
from services import validation

router = APIRouter(prefix="/twin/validation", tags=["user-validation"])


@router.post("/sessions", response_model=SessionCreated, status_code=201)
def create_session(body: SessionCreate, user: User = Depends(require_user), db: Session = Depends(get_db)) -> SessionCreated:
    """문항마다 Twin의 예상을 먼저 저장하고, 응답에는 넣지 않는다. HOLDOUT 에 남은 문항이 없으면 409."""
    return validation.create_session(db, user, body.kind, body.count)


@router.post("/items/{item_id}/answer", response_model=AnswerOut)
def answer(item_id: str, body: AnswerRequest, user: User = Depends(require_user), db: Session = Depends(get_db)) -> AnswerOut:
    """답한 뒤에만 예상을 보여 준다. 이미 답했으면 409."""
    return validation.answer(db, user, item_id, body.option_key)


@router.post("/items/{item_id}/mismatch-reason", response_model=MismatchOut)
def mismatch_reason(item_id: str, body: MismatchRequest, user: User = Depends(require_user),
                    db: Session = Depends(get_db)) -> MismatchOut:
    """불일치한 문항에서만 받는다. 제안은 origin=VALIDATION, confirmed=false."""
    return validation.mismatch_reason(db, user, item_id, body.text)


@router.get("/summary", response_model=ValidationSummary)
def summary(user: User = Depends(require_user), db: Session = Depends(get_db)) -> ValidationSummary:
    return validation.summary(db, user)
