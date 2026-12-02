"""T-01: 권한 분리 (docs/09). 로그인, 데모 로그인, 토큰, 내 정보, 동의, 405."""

from datetime import datetime, timedelta, timezone

import jwt

from conftest import admin_token, bearer, user_token

ADMIN_EMAIL = "admin@example.test"
CONSUMER_A_EMAIL = "consumer.a@example.test"


def test_t01_user_token_cannot_call_admin_api(client):
    headers = bearer(user_token(client))
    for path in ("/api/v1/admin/dashboard", "/api/v1/admin/insights/summary", "/api/v1/admin/me"):
        r = client.get(path, headers=headers)
        assert r.status_code == 403, path
        assert r.json()["error"]["code"] == "FORBIDDEN"
    r = client.post("/api/v1/admin/demo/reset", headers=headers)
    assert r.status_code == 403


def test_t01_admin_token_cannot_call_user_api(client):
    headers = bearer(admin_token(client))
    for path in ("/api/v1/twin", "/api/v1/me", "/api/v1/products"):
        r = client.get(path, headers=headers)
        assert r.status_code == 403, path
        assert r.json()["error"]["code"] == "FORBIDDEN"


def test_t01_admin_account_cannot_use_user_login(client, passwords):
    r = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": passwords["admin"]})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"
    r = client.post("/api/v1/admin/auth/login", json={"email": CONSUMER_A_EMAIL, "password": passwords["user"]})
    assert r.status_code == 403


