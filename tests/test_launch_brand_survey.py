"""Consumer research grants and sourced survey results through the CMO screen's launch API."""

import json
import secrets
from uuid import uuid4

from conftest import admin_token, bearer


CONCEPT = {
    "name": "라이트 보습 젤 크림",
    "category": "MOISTURIZER",
    "texture": "light",
    "finish": "촉촉",
    "scent": "floral",
    "fullIngredients": "Water, Glycerin, Panthenol, Fragrance",
    "keyIngredients": ["Panthenol"],
    "priceUsd": 24,
    "volumeMl": 50,
}

GRANT = "/api/v1/me/brand-research-consent"
LAUNCH = "/api/v1/admin/launch-tests"


def checked(response, expected=200):
    assert response.status_code == expected, (response.request.url.path, response.status_code)
    return response.json()


def onboard(client, *, budget=30, avoids_fragrance=False, confirmed=True):
    session = checked(client.post("/api/v1/auth/signup", json={
        "email": f"survey-{uuid4().hex}@example.test", "password": secrets.token_urlsafe(18),
        "displayName": "Survey test user",
    }), 201)
    headers = bearer(session["token"])
    assert session["user"]["consents"]["marketing"] is False
    checked(client.post("/api/v1/twin/bootstrap", headers=headers, json={
        "texture": "light", "budgetUsd": budget,
        "avoidIngredients": ["Fragrance"] if avoids_fragrance else [],
        "firstTimeCategories": ["MOISTURIZER", "SUNSCREEN"],
    }), 201)
    if confirmed:
        checked(client.post("/api/v1/twin/confirm", headers=headers))
    return headers


def set_grant(client, headers, granted):
    state = checked(client.get(GRANT, headers=headers))
    saved = checked(client.put(GRANT, headers=headers, json={"brand": state["brand"], "granted": granted}))
    assert saved["granted"] is granted


def approve_launch(client, admin, concept=CONCEPT):
    draft = checked(client.post(LAUNCH, headers=admin, json={"concept": concept, "surveyPanelOnly": True}), 201)
    assert draft["survey"] is None
    path = f"{LAUNCH}/{draft['id']}"
    decision = checked(client.post(f"{path}/decision", headers=admin, json={"expectedVersion": 0, "stage": "PLAN", "action": "APPROVE"}))
    detail = checked(client.get(path, headers=admin))
    assert detail["survey"] == decision["survey"]
    return path, detail


def test_screen_survey_uses_brand_grants_and_archived_reviews(fresh_client):
    client = fresh_client
    admin = bearer(admin_token(client))
    marketing_only = onboard(client)
    checked(client.put("/api/v1/me/consents", headers=marketing_only, json={
        "personalization": True, "marketing": True, "experiment": True,
    }))
    draft_only = onboard(client, confirmed=False)
    set_grant(client, draft_only, True)
    _, initial = approve_launch(client, admin)
    assert initial["plan"]["eligibleSurveyTwins"] == 0
    # 동의한 실제 Twin 이 5명 미만이면 샘플 포함 방식으로 내려간다(docs/09 T-50). 설문은 그래도 실제 사용자만 받는다
    assert initial["plan"]["sampleFallback"] is True and initial["plan"]["surveyPanelOnly"] is False
    assert initial["status"] == "WAITING_PROPOSAL" and initial["result"]["twins"]["real"] == 0
    assert initial["survey"]["panel"]["invitedCount"] == 0
    assert initial["survey"]["totalScore"] is None

    enrolled = [onboard(client, avoids_fragrance=i % 2 == 0, budget=18 if i == 1 else 32) for i in range(5)]
    for user in enrolled:
        set_grant(client, user, True)
    draft = checked(client.post(LAUNCH, headers=admin, json={"concept": CONCEPT, "surveyPanelOnly": True}), 201)
    assert draft["plan"]["eligibleSurveyTwins"] == 5
    set_grant(client, enrolled[0], False)
    plan_update = checked(client.post(f"{LAUNCH}/{draft['id']}/decision", headers=admin,
                                      json={"expectedVersion": 0, "stage": "PLAN", "action": "APPROVE"}))
    assert plan_update["plan"]["eligibleSurveyTwins"] == plan_update["survey"]["panel"]["invitedCount"] == 4
    set_grant(client, enrolled[0], True)
    path, detail = approve_launch(client, admin)
    survey = detail["survey"]
    assert survey["status"] == "completed"
    assert survey["panel"]["invitedCount"] == survey["panel"]["validCount"] == 5
    assert detail["result"]["twins"] == {"real": 5, "sample": 0}
    assert all(c["because"]["count"] <= 5 for c in detail["proposal"]["changes"])
    assert survey["trend"]["eligibleTaggedReviews"] == survey["trend"]["matchedUniqueReviews"] == 4
    assert survey["sources"]["reviewCount"] == 4
    assert survey["sources"]["reviewMarket"] is None
    examples = survey["sources"]["reviewExamples"]
    assert examples and all(row["recordNumber"] in range(1, 5) for row in examples)
    assert all(row["sourceFile"] == "reviews_0-250.csv" for row in examples)
    assert 0 <= survey["totalScore"] <= 100
    assert survey["agentMode"] == "profile_rules"
    responses = survey["responses"]
    assert [row["ordinal"] for row in responses] == list(range(1, 6))
    assert all(row["mode"] == "profile_rules" for row in responses)
    assert len({row["rating"] for row in responses}) > 1
    assert any(row["hesitationReason"] and row["suggestedChange"] for row in responses)
    assert any(row["buyReason"] for row in responses)
    assert survey["explanations"] and survey["improvements"]
    evidence = {row["evidenceId"]: row for row in survey["evidence"]}
    assert {row["source"] for row in evidence.values()} == {"agent_survey", "internal_trend"}
    for finding in [*survey["explanations"], *survey["improvements"]]:
        assert finding["evidenceIds"] and all(key in evidence for key in finding["evidenceIds"])
    public = json.dumps(survey, ensure_ascii=False)
    assert "@example.test" not in public and "usr_" not in public and "twn_" not in public

    # The same five users remain eligible for sunscreen, whose local catalog fixture has no archival reviews.
    _, sunscreen = approve_launch(client, admin, {**CONCEPT, "category": "SUNSCREEN"})
    no_reviews = sunscreen["survey"]
    assert no_reviews["panel"]["validCount"] == 5 and no_reviews["panel"]["score"] is not None
    assert no_reviews["totalScore"] is None and no_reviews["trend"]["score"] is None
    assert no_reviews["insufficiencyReasons"]

    set_grant(client, enrolled[0], False)
    revised = checked(client.post(f"{path}/decision", headers=admin, json={"expectedVersion": 1, "stage": "PROPOSAL", "action": "APPROVE"}))
    assert revised["survey"] == survey
    assert revised["revisedSurvey"]["panel"]["invitedCount"] == 4
    assert revised["revisedResult"]["twins"] == {"real": 4, "sample": 0}
    assert len(revised["revisedSurvey"]["responses"]) == 4
    assert revised["revisedSurvey"]["totalScore"] is None
    assert "INSUFFICIENT_VALID_AGENTS" in revised["revisedSurvey"]["insufficiencyReasons"]
    assert checked(client.get(path, headers=admin))["revisedSurvey"] == revised["revisedSurvey"]

    # Older reports contained only totals. GET must preserve those without generating synthetic interviews.
    from sqlalchemy import text
    from db.session import session_scope

    with session_scope() as db:
        db.execute(text("UPDATE launch_tests SET result = result #- '{survey,responses}' WHERE id = :id"),
                   {"id": detail["id"]})
    old = checked(client.get(path, headers=admin))["survey"]
    assert old == {**survey, "responses": []}


