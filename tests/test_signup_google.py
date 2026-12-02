"""T-32~T-37: 이메일 가입과 로그인, 구글 로그인, 관리자 쪽에 가입·구글 경로가 없음 (docs/09).

구글을 실제로 부르지 않는다. `services.google_auth.set_verifier`로 가짜 검증 함수를 넣는다.
비밀번호와 구글의 토큰은 테스트 안에서 임의로 만들고 출력하지 않는다.
"""

import logging
import secrets
import time

import pytest

from conftest import admin_token, bearer

CLIENT_ID = "test-client.apps.googleusercontent.example"
ADMIN_EMAIL = "admin@example.test"

# 가짜 검증 함수가 아는 토큰. 값은 서명을 확인한 클레임이라고 친다
_TOKENS: dict[str, dict] = {}


def _fake_verifier(credential: str, client_id: str) -> dict:
    if credential not in _TOKENS:
        raise ValueError("unknown token")
    return dict(_TOKENS[credential])


def google_token(sub: str, email: str, **override) -> str:
    claims = {
        "iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": sub, "email": email,
        "email_verified": True, "name": "구글 사용자", "iat": int(time.time()), "exp": int(time.time()) + 3600,
    }
    claims.update(override)
    credential = "cred-" + secrets.token_urlsafe(24)
    _TOKENS[credential] = claims
    return credential


def new_password() -> str:
    return secrets.token_urlsafe(12)


def new_email(prefix: str = "user") -> str:
    return f"{prefix}.{secrets.token_hex(4)}@example.test"


def new_sub() -> str:
    return str(secrets.randbelow(10**20))


def _settings_cache_clear():
    from core.config import get_settings

    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _reset_limiter(client):
    """모듈의 client 를 같이 쓰므로 테스트마다 시도 횟수를 비운다."""
    from core.ratelimit import reset_auth_limiters

    reset_auth_limiters(client.app)
    yield
    reset_auth_limiters(client.app)


@pytest.fixture
def google_on(monkeypatch):
    from services import google_auth

    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT_ID)
    _settings_cache_clear()
    google_auth.set_verifier(_fake_verifier)
    yield
    google_auth.set_verifier(None)
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    _settings_cache_clear()


def signup(client, email: str, password: str, name: str = "새 사용자", **extra):
    return client.post("/api/v1/auth/signup", json={"email": email, "password": password, "displayName": name, **extra})


def db_user(email: str):
    from db.session import session_scope
    from services.accounts import find_by_email

    with session_scope() as db:
        user = find_by_email(db, email)
        if user is not None:
            db.expunge(user)
        return user


def db_user_count() -> int:
    from sqlalchemy import func, select

    from db.models import User
    from db.session import session_scope

    with session_scope() as db:
        return db.scalar(select(func.count()).select_from(User))


def takeover_logs(user_id: str) -> list[dict]:
    from sqlalchemy import select

    from db.models import AuditLog
    from db.session import session_scope

    with session_scope() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.entity_id == user_id,
                                                 AuditLog.action == "GOOGLE_TAKEOVER_UNVERIFIED")).all()
        return [{"actor_id": r.actor_id, "entity": r.entity, "entity_id": r.entity_id, "detail": r.detail}
                for r in rows]


def set_email_verified(email: str, value: bool) -> None:
    from db.session import session_scope
    from services.accounts import find_by_email

    with session_scope() as db:
        find_by_email(db, email).email_verified = value


def _log_text(caplog) -> str:
    return "\n".join(str(r.__dict__) for r in caplog.records)


# ---------- 로그인 설정 ----------

def test_auth_config_without_google(client):
    r = client.get("/api/v1/auth/config")
    assert r.status_code == 200
    assert r.json() == {"googleClientId": None, "signupEnabled": True, "demoLoginEnabled": True}


def test_auth_config_with_google(client, google_on):
    assert client.get("/api/v1/auth/config").json()["googleClientId"] == CLIENT_ID


# ---------- T-32 가입 ----------

