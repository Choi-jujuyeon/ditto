"""Twin Test. 기준: docs/04 8절."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.reco import TwinTestList, TwinTestOut, TwinTestRequest
from services import twin_test

router = APIRouter(prefix="/twin/tests", tags=["user-twin-tests"])


@router.post("", response_model=TwinTestOut, status_code=201)
def create_test(body: TwinTestRequest, user: User = Depends(require_user), db: Session = Depends(get_db)) -> TwinTestOut:
    """판정(단계, 중복, 금액, 근거 수준, 제안)은 코드, 문장은 모델. 모델이 실패해도 규칙으로 201."""
    return twin_test.run_test(db, user, body)


@router.get("", response_model=TwinTestList)
def list_tests(limit: int = Query(default=10, ge=1, le=50), user: User = Depends(require_user),
               db: Session = Depends(get_db)) -> TwinTestList:
    return twin_test.list_tests(db, user, limit)


@router.get("/{test_id}", response_model=TwinTestOut)
def get_test(test_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)) -> TwinTestOut:
    return twin_test.get_test(db, user, test_id)
