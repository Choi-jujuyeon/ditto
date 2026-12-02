"""Consent and sample-data boundaries in disposable fixture schemas."""

from datetime import datetime, timezone

import pytest

from conftest import admin_token, bearer, user_token


def test_mounted_demo_routes_use_demo_namespace():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.isolation import DemoIsolationMiddleware, in_demo_scope

    api = FastAPI()
    api.add_middleware(DemoIsolationMiddleware)

    @api.get("/api/v1/demo/ping")
    @api.get("/api/v1/admin/auth/demo-login")
    @api.get("/api/v1/auth/config")
    def namespace():
        return {"demo": in_demo_scope()}

    gateway = FastAPI()
    gateway.mount("/shop", api)
    with TestClient(gateway) as client:
        assert client.get("/shop/api/v1/demo/ping").json() == {"demo": True}
        assert client.get("/shop/api/v1/admin/auth/demo-login").json() == {"demo": True}
        assert client.get("/shop/api/v1/auth/config").json() == {"demo": False}


def test_schema_names_cannot_overlap_or_be_truncated(monkeypatch):
    from dataclasses import replace

    from core.config import get_settings
    from core.isolation import demo_scope
    from db import schema

    settings = replace(get_settings(), schema_version="v3_demo")
    monkeypatch.setattr(schema, "get_settings", lambda: settings)
    assert schema.schema_name() == "tt_v3_demo"
    settings = replace(settings, schema_version="v3")
    with demo_scope():
        assert schema.schema_name() == "ttdemo_v3"
        settings = replace(settings, schema_version="v" * 56)
        assert len(schema.schema_name()) == 63
        settings = replace(settings, schema_version="v" * 57)
        with pytest.raises(ValueError):
            schema.schema_name()
    settings = replace(settings, schema_version="v" * 61)
    for demo in (False, True):
        with demo_scope(demo), pytest.raises(ValueError):
            schema.schema_name()


def test_old_panel_membership_obeys_current_consent(fresh_client):
    from db.models import Consent, PanelMember, TwinCriterion
    from db.session import session_scope
    from services.panels import get_panel, panel_out, run_members

    with session_scope() as db:
        db.add(PanelMember(id="test-member", panel_id="pnl_default", kind="REAL_VALIDATED",
                           twin_id="twn_consumer_a", holdout_total=4, holdout_match=3))
        db.flush()
        assert "test-member" in {m.id for m in run_members(db, "pnl_default")}
        db.get(Consent, "usr_consumer_a").marketing = False
        db.get(TwinCriterion, "crt_a_owned").value = ["new preference"]
        db.flush()
        assert "test-member" not in {m.id for m in run_members(db, "pnl_default")}
        detail = panel_out(db, get_panel(db, "pnl_default"))
        assert detail.real_validated == 0 and detail.demo_persona > 0
        assert all(m.id != "test-member" for m in detail.members)


def test_reclassification_needs_current_consent(fresh_client):
    from db.models import Consent, Signal
    from db.session import session_scope

    with session_scope() as db:
        prior = db.get(Signal, "sig_seed_0001").category
        db.get(Consent, "usr_seed_0001").marketing = False
    result = fresh_client.patch("/api/v1/admin/insights/signals/sig_seed_0001",
                                json={"category": "OTHER"}, headers=bearer(admin_token(fresh_client)))
    assert result.status_code == 404
    with session_scope() as db:
        assert db.get(Signal, "sig_seed_0001").category == prior


def test_recommendations_and_review_matches_skip_personal_history(fresh_client, monkeypatch):
    from services import matched_reviews, recommend

    def unexpected(*args, **kwargs):
        raise AssertionError("personal history was read")

    monkeypatch.setattr(recommend.twin_service, "criteria_for_user", unexpected)
    monkeypatch.setattr(recommend, "routine_rows", unexpected)
    monkeypatch.setattr(matched_reviews, "criteria_for_user", unexpected)
    monkeypatch.setattr(matched_reviews, "routine_rows", unexpected)
    monkeypatch.setattr(matched_reviews, "_helpful_scores", unexpected)
    rankings = []
    for persona in ("consumer_a", "consumer_b"):
        headers = bearer(user_token(fresh_client, persona))
        response = fresh_client.put("/api/v1/me/consents", headers=headers,
                                    json={"personalization": False, "marketing": True, "experiment": True})
        assert response.status_code == 200
        picks = fresh_client.post("/api/v1/recommendations", headers=headers, json={"category": "SUNSCREEN"})
        assert picks.status_code == 201
        rankings.append([i["product"]["id"] for i in picks.json()["items"]])
        reviews = fresh_client.get("/api/v1/products/prd_sun_a/reviews/matched", headers=headers)
        assert reviews.status_code == 200
        chat = fresh_client.post("/api/v1/twin/chat", headers=headers, json={"message": "Compare these products"})
        assert chat.status_code == 403 and chat.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert rankings[0] and rankings[0] == rankings[1]