def test_t32_signup_then_me(client, caplog):
    caplog.set_level(logging.INFO)
    email, password = new_email("Signup"), new_password()
    r = signup(client, email, password, "  가입한 사람  ")
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) == {"token", "user"}
    me = client.get("/api/v1/me", headers=bearer(body["token"]))
    assert me.status_code == 200
    me = me.json()
    assert me == body["user"]
    assert me["email"] == email.lower()  # 소문자로 저장한다
    assert me["displayName"] == "가입한 사람"
    assert me["hasPassword"] is True and me["hasGoogle"] is False
    assert me["isDemo"] is False and me["twinStatus"] is None
    # consents 를 생략하면 개인 추천만 켠다
    assert me["consents"] == {"personalization": True, "marketing": False, "experiment": False}
    assert password not in _log_text(caplog)

    stored = db_user(email)
    assert stored.email_verified is False  # 가입 확인 메일을 보내지 않는다
    assert stored.role == "USER" and stored.alias.startswith("U-")


def test_t32_duplicate_email_is_409(client):
    email = new_email("dup")
    assert signup(client, email, new_password()).status_code == 201
    for again in (email, email.upper(), "  " + email.capitalize() + " "):
        r = signup(client, again, new_password())
        assert r.status_code == 409, again
        assert r.json()["error"]["code"] == "CONFLICT"


def test_t32_validation_is_422(client):
    r = signup(client, new_email(), "x" * 7)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert signup(client, new_email(), "x" * 8).status_code == 201
    for bad in ("not-an-email", "a@b", "two words@example.test", ""):
        assert signup(client, bad, new_password()).status_code == 422, bad
    assert signup(client, new_email(), new_password(), name="   ").status_code == 422


def test_t32_signup_with_consents(client):
    consents = {"personalization": False, "marketing": True, "experiment": True}
    r = signup(client, new_email(), new_password(), consents=consents)
    assert r.status_code == 201
    assert r.json()["user"]["consents"] == consents


def test_t32_signup_disabled_is_404(client, monkeypatch):
    monkeypatch.setenv("SIGNUP_ENABLED", "false")
    _settings_cache_clear()
    try:
        assert signup(client, new_email(), new_password()).status_code == 404
        assert client.get("/api/v1/auth/config").json()["signupEnabled"] is False
    finally:
        monkeypatch.delenv("SIGNUP_ENABLED")
        _settings_cache_clear()


# ---------- T-33 로그인 ----------

def test_t33_login_and_same_401(client, caplog):
    caplog.set_level(logging.INFO)
    email, password = new_email("Login"), new_password()
    assert signup(client, email, password).status_code == 201

    r = client.post("/api/v1/auth/login", json={"email": email.upper(), "password": password})
    assert r.status_code == 200, r.text
    assert client.get("/api/v1/me", headers=bearer(r.json()["token"])).json()["email"] == email.lower()

    wrong = client.post("/api/v1/auth/login", json={"email": email, "password": password + "x"})
    missing = client.post("/api/v1/auth/login", json={"email": new_email("nobody"), "password": password})
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()
    assert wrong.json()["error"]["code"] == "UNAUTHENTICATED"
    assert wrong.headers.get("www-authenticate") == missing.headers.get("www-authenticate")
    assert password not in _log_text(caplog)


def test_t33_password_hash_has_no_plaintext(client):
    password = new_password()
    first, second = new_email("hash1"), new_email("hash2")
    assert signup(client, first, password).status_code == 201
    assert signup(client, second, password).status_code == 201
    a, b = db_user(first).password_hash, db_user(second).password_hash
    for stored in (a, b):
        assert stored.startswith("scrypt$")
        assert password not in stored
    assert a != b  # 사용자마다 소금값이 다르다
    assert a.split("$")[4] != b.split("$")[4]


def test_t33_missing_account_still_hashes(client, monkeypatch):
    """계정이 없을 때도 해시 계산을 한 번 한다(응답 시간 차이를 줄인다)."""
    import core.security as security

    calls = []
    real = security.verify_password

    def counting(password, stored):
        calls.append(1)
        return real(password, stored)

    monkeypatch.setattr(security, "verify_password", counting)
    r = client.post("/api/v1/auth/login", json={"email": new_email("ghost"), "password": new_password()})
    assert r.status_code == 401
    assert calls, "없는 계정에도 해시 확인을 해야 한다"


# ---------- T-34 구글로 계정 만들기 ----------

