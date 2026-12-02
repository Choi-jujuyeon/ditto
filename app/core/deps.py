"""인증 의존성. 기준: docs/02-기술-명세서.md 6절.

- `/api/v1/admin/**`(로그인 제외)는 `aud=admin`과 `role=ADMIN`을 모두 확인한다.
- 나머지 `/api/v1/**`(공개 경로 제외)는 `aud=user`.
- 토큰이 없거나 풀리지 않거나 만료됐으면 401, `aud`나 권한이 다르면 403.

토큰을 먼저 확인하고 DB는 그다음에 연다. 토큰 없는 요청은 DB에 닿지 않는다.
"""

from fastapi import Request
from starlette.routing import compile_path
from starlette._utils import get_route_path

from core.errors import ApiError
from core.security import TokenError, decode_token


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _claims(request: Request, login_message: str) -> dict:
    token = _bearer_token(request)
    if token is None:
        raise ApiError(401, "UNAUTHENTICATED", login_message)
    try:
        return decode_token(token)
    except TokenError:
        raise ApiError(401, "UNAUTHENTICATED", login_message) from None


def _load_user(claims: dict, role: str, login_message: str):
    from core.config import get_settings
    from core.isolation import in_demo_scope
    from db.models import User  # DB 가 없는 테스트에서도 이 모듈을 import 할 수 있게 늦게 불러온다
    from db.session import session_scope
    from services.accounts import ownership_version

    with session_scope() as db:
        user = db.get(User, claims["sub"])
        if user is None:
            raise ApiError(401, "UNAUTHENTICATED", login_message)
        scope = claims.get("scope")
        if in_demo_scope():
            if scope != "demo" or not get_settings().demo_login_enabled or not user.is_demo:
                raise ApiError(401, "UNAUTHENTICATED", login_message)
        elif scope != "primary" and (scope is not None or user.is_demo):
            # Tokens issued before isolation did not distinguish a demo login from a password login.
            raise ApiError(401, "UNAUTHENTICATED", login_message)
        if user.role != role:
            raise ApiError(403, "FORBIDDEN")
        if claims.get("ownership") != ownership_version(db, user):
            raise ApiError(401, "UNAUTHENTICATED", login_message)
    return user


def require_user(request: Request):
    """aud=user 토큰의 사용자(User 행)를 돌려준다."""
    claims = _claims(request, "로그인이 필요합니다.")
    if claims["aud"] != "user" or claims.get("role") != "USER":
        raise ApiError(403, "FORBIDDEN")
    return _load_user(claims, "USER", "로그인이 필요합니다.")


def require_admin(request: Request):
    """aud=admin, role=ADMIN 토큰의 관리자(User 행)를 돌려준다."""
    claims = _claims(request, "관리자 로그인이 필요합니다.")
    if claims["aud"] != "admin" or claims.get("role") != "ADMIN":
        raise ApiError(403, "FORBIDDEN")
    return _load_user(claims, "ADMIN", "관리자 로그인이 필요합니다.")


def token_audience(request: Request) -> str | None:
    """풀리는 토큰이 있으면 그 aud, 없으면 None. 없는 경로의 응답을 고를 때만 쓴다."""
    token = _bearer_token(request)
    if token is None:
        return None
    try:
        return decode_token(token)["aud"]
    except TokenError:
        return None


def raise_if_other_method(request: Request) -> None:
    """같은 경로가 다른 메서드로 있으면 405 METHOD_NOT_ALLOWED (docs/04 1절)."""
    routes = getattr(request.app.state, "api_methods", None)
    if routes is None:
        methods = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}
        routes = [
            (compile_path(path)[0], {m.upper() for m in definition if m in methods})
            for path, definition in request.app.openapi()["paths"].items()
        ]
        request.app.state.api_methods = routes
    allowed: set[str] = set()
    for pattern, methods in routes:
        if pattern.fullmatch(get_route_path(request.scope)):
            allowed.update(methods)
    if allowed and request.method not in allowed:
        raise ApiError(405, "METHOD_NOT_ALLOWED", "지원하지 않는 요청 방식입니다.",
                       details={"allowed": sorted(allowed)})
