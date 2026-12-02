"""T-30: 라우팅과 정적 파일 (docs/02-기술-명세서.md 8절, docs/09-테스트-수용기준.md)."""

import pytest
from fastapi.testclient import TestClient

from main import create_app

USER_HTML = "<!doctype html><html><head><title>Trend Twin</title></head><body>user</body></html>"
ADMIN_HTML = "<!doctype html><html><head><title>Trend Twin Admin</title></head><body>admin</body></html>"


@pytest.fixture
def client(tmp_path):
    user = tmp_path / "user"
    admin = tmp_path / "admin"
    (user / "assets").mkdir(parents=True)
    (admin / "assets").mkdir(parents=True)
    (user / "index.html").write_text(USER_HTML, encoding="utf-8")
    (admin / "index.html").write_text(ADMIN_HTML, encoding="utf-8")
    (user / "assets" / "app.js").write_text("console.log('user')", encoding="utf-8")
    (admin / "assets" / "app.js").write_text("console.log('admin')", encoding="utf-8")
    return TestClient(create_app(static_dir=tmp_path))


def _assert_error(r, status, code):
    assert r.status_code == status
    assert r.headers["content-type"].startswith("application/json")
    body = r.json()
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["details"] == {}


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_unknown_api_is_json_404(client):
    _assert_error(client.get("/api/v1/none"), 404, "NOT_FOUND")
    _assert_error(client.post("/api/v1/none", json={}), 404, "NOT_FOUND")
    _assert_error(client.get("/api/other"), 404, "NOT_FOUND")


def test_admin_spa_fallback(client):
    for path in ("/admin", "/admin/", "/admin/lab/x"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.headers["content-type"].startswith("text/html")
        assert "Trend Twin Admin" in r.text


def test_user_spa_fallback(client):
    for path in ("/", "/pick", "/products/prd_sun_a"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.headers["content-type"].startswith("text/html")
        assert "<title>Trend Twin</title>" in r.text


def test_assets_are_served(client):
    assert client.get("/assets/app.js").text == "console.log('user')"
    assert client.get("/admin/assets/app.js").text == "console.log('admin')"


def test_admin_api_without_token_is_401(client):
    _assert_error(client.get("/api/v1/admin/dashboard"), 401, "UNAUTHENTICATED")


def test_demo_ping_not_hidden_by_spa(client):
    r = client.get("/api/v1/demo/ping")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_openapi_not_hidden_by_spa(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "paths" in r.json()