def test_t34_google_creates_then_reuses(client, google_on, caplog):
    caplog.set_level(logging.INFO)
    sub, email = new_sub(), new_email("Google")
    credential = google_token(sub, email, name="구글 이름")
    before = db_user_count()
    # 클라이언트가 따로 보낸 이메일은 믿지 않는다
    r = client.post("/api/v1/auth/google", json={"credential": credential, "email": "attacker@example.test"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] is True
    assert set(body) == {"token", "user", "created"}
    user = body["user"]
    assert user["email"] == email.lower() and user["displayName"] == "구글 이름"
    assert user["hasGoogle"] is True and user["hasPassword"] is False
    assert user["consents"] == {"personalization": True, "marketing": False, "experiment": False}
    assert client.get("/api/v1/me", headers=bearer(body["token"])).json()["id"] == user["id"]
    assert db_user_count() == before + 1
    assert db_user("attacker@example.test") is None

    stored = db_user(email)
    assert stored.google_sub == sub and stored.email_verified is True and stored.password_hash is None

    # 같은 sub 로 다시 오면 같은 계정. 이메일이 바뀌어 있어도 sub 로 찾는다
    again = client.post("/api/v1/auth/google", json={"credential": google_token(sub, new_email("changed"))})
    assert again.status_code == 200
    assert again.json()["created"] is False
    assert again.json()["user"]["id"] == user["id"]
    assert db_user_count() == before + 1

    # 구글로만 들어온 계정은 비밀번호 로그인이 막혀 있고, 실패 응답은 같은 401
    no_pw = client.post("/api/v1/auth/login", json={"email": email, "password": new_password()})
    assert no_pw.status_code == 401 and no_pw.json()["error"]["code"] == "UNAUTHENTICATED"

    logs = _log_text(caplog)
    assert credential not in logs and sub not in logs


# ---------- T-35 이메일 계정에 구글 붙이기 ----------

def test_t35_google_takes_over_unverified_email_account(client, google_on):
    """확인되지 않은 이메일 가입 계정은 구글이 확인한 사람에게 넘어간다. 예전 비밀번호는 401."""
    email, password = new_email("link"), new_password()
    r = signup(client, email, password, "이메일 가입")
    assert r.status_code == 201
    user_id = r.json()["user"]["id"]
    assert db_user(email).email_verified is False
    before = db_user_count()

    sub = new_sub()
    credential = google_token(sub, email.upper(), name="다른 이름")
    g = client.post("/api/v1/auth/google", json={"credential": credential})
    assert g.status_code == 200, g.text
    body = g.json()
    assert body["created"] is False
    assert body["user"]["id"] == user_id
    assert body["user"]["displayName"] == "이메일 가입"
    assert body["user"]["hasPassword"] is False and body["user"]["hasGoogle"] is True
    assert client.get("/api/v1/me", headers=bearer(r.json()["token"])).status_code == 401
    assert client.get("/api/v1/me", headers=bearer(body["token"])).status_code == 200
    assert db_user_count() == before
    stored = db_user(email)
    assert stored.google_sub == sub and stored.email_verified is True and stored.password_hash is None

    # 먼저 가입한 사람의 비밀번호는 더 쓸 수 없다. 실패 응답은 다른 실패와 같은 401
    old = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert old.status_code == 401
    assert old.json()["error"]["code"] == "UNAUTHENTICATED"

    # 감사 기록 한 줄. 이메일과 sub 는 남기지 않는다
    logs = takeover_logs(user_id)
    assert logs == [{"actor_id": user_id, "entity": "user", "entity_id": user_id, "detail": {}}]
    assert email.lower() not in str(logs) and sub not in str(logs) and credential not in str(logs)


def test_google_takeover_then_same_sub_and_verified_account_unchanged(client, google_on):
    """넘겨받은 뒤 같은 sub 로 오면 같은 계정. 구글로 만든 계정(email_verified=true)은 다시 와도 바뀌지 않는다."""
    # 넘겨받은 계정에 같은 sub 로 다시 로그인
    email, sub = new_email("again"), new_sub()
    user_id = signup(client, email, new_password()).json()["user"]["id"]
    first = client.post("/api/v1/auth/google", json={"credential": google_token(sub, email)})
    assert first.status_code == 200 and first.json()["user"]["id"] == user_id
    again = client.post("/api/v1/auth/google", json={"credential": google_token(sub, email)})
    assert again.status_code == 200
    assert again.json()["created"] is False and again.json()["user"]["id"] == user_id
    assert again.json()["user"]["hasPassword"] is False
    assert len(takeover_logs(user_id)) == 1  # 넘겨받을 때 한 번만

    # 구글로 만든 계정: 비밀번호가 원래 없고, 다시 와도 그대로다
    g_email, g_sub = new_email("gmade"), new_sub()
    made = client.post("/api/v1/auth/google", json={"credential": google_token(g_sub, g_email)}).json()
    assert made["created"] is True
    before = db_user(g_email)
    assert before.email_verified is True and before.password_hash is None
    back = client.post("/api/v1/auth/google", json={"credential": google_token(g_sub, g_email)}).json()
    assert back["created"] is False and back["user"] == made["user"]
    after = db_user(g_email)
    assert (after.google_sub, after.email_verified, after.password_hash) == (g_sub, True, None)
    assert takeover_logs(made["user"]["id"]) == []


def test_google_links_verified_email_account_keeps_password(client, google_on):
    """이메일이 확인된 계정(email_verified=true)이면 google_sub 만 붙이고 비밀번호는 그대로 둔다."""
    email, password = new_email("verified"), new_password()
    user_id = signup(client, email, password).json()["user"]["id"]
    set_email_verified(email, True)

    sub = new_sub()
    g = client.post("/api/v1/auth/google", json={"credential": google_token(sub, email)})
    assert g.status_code == 200
    assert g.json()["created"] is False and g.json()["user"]["id"] == user_id
    assert g.json()["user"]["hasPassword"] is True and g.json()["user"]["hasGoogle"] is True
    assert db_user(email).google_sub == sub
    assert client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code == 200
    assert takeover_logs(user_id) == []


def test_google_other_sub_on_linked_email_is_refused(client, google_on):
    """이미 다른 구글 계정이 붙은 이메일에 새 sub 가 오면 덮어쓰지 않는다."""
    email, first_sub = new_email("taken"), new_sub()
    assert client.post("/api/v1/auth/google", json={"credential": google_token(first_sub, email)}).status_code == 200
    r = client.post("/api/v1/auth/google", json={"credential": google_token(new_sub(), email)})
    assert r.status_code == 409
    assert db_user(email).google_sub == first_sub


# ---------- T-36 검증 실패, 꺼짐, 관리자 ----------

@pytest.mark.parametrize("override", [
    {"aud": "someone-else.apps.googleusercontent.example"},
    {"exp": int(time.time()) - 10},
    {"email_verified": False},
    {"email_verified": "false"},
    {"iss": "https://evil.example"},
])
def test_t36_bad_google_token_is_401(client, google_on, override):
    email = new_email("bad")
    r = client.post("/api/v1/auth/google", json={"credential": google_token(new_sub(), email, **override)})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHENTICATED"
    assert db_user(email) is None


def test_t36_unverifiable_token_is_401(client, google_on):
    r = client.post("/api/v1/auth/google", json={"credential": "not-a-google-token"})
    assert r.status_code == 401
    assert client.post("/api/v1/auth/google", json={"credential": ""}).status_code == 422
    assert client.post("/api/v1/auth/google", json={}).status_code == 422


def test_t36_google_disabled_is_404(client):
    from services import google_auth

    google_auth.set_verifier(_fake_verifier)
    try:
        r = client.post("/api/v1/auth/google", json={"credential": google_token(new_sub(), new_email())})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "NOT_FOUND"
    finally:
        google_auth.set_verifier(None)


def test_t36_admin_email_is_403(client, google_on):
    sub = new_sub()
    r = client.post("/api/v1/auth/google", json={"credential": google_token(sub, ADMIN_EMAIL)})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"
    admin = db_user(ADMIN_EMAIL)
    assert admin.role == "ADMIN" and admin.google_sub is None  # 관리자 계정에 구글을 붙이지 않는다


def test_set_verifier_none_restores_google(google_on):
    from services import google_auth

    google_auth.set_verifier(None)
    assert google_auth._verifier is google_auth.google_verifier


# ---------- T-37 관리자 쪽에는 가입과 구글 로그인이 없다 ----------

def test_t37_admin_has_no_signup_or_google(client, google_on):
    paths = ("/api/v1/admin/auth/signup", "/api/v1/admin/auth/google", "/api/v1/admin/auth/config")
    body = {"email": new_email(), "password": new_password(), "displayName": "x",
            "credential": google_token(new_sub(), new_email())}
    for headers in ({}, bearer(admin_token(client))):
        for path in paths:
            r = client.post(path, json=body, headers=headers)
            assert r.status_code == 404, (path, headers)
            assert r.json()["error"]["code"] == "NOT_FOUND"
    openapi = client.get("/openapi.json").json()["paths"]
    assert not [p for p in openapi if p.startswith("/api/v1/admin/auth/") and p.rsplit("/", 1)[1] in ("signup", "google")]
    assert "/api/v1/auth/signup" in openapi and "/api/v1/auth/google" in openapi
    # 관리자 로그인 경로는 그대로다
    assert client.get("/api/v1/admin/auth/login").status_code == 405
    assert client.post("/api/v1/admin/auth/demo-login").status_code == 200


# ---------- 시도 제한 ----------

def test_successful_logins_are_not_counted(client, passwords):
    """프록시 뒤에서 모두 같은 IP 로 보여도 성공한 로그인은 막히지 않는다."""
    email, password = new_email("ok"), new_password()
    assert signup(client, email, password).status_code == 201
    for _ in range(15):
        assert client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code == 200
        r = client.post("/api/v1/admin/auth/login", json={"email": ADMIN_EMAIL, "password": passwords["admin"]})
        assert r.status_code == 200
    assert client.post("/api/v1/auth/demo-login").status_code == 200


def test_login_failures_rate_limited(client, google_on):
    email, password = new_email("rate"), new_password()
    assert signup(client, email, password).status_code == 201
    wrong = {"email": email, "password": password + "x"}
    # 소비자 로그인, 관리자 로그인, 구글 로그인의 실패를 함께 센다
    for _ in range(4):
        assert client.post("/api/v1/auth/login", json=wrong).status_code == 401
    for _ in range(3):
        assert client.post("/api/v1/admin/auth/login", json=wrong).status_code == 401
    for _ in range(3):
        assert client.post("/api/v1/auth/google", json={"credential": "not-a-token"}).status_code == 401
    # 10번 실패한 뒤에는 비밀번호가 맞아도 429
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "RATE_LIMITED"
    assert client.post("/api/v1/admin/auth/login", json=wrong).status_code == 429
    assert client.post("/api/v1/auth/google", json={"credential": google_token(new_sub(), new_email())}).status_code == 429
    # 가입은 따로 센다. 다른 IP 는 막히지 않는다. 데모 로그인은 세지 않는다
    assert signup(client, new_email(), new_password()).status_code == 201
    other = {"X-Forwarded-For": "203.0.113.7"}
    assert client.post("/api/v1/auth/login", json={"email": email, "password": password}, headers=other).status_code == 200
    assert client.post("/api/v1/auth/demo-login").status_code == 200


def test_signup_attempts_rate_limited(client):
    """가입은 성공해도 시도마다 센다."""
    for i in range(10):
        password = new_password() if i % 2 else "short"
        assert signup(client, new_email("many"), password).status_code in (201, 422)
    r = signup(client, new_email(), new_password())
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "RATE_LIMITED"
    # 로그인은 따로 센다
    assert client.post("/api/v1/auth/demo-login").status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": new_email(), "password": new_password()}).status_code == 401


def test_limiter_window():
    from core.ratelimit import SlidingWindowLimiter

    now = [1000.0]
    limiter = SlidingWindowLimiter(10, 60, clock=lambda: now[0])
    assert all(limiter.hit("1.2.3.4") for _ in range(10))
    assert limiter.hit("1.2.3.4") is False
    assert limiter.hit("5.6.7.8") is True
    now[0] += 61
    assert limiter.hit("1.2.3.4") is True

    # 실패만 세는 쪽: blocked 는 세지 않고, record 는 막혔는지 보지 않고 센다
    failures = SlidingWindowLimiter(10, 60, clock=lambda: now[0])
    for _ in range(20):
        assert failures.blocked("9.9.9.9") is False
    for _ in range(10):
        failures.record("9.9.9.9")
    assert failures.blocked("9.9.9.9") is True
    now[0] += 61
    assert failures.blocked("9.9.9.9") is False


def test_client_ip_uses_last_forwarded_value():
    from starlette.requests import Request

    from core.ratelimit import client_ip

    def req(headers):
        return Request({"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                        "client": ("10.0.0.9", 1234)})

    assert client_ip(req({})) == "10.0.0.9"
    assert client_ip(req({"X-Forwarded-For": "1.1.1.1, 198.51.100.2"})) == "198.51.100.2"
