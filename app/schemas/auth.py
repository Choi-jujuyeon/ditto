"""가입, 구글 로그인, 로그인 설정의 요청과 응답. 기준: docs/04-API-명세서-USER.md 2절.

로그인 요청과 `Me`, `AuthResponse`는 `schemas/user.py`에 있다.
"""

from typing import Annotated

from pydantic import Field, StringConstraints

from schemas.common import ApiModel, PlainModel
from schemas.user import AuthResponse, Consents

PASSWORD_MIN_LENGTH = 8
# 아주 느슨한 형식 확인. 골뱅이 앞뒤에 글자가 있고 도메인에 점이 있으면 된다
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class AuthConfig(ApiModel):
    """로그인 화면이 무엇을 보여 줄지. 인증 없이 부른다."""

    google_client_id: str | None
    signup_enabled: bool
    demo_login_enabled: bool


class SignupRequest(PlainModel):
    """별칭이 있는 본문 모델은 경고가 나서(schemas/common.py의 PlainModel) 필드 이름을 JSON 이름 그대로 쓴다."""

    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=320, pattern=EMAIL_PATTERN)]
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=1024)
    displayName: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]  # noqa: N815
    consents: Consents | None = None


class GoogleLoginRequest(PlainModel):
    credential: str = Field(min_length=1, max_length=8192)


class GoogleAuthResponse(AuthResponse):
    created: bool