def test_public_insights_only_publish_fixture_quotes(fresh_client):
    from api.demo import demo_admin_insights
    from api.demo_admin import trends_preview
    from db.models import Consent, Signal, Twin, TwinCriterion
    from db.session import session_scope
    from services import accounts, insights, trends

    with session_scope() as db:
        real = accounts.create_user(db, email="mixed@example.test", display_name="Fixture shopper")
        real.first_time_categories = ["SUNSCREEN"]
        db.get(Consent, real.id).marketing = True
        db.add(Twin(id="real-mixed-twin", user_id=real.id, status="CONFIRMED"))
        db.flush()
        db.add(TwinCriterion(id="real-mixed-skin", twin_id="real-mixed-twin", key="skin_type",
                             value="dry", confirmed=True, active=True))
        db.add(Signal(id="real-entry", user_id=real.id, kind="HOLD", category="PRICE",
                      source="RECOMMENDATION_FEEDBACK", data_label="REAL", classified_by="RULE",
                      lang="en", text_original="Actual shopper response", created_at=datetime.now(timezone.utc)))
        db.add(Signal(id="manual-demo-entry", user_id="usr_consumer_a", kind="HOLD", category="PRICE",
                      source="RECOMMENDATION_FEEDBACK", data_label="SAMPLE", classified_by="RULE",
                      lang="en", text_original="Synthetic visitor comment", created_at=datetime.now(timezone.utc)))
        db.get(Signal, "sig_seed_0001").text_original = "Changed fixture text"
        db.flush()
        private = insights.summarize(db, insights.SUNSCREEN_FIRST_TIME)
        public = demo_admin_insights(db)
        assert private.denominator == public.denominator + 2 and public.data_labels.real == 0
        quotes = [q for c in public.by_category for q in c.sample_quotes]
        assert quotes and {"Synthetic visitor comment", "Changed fixture text", "Actual shopper response"}.isdisjoint(quotes)
        assert trends.build(db).twins.real == 1
        assert trends_preview(db).twins.real == 0


def test_public_twin_uses_immutable_fixture_profile(fresh_client):
    from core.isolation import demo_scope
    from db.models import Twin
    from db.session import session_scope

    with demo_scope(), session_scope() as db:
        db.get(Twin, "twn_consumer_a").summary = "A visitor's test preference"
    demo_user = fresh_client.post("/api/v1/auth/demo-login").json()["token"]
    assert fresh_client.get("/api/v1/twin", headers=bearer(demo_user)).json()["summary"] == "A visitor's test preference"
    public = fresh_client.get("/api/v1/demo/twin")
    assert public.status_code == 200
    assert public.json()["summary"] != "A visitor's test preference"


def test_public_offers_use_seed_copy(fresh_client):
    from core.isolation import demo_scope
    from db.models import CompetitorOffer
    from db.session import session_scope

    path = "/api/v1/demo/admin/competitor-offers"
    before = fresh_client.get(path)
    assert before.status_code == 200 and before.json()["items"]
    with demo_scope(), session_scope() as db:
        db.get(CompetitorOffer, "off_sokoglam_welcome").benefit_text = "Draft offer"
    after = fresh_client.get(path)
    assert after.status_code == 200 and after.json() == before.json()


def test_restart_refuses_non_fixture_accounts_inside_demo_schema(fresh_client):
    from core.isolation import demo_scope
    from db.models import User
    from db.schema import init_db
    from db.session import session_scope

    with demo_scope():
        with session_scope() as db:
            db.add(User(id="outside-seed", role="USER", data_label="SAMPLE"))
        with pytest.raises(RuntimeError, match="outside the seed fixtures"):
            init_db(catalog_reviews=False)
        with session_scope() as db:
            assert db.get(User, "outside-seed") is not None
