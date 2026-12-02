import csv
import gzip
import hashlib
import json
import os
import secrets
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

# app/main.py 를 "import main" 으로 불러올 수 있게 한다
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

# 테스트 안에서만 쓰는 임의 값. 파일이나 로그에 남기지 않는다
TEST_PASSWORDS = {"user": secrets.token_urlsafe(18), "admin": secrets.token_urlsafe(18)}
_ENV_KEYS = (
    "SCHEMA_VERSION", "SEED_USER_PASSWORD", "SEED_ADMIN_PASSWORD", "JWT_SECRET", "LLM_MODE",
    "DEMO_LOGIN_ENABLED", "DEMO_PUBLIC_ENABLED", "SEED_ON_START", "GOOGLE_CLIENT_ID",
)


@pytest.fixture(scope="session", autouse=True)
def small_catalog(tmp_path_factory):
    """Exercise the production COPY format in the disposable test schemas."""
    from db import catalog

    path = tmp_path_factory.mktemp("catalog")
    archive = "prod_kaggle_P482693"
    public = "kaggle_reviews.csv.gz"
    private = "kaggle_review_text.local.csv.gz"
    with gzip.open(path / public, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(catalog.REVIEW_HEADER.split(","))
        for n in range(1, 5):
            writer.writerow([f"kg_test_{n}", archive, n + 1, "combination" if n % 2 else "dry",
                             "2023-02-20", "true", "reviews_0-250.csv", n, "hydration", "en"])
    d = {"id": archive, "name": "Test historical cream", "brand": "Test", "category": "MOISTURIZER",
         "price_usd": 35, "full_ingredients": "Water, Glycerin", "data_label": "REAL", "key_ingredients": [],
         "source_url": "https://example.test/archive", "evidence": {"price_as_of": "2023-03"}}
    config = {"attribution": {"url": "https://example.test/test-dataset"},
              "products": [d, {**d, "id":"prod_us_wb50", "name":"Test current cream",
                               "evidence":{"historical_product_id":archive}}],
              "manifest": {"format_version":2, "review_file":public, "review_count":4,
                           "review_sha256":hashlib.sha256((path / public).read_bytes()).hexdigest(),
                           "text_file":private, "text_count":0, "text_sha256":""}}
    (path / "kaggle_catalog.json").write_text(json.dumps(config), encoding="utf-8")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(catalog, "SEED_DIR", path)
        yield path


@pytest.fixture
def private_catalog(small_catalog, monkeypatch):
    from db import catalog

    manifest = catalog.read_catalog(small_catalog)["manifest"]
    path = small_catalog / manifest["text_file"]
    def write(rows):
        with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "text_original"])
            writer.writerows(rows)
        monkeypatch.setitem(manifest, "text_count", len(rows))
        monkeypatch.setitem(manifest, "text_sha256", hashlib.sha256(path.read_bytes()).hexdigest())
        return path
    try:
        yield write
    finally:
        path.unlink(missing_ok=True)


@contextmanager
def _fresh_schema():
    """새 스키마 tt_t<임의 값>에서 테이블과 시드부터 시작하는 TestClient. 끝나면 그 스키마만 지운다."""
    if not os.environ.get("DATABASE_URL"):
        pytest.skip("DATABASE_URL 이 없어 DB 테스트를 건너뛴다")

    from fastapi.testclient import TestClient

    from core.config import get_settings
    from db.schema import drop_schema, init_db
    from db.session import dispose_engines

    saved = {k: os.environ.get(k) for k in _ENV_KEYS}
    version = "t" + secrets.token_hex(5)
    os.environ.update({
        "SCHEMA_VERSION": version,
        "SEED_USER_PASSWORD": TEST_PASSWORDS["user"],
        "SEED_ADMIN_PASSWORD": TEST_PASSWORDS["admin"],
        "JWT_SECRET": saved["JWT_SECRET"] or secrets.token_urlsafe(32),
        "LLM_MODE": "mock",
        "GOOGLE_CLIENT_ID": "",
        "DEMO_LOGIN_ENABLED": "true",
        "DEMO_PUBLIC_ENABLED": "true",
        "SEED_ON_START": "true",
    })
    get_settings.cache_clear()
    try:
        from main import create_app

        init_db()  # 실패하면 여기서 바로 드러나게 lifespan 보다 먼저 부른다
        with TestClient(create_app(static_dir=None)) as client:
            yield client
    finally:
        try:
            drop_schema(f"ttdemo_{version}")
            drop_schema(f"tt_{version}")
        finally:
            dispose_engines()
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            get_settings.cache_clear()


@pytest.fixture(scope="module")
def client():
    """모듈 안에서 같이 쓰는 시드 그대로의 DB. 자료를 바꾸는 테스트는 fresh_client 를 쓴다."""
    with _fresh_schema() as c:
        yield c


@pytest.fixture
def fresh_client():
    with _fresh_schema() as c:
        yield c


@pytest.fixture
def passwords():
    return dict(TEST_PASSWORDS)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def user_token(client, persona: str = "consumer_a") -> str:
    account = {"consumer_a": "consumer.a@example.test", "consumer_b": "consumer.b@example.test"}[persona]
    r = client.post("/api/v1/auth/login", json={"email": account, "password": TEST_PASSWORDS["user"]})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def admin_token(client) -> str:
    r = client.post("/api/v1/admin/auth/login",
                    json={"email": "admin@example.test", "password": TEST_PASSWORDS["admin"]})
    assert r.status_code == 200, r.text
    return r.json()["token"]
