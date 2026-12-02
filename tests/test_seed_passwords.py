"""시드 계정의 비밀번호를 나중에 정해도 반영된다 (db.seed.sync_account_passwords)."""
from core.config import get_settings
from core.security import verify_password
from db import models
from db.seed import sync_account_passwords
from db.session import session_scope


def test_sync_sets_and_keeps_passwords(client, monkeypatch):
    monkeypatch.setenv("SEED_USER_PASSWORD", "demo-user-pass-1")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "demo-admin-pass-1")
    get_settings.cache_clear()
    try:
        with session_scope() as s:
            assert sync_account_passwords(s) >= 2
        with session_scope() as s:
            assert verify_password("demo-user-pass-1", s.get(models.User, "usr_consumer_a").password_hash)
            assert verify_password("demo-admin-pass-1", s.get(models.User, "usr_admin").password_hash)
            assert sync_account_passwords(s) == 0  # 같으면 다시 쓰지 않는다
        r = client.post("/api/v1/auth/login", json={"email": "consumer.a@example.test", "password": "demo-user-pass-1"})
        assert r.status_code == 200
        r = client.post("/api/v1/admin/auth/login", json={"email": "admin@example.test", "password": "demo-admin-pass-1"})
        assert r.status_code == 200
    finally:
        monkeypatch.delenv("SEED_USER_PASSWORD")
        monkeypatch.delenv("SEED_ADMIN_PASSWORD")
        get_settings.cache_clear()
