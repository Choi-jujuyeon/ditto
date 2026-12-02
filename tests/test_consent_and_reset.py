"""T-02: marketing 동의를 끈 사용자의 신호는 집계에 없다. T-31: demo/reset 뒤에 T-13의 수치가 다시 나온다."""

from datetime import datetime, timezone

from conftest import admin_token, bearer, user_token

SUN_FIRST = "?category=SUNSCREEN&firstTimeBuyer=true"


def _summary(client, headers, query=""):
    r = client.get("/api/v1/admin/insights/summary" + query, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _counts(body):
    return {c["category"]: c["count"] for c in body["byCategory"]}


def _add_signal(signal_id, user_id, category):
    from db.models import Signal
    from db.session import session_scope

    with session_scope() as db:
        db.add(Signal(
            id=signal_id, user_id=user_id, product_id="prd_sun_a", kind="HOLD",
            text_original="A 선크림이 제 피부에 맞을지 몰라서 보류할게요.", lang="ko", category=category,
            classified_by="RULE", source="RECOMMENDATION_FEEDBACK", data_label="SAMPLE",
            created_at=datetime.now(timezone.utc),
        ))


def test_t02_marketing_off_excludes_signals(fresh_client):
    client = fresh_client
    admin = bearer(admin_token(client))
    base = _summary(client, admin, SUN_FIRST)
    assert base["denominator"] == 118 and _counts(base)["FIT_ANXIETY"] == 41

    # 소비자 A(미국, 선크림 첫 구매)가 보류 사유를 남긴 상황
    _add_signal("sig_t02_a", "usr_consumer_a", "FIT_ANXIETY")
    on = _summary(client, admin, SUN_FIRST)
    assert on["denominator"] == 119 and _counts(on)["FIT_ANXIETY"] == 42
    assert _summary(client, admin)["denominator"] == 313
    listed = client.get("/api/v1/admin/insights/signals" + SUN_FIRST + "&size=100&signalCategory=FIT_ANXIETY",
                        headers=admin).json()
    assert "D-0001" in {i["userAlias"] for i in listed["items"]}

    # 소비자 A 가 마케팅 동의를 끈다
    user = bearer(user_token(client, "consumer_a"))
    r = client.put("/api/v1/me/consents",
                   json={"personalization": True, "marketing": False, "experiment": True}, headers=user)
    assert r.status_code == 200 and r.json()["marketing"] is False

    off = _summary(client, admin, SUN_FIRST)
    assert off["denominator"] == 118
    assert _counts(off) == _counts(base)
    assert _summary(client, admin)["denominator"] == 312
    listed = client.get("/api/v1/admin/insights/signals" + SUN_FIRST + "&size=100&signalCategory=FIT_ANXIETY",
                        headers=admin).json()
    assert "D-0001" not in {i["userAlias"] for i in listed["items"]}
    assert listed["total"] == 41

    # 저장은 그대로 남아 있다 (집계에서만 빠진다)
    from db.models import Signal
    from db.session import session_scope

    with session_scope() as db:
        assert db.get(Signal, "sig_t02_a") is not None


def test_t31_reset_restores_t13(fresh_client):
    client = fresh_client
    admin = bearer(client.post("/api/v1/admin/auth/demo-login").json()["token"])

    from core.isolation import demo_scope
    from db.models import Consent, Signal, Twin
    from db.session import session_scope
    from services.accounts import create_user

    with session_scope() as db:
        registered = create_user(db, email="reset-test@example.test", display_name="Reset test")
        real_id = registered.id
        db.add(Twin(id="real_twin", user_id=real_id, status="CONFIRMED"))
    assert client.post("/api/v1/admin/demo/reset", headers=bearer(admin_token(client))).status_code == 403

    # 활동을 쌓고 시드 값을 흔든다
    with demo_scope():
        _add_signal("sig_t31_a", "usr_consumer_a", "PRICE")
    with demo_scope(), session_scope() as db:
        db.get(Signal, "sig_seed_0002").category = "OTHER"
        db.get(Signal, "sig_seed_0002").classified_by = "ADMIN"
        db.get(Consent, "usr_seed_0005").marketing = False
    user = bearer(client.post("/api/v1/auth/demo-login", json={"persona": "consumer_b"}).json()["token"])
    client.put("/api/v1/me/consents", json={"personalization": False, "marketing": False, "experiment": False},
               headers=user)
    changed = _summary(client, admin, SUN_FIRST)
    assert [c["count"] for c in changed["byCategory"]] != [41, 29, 19, 17, 12] or changed["denominator"] != 118

    r = client.post("/api/v1/admin/demo/reset", headers=admin)
    assert r.status_code == 200
    assert r.json() == {"ok": True}

    assert _summary(client, admin)["denominator"] == 312
    body = _summary(client, admin, SUN_FIRST)
    assert body["denominator"] == 118
    assert [(c["category"], c["count"]) for c in body["byCategory"]] == [
        ("FIT_ANXIETY", 41), ("ALREADY_OWNED", 29), ("PRICE", 19), ("MIN_ORDER_SHIPPING", 17), ("OTHER", 12),
    ]
    assert body["classifiedBy"] == {"model": 0, "rule": 118, "admin": 0}
    assert body["routine"] == {"ownsMoisturizer": 83, "layersBeforeSunscreen": 71}
    with demo_scope(), session_scope() as db:
        assert db.get(Signal, "sig_t31_a") is None
        assert db.get(Consent, "usr_consumer_b").marketing is True
    with session_scope() as db:
        assert db.get(Consent, real_id).personalization is True
        assert db.get(Twin, "real_twin").user_id == real_id

    # 데모 계정 토큰은 그대로 쓸 수 있다 (고정 ID)
    assert client.get("/api/v1/me", headers=user).status_code == 200
    # 감사 기록이 남는다
    from db.models import AuditLog

    with demo_scope(), session_scope() as db:
        assert db.query(AuditLog).filter(AuditLog.action == "DEMO_RESET").count() == 1


def test_reset_needs_admin_and_demo_login(fresh_client, monkeypatch):
    client = fresh_client
    assert client.post("/api/v1/admin/demo/reset").status_code == 401
    admin = bearer(admin_token(client))

    from core.config import get_settings

    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "false")
    get_settings.cache_clear()
    try:
        assert client.post("/api/v1/admin/demo/reset", headers=admin).status_code == 404
    finally:
        monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
        get_settings.cache_clear()
