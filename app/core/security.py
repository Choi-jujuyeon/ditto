"""비밀번호와 토큰. 기준: docs/02-기술-명세서.md 6절.

- 비밀번호: 표준 라이브러리 `hashlib.scrypt`. 저장 형식 `scrypt$<n>$<r>$<p>$<salt>$<hash>`(base64).
- 토큰: JWT(HS256). `sub`=사용자 ID, `role`=USER|ADMIN, `aud`=user|admin, 만료 12시간.

비밀번호, 토큰, `JWT_SECRET`은 로그에 쓰지 않는다.
"""

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from core.config import get_settings

TOKEN_TTL = timedelta(hours=12)
AUDIENCES = ("user", "admin")

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_DKLEN = 32


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_DKLEN
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str | None) -> bool:
    """저장된 값이 없으면(비밀번호 로그인 막힘) 언제나 False."""
    if not stored or not password:
        return False
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        digest = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)


# 비교용으로만 쓰는 해시. 시작할 때 임의 값으로 한 번 만든다(첫 실패만 느려지지 않게)
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def burn_password_check(password: str) -> None:
    """계정이 없거나 비밀번호가 없는 계정일 때도 해시 계산을 한 번 한다.

    로그인 실패 응답이 오는 시간으로 계정이 있는지 알아내지 못하게 한다. 결과는 언제나 버린다.
    """
    verify_password(password or "-", _DUMMY_HASH)


class TokenError(Exception):
    """토큰이 없거나 풀리지 않거나 만료됐다."""


def create_token(user_id: str, role: str, audience: str, *, scope: str = "primary",
                 ownership: str | None = None) -> str:
    if audience not in AUDIENCES:
        raise ValueError("aud는 user나 admin")
    now = datetime.now(timezone.utc)
    payload = {"sub": user_id, "role": role, "aud": audience, "scope": scope, "iat": now, "exp": now + TOKEN_TTL}
    if ownership is not None:
        payload["ownership"] = ownership
    return jwt.encode(payload, get_settings().jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    """서명과 만료만 확인하고 aud는 확인하지 않는다. aud 비교는 deps에서 한다(401과 403을 나누려고)."""
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=["HS256"],
            options={"verify_aud": False, "require": ["sub", "aud", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError(type(exc).__name__) from None
    if payload.get("aud") not in AUDIENCES or not isinstance(payload.get("sub"), str):
        raise TokenError("bad claims")
    return payload