def test_fit_changes_and_survey_use_the_same_capped_panel(fresh_client, monkeypatch):
    from core.ratelimit import SIGNUP, auth_limiter

    client = fresh_client
    admin = bearer(admin_token(client))
    # TestClient uses one IP for all 51 consumers.
    monkeypatch.setattr(auth_limiter(client.app, SIGNUP), "limit", 51)
    for _ in range(51):
        set_grant(client, onboard(client, avoids_fragrance=True), True)
    draft = checked(client.post(LAUNCH, headers=admin, json={"concept": CONCEPT, "surveyPanelOnly": True}), 201)
    assert draft["plan"]["eligibleSurveyTwins"] == 50
    assert max(item["count"] for item in draft["plan"]["trendItems"]) == 50
    path = f"{LAUNCH}/{draft['id']}"
    stage = checked(client.post(f"{path}/decision", headers=admin, json={
        "expectedVersion": 0, "stage": "PLAN", "action": "REVISE", "plan": {**draft["plan"], "surveyPanelOnly": False},
    }))
    assert stage["plan"]["surveyPanelOnly"] is True
    assert stage["result"]["evaluated"] == 50
    assert stage["proposal"]["changes"] and all(c["because"]["count"] <= 50 for c in stage["proposal"]["changes"])
    revision = checked(client.post(f"{path}/decision", headers=admin, json={"expectedVersion": 1, "stage": "PROPOSAL", "action": "APPROVE"}))
    assert revision["revisedResult"]["evaluated"] == 50
    stored = checked(client.get(path, headers=admin))
    for key, returned in (("survey", stage), ("revisedSurvey", revision)):
        survey = stored[key]
        assert survey == returned[key]
        assert survey["sources"]["eligibleTwinCount"] == 51
        assert survey["sources"]["panelLimit"] == survey["panel"]["invitedCount"] == len(survey["responses"]) == 50


def test_revised_formula_removes_only_the_selected_declaration():
    from schemas.launch import ConceptChange, ProductConcept
    from services.launch_tests import apply_changes

    concept = ProductConcept.model_validate({**CONCEPT, "fullIngredients": "Water,Fragrance,1,2-Hexanediol"})
    change = ConceptChange.model_validate({
        "id": "REMOVE:fullIngredients:Fragrance", "field": "fullIngredients", "op": "REMOVE", "value": "Fragrance",
        "because": {"key": "avoid_ingredient", "value": "Fragrance", "count": 3},
    })
    assert apply_changes(concept, [change]).full_ingredients == "Water, 1,2-Hexanediol"
