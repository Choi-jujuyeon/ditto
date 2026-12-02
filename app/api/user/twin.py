"""My Twin과 실행 기록. 기준: docs/04 4절."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.twin import BootstrapRequest, BootstrapResponse, Criterion, CriterionPatch, TraceOut, Twin
from services import twin as twin_service

router = APIRouter(tags=["user-twin"])


@router.get("/twin", response_model=Twin)
def get_twin(user: User = Depends(require_user), db: Session = Depends(get_db)) -> Twin:
    """아직 없으면 404."""
    return twin_service.get_twin(db, user)


@router.post("/twin/bootstrap", response_model=BootstrapResponse, status_code=201)
def bootstrap(body: BootstrapRequest, user: User = Depends(require_user), db: Session = Depends(get_db)) -> BootstrapResponse:
    """첫 질문의 답으로 Twin을 만든다. 직접 고른 값은 USER_STATED, freeText 에서 뽑은 값은 AI_INFERRED(확인 전)."""
    return twin_service.bootstrap(db, user, body)


@router.patch("/twin/criteria/{criterion_id}", response_model=Criterion)
def patch_criterion(criterion_id: str, body: CriterionPatch, user: User = Depends(require_user),
                    db: Session = Depends(get_db)) -> Criterion:
    """값이 바뀌면 twins.version 이 오른다."""
    return twin_service.patch_criterion(db, user, criterion_id, body)


@router.delete("/twin/criteria/{criterion_id}", status_code=204)
def delete_criterion(criterion_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)) -> Response:
    """실제로는 active=false."""
    twin_service.delete_criterion(db, user, criterion_id)
    return Response(status_code=204)


@router.post("/twin/confirm", response_model=Twin)
def confirm(user: User = Depends(require_user), db: Session = Depends(get_db)) -> Twin:
    """확인하지 않은 기준이 남아 있으면 409와 그 목록(details.criteria)."""
    return twin_service.confirm(db, user)


@router.get("/traces/{trace_id}", response_model=TraceOut)
def get_trace(trace_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)) -> TraceOut:
    """자기 것만 볼 수 있다."""
    return twin_service.get_trace(db, user, trace_id)
