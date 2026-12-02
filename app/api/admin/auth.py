"""관리자 로그인. 기준: docs/05 1절. 토큰 없이 열린다.

관리자 쪽에는 가입과 구글 로그인이 없다(docs/02 6절, T-37). `/auth/**` 아래의 없는 경로는
공개 경로라서 토큰 없이도 404 를 돌려준다. 비밀번호 로그인은 같은 IP에서 1분에 10번 넘게 실패하면 429.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from core.deps import raise_if_other_method
from core.errors import ApiError
from core.ratelimit import limit_login_failures
from db.session import get_db
from schemas.admin import AdminAuthResponse, AdminLoginRequest
from services import accounts

router = APIRouter(prefix="/auth", tags=["admin-auth"])


@router.post("/login", response_model=AdminAuthResponse, dependencies=[Depends(limit_login_failures)])
def login(body: AdminLoginRequest, db: Session = Depends(get_db)) -> AdminAuthResponse:
    """ADMIN 계정만 받는다. USER 계정이면 403."""
    return accounts.admin_login(db, body.email, body.password)


@router.post("/demo-login", response_model=AdminAuthResponse)
def demo_login(db: Session = Depends(get_db)) -> AdminAuthResponse:
    """본문 없음. DEMO_LOGIN_ENABLED가 꺼져 있으면 404."""
    return accounts.admin_demo_login(db)


@router.api_route("/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
                  include_in_schema=False)
def not_found(rest: str, request: Request):
    """signup, google 같은 없는 경로. 있는 경로를 다른 메서드로 부르면 405."""
    raise_if_other_method(request)
    raise ApiError(404)
