"""소비자 로그인과 가입. 기준: docs/04 2절, docs/02 6절. 토큰 없이 열린다.

같은 IP에서 1분에 10번을 넘으면 429(core/ratelimit.py). 가입은 시도마다, 로그인과 구글 로그인은 실패만 센다.
요청 본문(비밀번호, 구글의 토큰)은 로그에 쓰지 않는다.
"""

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from core.ratelimit import limit_login_failures, limit_signup_attempts
from db.session import get_db
from schemas.auth import AuthConfig, GoogleAuthResponse, GoogleLoginRequest, SignupRequest
from schemas.user import AuthResponse, DemoLoginRequest, LoginRequest
from services import accounts

router = APIRouter(prefix="/auth", tags=["user-auth"])


@router.get("/config", response_model=AuthConfig)
def config() -> AuthConfig:
    """로그인 화면이 무엇을 보여 줄지. GOOGLE_CLIENT_ID가 없으면 googleClientId는 null."""
    return accounts.auth_config()


@router.post("/signup", response_model=AuthResponse, status_code=201,
             dependencies=[Depends(limit_signup_attempts)])
def signup(body: SignupRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """같은 이메일이면 409. 비밀번호 8자 미만이나 이메일 형식이 아니면 422. SIGNUP_ENABLED가 꺼져 있으면 404."""
    return accounts.signup(db, body)


@router.post("/google", response_model=GoogleAuthResponse, dependencies=[Depends(limit_login_failures)])
def google(body: GoogleLoginRequest, db: Session = Depends(get_db)) -> GoogleAuthResponse:
    """토큰 검증에 실패하면 401. GOOGLE_CLIENT_ID가 없으면 404. 관리자 계정이면 403."""
    return accounts.google_login(db, body.credential)


@router.post("/login", response_model=AuthResponse, dependencies=[Depends(limit_login_failures)])
def login(body: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """USER 계정만 받는다. ADMIN 계정이면 403."""
    return accounts.user_login(db, body.email, body.password)


@router.post("/demo-login", response_model=AuthResponse)
def demo_login(body: DemoLoginRequest | None = Body(default=None), db: Session = Depends(get_db)) -> AuthResponse:
    """DEMO_LOGIN_ENABLED가 꺼져 있으면 404. persona 기본값은 consumer_a."""
    return accounts.user_demo_login(db, (body or DemoLoginRequest()).persona)
