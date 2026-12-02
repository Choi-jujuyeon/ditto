"""오류 형식과 예외 처리기. 기준: docs/04-API-명세서-USER.md 1절.

{ "error": { "code": "...", "message": "...", "details": {} } }
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.language import copy_text

logger = logging.getLogger("app.errors")

# 상태 코드별 기본 code와 문장
_DEFAULTS: dict[int, tuple[str, str]] = {
    401: ("UNAUTHENTICATED", "로그인이 필요합니다."),
    403: ("FORBIDDEN", "권한이 없습니다."),
    404: ("NOT_FOUND", "찾는 대상이 없습니다."),
    405: ("METHOD_NOT_ALLOWED", "지원하지 않는 요청 방식입니다."),
    409: ("CONFLICT", "지금 상태에서는 할 수 없는 요청입니다."),
    422: ("VALIDATION_ERROR", "입력 형식이 맞지 않습니다."),
    429: ("RATE_LIMITED", "요청이 너무 잦습니다. 잠시 뒤 다시 시도해 주세요."),
    500: ("INTERNAL", "처리 중 오류가 났습니다."),
}

# Exact source copy only. Preserve specific errors, field details, and stable API codes.
_ENGLISH = {
    "로그인이 필요합니다.": "Sign in to continue.",
    "권한이 없습니다.": "You don’t have access to this.",
    "찾는 대상이 없습니다.": "We couldn’t find what you requested.",
    "지원하지 않는 요청 방식입니다.": "This request method is not supported.",
    "지금 상태에서는 할 수 없는 요청입니다.": "This action isn’t available in the current state.",
    "입력 형식이 맞지 않습니다.": "Check the information you entered.",
    "요청이 너무 잦습니다. 잠시 뒤 다시 시도해 주세요.": "Too many requests. Try again in a moment.",
    "처리 중 오류가 났습니다.": "Something went wrong. Try again.",
    "요청을 처리할 수 없습니다.": "We couldn’t process this request.",
    "이메일이나 비밀번호가 맞지 않습니다.": "Your email or password is incorrect.",
    "이미 가입한 이메일입니다.": "An account already exists with this email.",
    "구글 계정을 확인하지 못했습니다.": "We couldn’t verify your Google account.",
    "관리자 계정은 구글로 로그인할 수 없습니다.": "Use your email and password to sign in as an administrator.",
    "이 이메일은 다른 구글 계정과 연결되어 있습니다.": "This email is linked to another Google account.",
    "소비자 계정으로만 로그인할 수 있습니다.": "Sign in with a shopper account here.",
    "관리자 계정으로만 로그인할 수 있습니다.": "Sign in with an administrator account here.",
    "잠시 뒤 다시 시도해 주세요.": "Try again in a moment.",
    "메시지를 적어 주세요.": "Enter a message.",
    "Twin 대화를 사용하려면 개인 추천에 동의해 주세요.": "Turn on personalized recommendations to chat with your Twin.",
    "상품을 찾을 수 없어요.": "We couldn’t find that product.",
}


class ApiError(Exception):
    """API에서 던지는 오류. 처리기가 문서의 형식으로 바꾼다."""

    def __init__(
        self,
        status_code: int,
        code: str | None = None,
        message: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        default_code, default_message = _DEFAULTS.get(status_code, _DEFAULTS[500])
        self.status_code = status_code
        self.code = code or default_code
        self.message = message or default_message
        self.details = details or {}
        super().__init__(self.message)


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": copy_text(message, _ENGLISH.get(message, message)), "details": details or {}}}


def error_response(
    status_code: int,
    code: str | None = None,
    message: str | None = None,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    default_code, default_message = _DEFAULTS.get(status_code, ("INTERNAL", _DEFAULTS[500][1]))
    return JSONResponse(
        status_code=status_code,
        content=error_body(code or default_code, message or default_message, details),
        headers=headers,
    )


async def _api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return error_response(exc.status_code, exc.code, exc.message, exc.details, headers)


async def _http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    # FastAPI·Starlette 기본 404, 405 등도 같은 형식으로 돌려준다.
    # 문서의 표에 없는 상태는 code를 상태에 맞춰 짓지 않고 가장 가까운 기본값을 쓴다.
    status_code = exc.status_code
    if status_code in _DEFAULTS:
        code, message = _DEFAULTS[status_code]
    elif 400 <= status_code < 500:
        code, message = "VALIDATION_ERROR", "요청을 처리할 수 없습니다."
    else:
        code, message = _DEFAULTS[500]
    return error_response(status_code, code, message, headers=getattr(exc, "headers", None))


async def _validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = []
    for err in exc.errors():
        loc = [str(part) for part in err.get("loc", ())]
        fields.append({"loc": loc, "type": err.get("type")})
    return error_response(422, details={"fields": fields})


async def _unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    # 원문, 키, 토큰이 섞일 수 있으므로 예외 종류만 남긴다
    logger.error("unhandled error: %s", type(exc).__name__)
    return error_response(500)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(Exception, _unhandled_error_handler)
