from fastapi.testclient import TestClient

from main import create_app


def _static(tmp_path):
    for name, title in (("user", "Trend Twin"), ("admin", "Trend Twin Admin")):
        root = tmp_path / name
        (root / "assets").mkdir(parents=True)
        (root / "index.html").write_text(
            f"<!doctype html><html><head><title>{title}</title></head><body></body></html>",
            encoding="utf-8",
        )
    return tmp_path


def test_healthz():
    client = TestClient(create_app(static_dir=None))
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_root_returns_html_when_static_exists(tmp_path):
    client = TestClient(create_app(static_dir=_static(tmp_path)))
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "<title>Trend Twin</title>" in r.text


def test_root_without_static_is_json_404(tmp_path):
    # 정적 폴더가 없으면 3, 4단계를 건너뛴다. 오류 없이 문서 형식의 404를 돌려준다
    client = TestClient(create_app(static_dir=tmp_path / "none"))
    r = client.get("/")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_demo_ping():
    client = TestClient(create_app(static_dir=None))
    r = client.get("/api/v1/demo/ping")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_openapi():
    client = TestClient(create_app(static_dir=None))
    r = client.get("/openapi.json")
    assert r.status_code == 200
    body = r.json()
    assert "openapi" in body and "paths" in body
    assert "/api/v1/demo/ping" in body["paths"]
