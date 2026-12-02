"""구글 ID 토큰 검증. 기준: docs/02-기술-명세서.md 6절.

검증 함수는 `set_verifier(fn)`로 바꿀 수 있다. 테스트는 가짜 함수만 쓰고 구글을 부르지 않는다.
검증 함수는 서명을 확인한 클레임을 돌려주고, 이 모듈이 그 클레임을 한 번 더 확인한다:
`aud`가 `GOOGLE_CLIENT_ID`와 같은지, `iss`가 구글인지, 만료 전인지, `email_verified`가 참인지.

구글의 토큰과 `sub`는 로그에 쓰지 않는다. 실패하면 예외의 종류만 남긴다.
"""

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger("app.google_auth")

GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
CERTS_TIMEOUT_SECONDS = 5

# (credential, client_id) -> 서명을 확인한 클레임. 실패하면 예외를 던진다
Verifier = Callable[[str, str], Mapping[str, Any]]


class GoogleTokenError(Exception):
    """토큰을 믿을 수 없다. 이유는 바깥에 알리지 않는다."""


@dataclass(frozen=True)
class GoogleIdentity:
    """구글에서 받아 쓰는 값은 이 셋뿐이다(사진과 그 밖의 정보는 받지 않는다)."""

    sub: str
    email: str
    name: str


class _TimeoutRequest:
    """google-auth 의 요청 객체에 짧은 시간 제한을 건다(기본 120초)."""

    def __init__(self) -> None:
        from google.auth.transport import requests as google_requests

        self._inner = google_requests.Request()

    def __call__(self, url, method="GET", body=None, headers=None, timeout=None, **kwargs):
        return self._inner(url, method=method, body=body, headers=headers, timeout=CERTS_TIMEOUT_SECONDS, **kwargs)


def google_verifier(credential: str, client_id: str) -> Mapping[str, Any]:
    """구글의 공개 키로 서명을 확인한다. `google-auth`가 aud, iss, 만료도 함께 본다."""
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(credential, _TimeoutRequest(), audience=client_id)


_verifier: Verifier = google_verifier


def set_verifier(fn: Verifier | None) -> None:
    """검증 함수를 바꾼다. None이면 구글의 검증으로 되돌린다."""
    global _verifier
    _verifier = fn or google_verifier


def _is_true(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.lower() == "true")


def verify_credential(credential: str, client_id: str) -> GoogleIdentity:
    """검증된 토큰 안의 값만 쓴다. 클라이언트가 따로 보낸 이메일은 받지 않는다."""
    try:
        claims = dict(_verifier(credential, client_id))
    except Exception as exc:  # noqa: BLE001  잘못된 토큰, 만료, 구글 공개 키를 받지 못함
        logger.info("google token rejected", extra={"reason": type(exc).__name__})
        raise GoogleTokenError from None

    reason = None
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    exp = claims.get("exp")
    if client_id not in auds:
        reason = "aud"
    elif claims.get("iss") not in GOOGLE_ISSUERS:
        reason = "iss"
    elif not isinstance(exp, (int, float)) or isinstance(exp, bool) or exp <= time.time():
        reason = "exp"
    elif not _is_true(claims.get("email_verified")):
        reason = "email_verified"
    elif not isinstance(claims.get("sub"), str) or not claims["sub"]:
        reason = "sub"
    elif not isinstance(claims.get("email"), str) or "@" not in claims["email"]:
        reason = "email"
    if reason:
        logger.info("google token rejected", extra={"reason": reason})
        raise GoogleTokenError

    name = claims.get("name")
    email = claims["email"].strip()
    if not isinstance(name, str) or not name.strip():
        name = email.split("@", 1)[0]
    return GoogleIdentity(sub=claims["sub"], email=email, name=name.strip()[:50])