def test_password_login(client, passwords):
    r = client.post("/api/v1/auth/login", json={"email": CONSUMER_A_EMAIL, "password": passwords["user"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["id"] == "usr_consumer_a"
    assert client.get("/api/v1/me", headers=bearer(body["token"])).status_code == 200

    r = client.post("/api/v1/admin/auth/login", json={"email": ADMIN_EMAIL, "password": passwords["admin"]})
    assert r.status_code == 200, r.text
    assert r.json()["admin"] == {"id": "usr_admin", "displayName": "관리자"}

    wrong = client.post("/api/v1/auth/login", json={"email": CONSUMER_A_EMAIL, "password": "x" + passwords["user"]})
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "UNAUTHENTICATED"
    # 집계용 사용자는 비밀번호가 없어 비밀번호 로그인이 막혀 있다
    seeded = client.post("/api/v1/auth/login", json={"email": "u0001@seed.example.test", "password": passwords["user"]})
    assert seeded.status_code == 401


def test_no_token_or_bad_token_is_401(client):
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/products").status_code == 401
    assert client.get("/api/v1/admin/insights/summary").status_code == 401
    assert client.get("/api/v1/admin/dashboard").status_code == 401
    assert client.get("/api/v1/me", headers=bearer("not-a-token")).status_code == 401

    from core.config import get_settings

    expired = jwt.encode(
        {"sub": "usr_consumer_a", "role": "USER", "aud": "user",
         "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        get_settings().jwt_secret, algorithm="HS256",
    )
    assert client.get("/api/v1/me", headers=bearer(expired)).status_code == 401
    forged = jwt.encode(
        {"sub": "usr_admin", "role": "ADMIN", "aud": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        "another-secret-value-that-is-long-enough", algorithm="HS256",
    )
    assert client.get("/api/v1/admin/me", headers=bearer(forged)).status_code == 401


def test_token_claims(client):
    from core.config import get_settings

    token = user_token(client)
    claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], audience="user")
    assert claims["sub"] == "usr_consumer_a" and claims["role"] == "USER"
    assert 11.9 * 3600 < claims["exp"] - claims["iat"] <= 12 * 3600
    admin = jwt.decode(admin_token(client), get_settings().jwt_secret, algorithms=["HS256"], audience="admin")
    assert admin["role"] == "ADMIN"


def test_me_and_consents(client):
    headers = bearer(user_token(client, "consumer_b"))
    me = client.get("/api/v1/me", headers=headers).json()
    assert me == {
        "id": "usr_consumer_b", "email": "consumer.b@example.test", "displayName": "소비자 B",
        "hasPassword": True, "hasGoogle": False, "locale": "ko", "country": "US",
        "consents": {"personalization": True, "marketing": True, "experiment": True},
        "twinStatus": "DRAFT", "isDemo": True,
    }
    new = {"personalization": True, "marketing": False, "experiment": False}
    r = client.put("/api/v1/me/consents", json=new, headers=headers)
    assert r.status_code == 200 and r.json() == new
    assert client.get("/api/v1/me", headers=headers).json()["consents"] == new
    r = client.put("/api/v1/me/consents", json={"marketing": True}, headers=headers)
    assert r.status_code == 422
    client.put("/api/v1/me/consents", json={"personalization": True, "marketing": True, "experiment": True},
               headers=headers)


def test_admin_me(client):
    r = client.get("/api/v1/admin/me", headers=bearer(admin_token(client)))
    assert r.status_code == 200
    assert r.json() == {"id": "usr_admin", "displayName": "관리자", "brand": "가상 브랜드 가"}


def test_demo_login_default_persona(client):
    r = client.post("/api/v1/auth/demo-login")
    assert r.status_code == 200
    assert r.json()["user"]["id"] == "usr_consumer_a"
    r = client.post("/api/v1/auth/demo-login", json={"persona": "admin"})
    assert r.status_code == 422


def test_demo_login_disabled_is_404(client, monkeypatch):
    from core.config import get_settings

    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "false")
    get_settings.cache_clear()
    try:
        assert client.post("/api/v1/auth/demo-login").status_code == 404
        assert client.post("/api/v1/admin/auth/demo-login").status_code == 404
    finally:
        monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
        get_settings.cache_clear()


def test_method_not_allowed_is_405(client):
    for method, path in (("GET", "/api/v1/auth/login"), ("GET", "/api/v1/admin/auth/login"),
                         ("DELETE", "/api/v1/me/consents"), ("POST", "/healthz")):
        r = client.request(method, path)
        assert r.status_code == 405, (method, path)
        assert r.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_products(client):
    headers = bearer(user_token(client))
    items = client.get("/api/v1/products", headers=headers).json()["items"]
    assert sum(p["dataLabel"] == "SAMPLE" for p in items) == 11
    full = next((p for p in items if p["id"] == "prod_us_wb50"), None)
    assert full is not None and full["dataLabel"] == "REAL"
    assert {"id", "brand", "name", "category", "priceUsd", "volumeMl", "texture", "dataLabel"} <= set(items[0])
    sun = client.get("/api/v1/products?category=SUNSCREEN", headers=headers).json()["items"]
    assert [p["id"] for p in sun if p["dataLabel"] == "SAMPLE"] == [
        "prd_sun_a", "prd_sun_b", "prd_sun_c", "prd_sun_d", "prd_sun_e"]
    assert all(p["category"] == "SUNSCREEN" for p in sun)
    assert client.get("/api/v1/products/prd_cushion_a", headers=headers).status_code == 404
    real = client.get("/api/v1/products/prod_us_wb50", headers=headers).json()
    assert real["reviewCount"]["en"] == 0 and real["priceUsd"] > 0
    archive = client.get("/api/v1/products/prod_kaggle_P482693", headers=headers).json()
    assert archive["reviewCount"]["en"] == 4 and archive["dataLabel"] == "REAL"
    assert client.get("/api/v1/products?category=NOPE", headers=headers).status_code == 422

    detail = client.get("/api/v1/products/prd_set_sun_moist", headers=headers).json()
    assert [i["id"] for i in detail["setItems"]] == ["prd_sun_a", "prd_moist_a"]
    assert detail["promotions"][0]["id"] == "prm_set_sun_moist_15"
    assert detail["promotions"][0]["isExperiment"] is False
    sun_a = client.get("/api/v1/products/prd_sun_a", headers=headers).json()
    assert sun_a["priceUsd"] == 18.0 and sun_a["volumeMl"] == 50
    assert sun_a["reviewCount"]["ko"] + sun_a["reviewCount"]["en"] == 20
    assert client.get("/api/v1/products/prd_none", headers=headers).status_code == 404

    public = client.get("/api/v1/demo/products")
    assert public.status_code == 200 and public.json()["items"] == items
