"""Provisioned brand accounts and short-lived, signed CMO sessions."""

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


class AuthError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


@dataclass(frozen=True)
class Brand:
    id: str
    market: str


def _encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _mac(key, message):
    return _encode(hmac.digest(key.encode(), message.encode(), "sha256"))


def _credential(password, salt):
    return _encode(hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000))


def _path():
    return Path(os.getenv("CMO_ACCOUNTS_FILE") or Path.home() / ".ditto-cmo" / "accounts.json")


def _config():
    try:
        data = json.loads(_path().read_text(encoding="utf-8-sig"))
        key = os.getenv("CMO_SESSION_SECRET") or data["sessionSecret"]
        if len(key) < 32 or not isinstance(data["accounts"], dict):
            raise ValueError
        return key, data["accounts"]
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        raise AuthError(503, "AUTH_UNAVAILABLE", "브랜드 계정 설정을 확인해 주세요.") from None


def _unauthorized():
    return AuthError(401, "UNAUTHENTICATED", "로그인 정보를 확인해 주세요.")


def _brand(account):
    if not account.get("active") or account.get("role") != "ADMIN" or not account.get("brandId"):
        raise AuthError(403, "FORBIDDEN", "활성 입점 브랜드의 관리자만 사용할 수 있습니다.")
    return Brand(account["brandId"], account["market"])


def _sign(key, account, payload):
    # Binding to the account record revokes sessions on password or membership changes.
    scope = json.dumps([account["passwordHash"], account["salt"], account["brandId"], account["market"]])
    return _mac(_mac(key, scope), payload)


def login(email, password):
    key, accounts = _config()
    email = email.strip().casefold()
    account = accounts.get(email)
    digest = _credential(password, account["salt"] if account else "00" * 16)
    if not account or not hmac.compare_digest(digest, account["passwordHash"]):
        raise _unauthorized()
    _brand(account)
    expires = int(time.time()) + 8 * 3600
    payload = _encode(json.dumps([email, expires, secrets.token_hex(8)]).encode())
    return {"accessToken": payload + "." + _sign(key, account, payload),
            "tokenType": "Bearer", "role": "ADMIN",
            "expiresAt": datetime.fromtimestamp(expires, timezone.utc).isoformat()}


def authenticate(token):
    if not token or len(token) > 2048:
        raise _unauthorized()
    key, accounts = _config()
    try:
        payload, signature = token.split(".")
        email, expires, _ = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        account = accounts[email]
        if type(expires) is not int or expires <= time.time():
            raise ValueError
        if not hmac.compare_digest(signature, _sign(key, account, payload)):
            raise ValueError
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise _unauthorized() from None
    return _brand(account)


def provision(path, email, password, brand_id, market):
    """Create the first account or add a new one. Run offline as the file owner."""
    email = email.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or not brand_id.strip():
        raise ValueError("이메일과 브랜드 ID를 확인해 주세요.")
    if not re.fullmatch(r"[A-Z]{2}", market) or not 10 <= len(password) <= 256:
        raise ValueError("시장은 영문 대문자 2자리, 비밀번호는 10~256자로 입력해 주세요.")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {
        "sessionSecret": secrets.token_urlsafe(48), "accounts": {}}
    if email in data["accounts"]:
        raise ValueError("이미 등록된 이메일입니다.")
    salt = secrets.token_hex(16)
    data["accounts"][email] = {"salt": salt, "passwordHash": _credential(password, salt),
                               "role": "ADMIN", "active": True, "brandId": brand_id, "market": market}
    temp = path.with_name(path.name + "." + secrets.token_hex(8))
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf8") as f:
        json.dump(data, f)
    os.replace(temp, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="입점 브랜드의 CMO 계정을 발급합니다.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--brand", required=True)
    parser.add_argument("--market", required=True)
    args = parser.parse_args()
    try:
        provision(_path(), args.email, getpass.getpass("비밀번호: "), args.brand, args.market)
    except ValueError as e:
        parser.exit(2, str(e) + "\n")
    print("브랜드 관리자 계정을 등록했습니다.")
