"""사전 테스트의 샘플 포함 적합도 평가. 기준: docs/09 T-50, docs/05 10절."""

from conftest import admin_token, bearer
from test_launch_brand_survey import CONCEPT, LAUNCH, checked, onboard, set_grant

FRAGRANCE = {"name": "t", "category": "MOISTURIZER", "keyIngredients": ["Niacinamide", "Fragrance"], "priceUsd": 28}


def _create(client, admin, concept):
    return checked(client.post(LAUNCH, headers=admin, json={"concept": concept, "surveyPanelOnly": True}), 201)


def test_t50_no_consented_twins_falls_back_to_samples(client):
    admin = bearer(admin_token(client))
    draft = _create(client, admin, FRAGRANCE)
    plan = draft["plan"]
    assert plan["surveyPanelOnly"] is False and plan["sampleFallback"] is True
    assert plan["fitTwins"]["sample"] > 0 and plan["fitTwins"]["real"] == 0
    assert plan["eligibleSurveyTwins"] == 0

    path = f"{LAUNCH}/{draft['id']}"
    stage = checked(client.post(f"{path}/decision", headers=admin, json={"expectedVersion": 0, "stage": "PLAN", "action": "APPROVE"}))
    fit = stage["plan"]["fitTwins"]
    assert stage["plan"]["sampleFallback"] is True
    assert stage["result"]["evaluated"] == fit["real"] + fit["sample"] > 0
    assert stage["result"]["twins"] == fit
    assert stage["survey"]["panel"]["validCount"] == 0
    assert len(stage["proposal"]["changes"]) >= 1

    done = checked(client.post(f"{path}/decision", headers=admin, json={"expectedVersion": 1, "stage": "PROPOSAL", "action": "APPROVE"}))
    comparison = done["comparison"]
    assert comparison is not None
    assert {"improved", "unchanged", "worsened"} <= set(comparison)


def test_t50_plan_revise_keeps_fallback(client):
    admin = bearer(admin_token(client))
    draft = _create(client, admin, FRAGRANCE)
    path = f"{LAUNCH}/{draft['id']}"
    stage = checked(client.post(f"{path}/decision", headers=admin,
                                json={"expectedVersion": 0, "stage": "PLAN", "action": "REVISE", "plan": draft["plan"]}))
    assert stage["plan"]["sampleFallback"] is True and stage["plan"]["surveyPanelOnly"] is False
    fit = stage["plan"]["fitTwins"]
    assert stage["result"]["evaluated"] == fit["real"] + fit["sample"]


def test_t50_five_consented_twins_keep_panel_only(fresh_client):
    client = fresh_client
    admin = bearer(admin_token(client))
    for i in range(5):
        set_grant(client, onboard(client, avoids_fragrance=i % 2 == 0), True)
    draft = checked(client.post(LAUNCH, headers=admin, json={"concept": CONCEPT, "surveyPanelOnly": True}), 201)
    plan = draft["plan"]
    assert plan["surveyPanelOnly"] is True and plan["sampleFallback"] is False
    assert plan["fitTwins"] == {"real": 5, "sample": 0}
    stage = checked(client.post(f"{LAUNCH}/{draft['id']}/decision", headers=admin,
                                json={"expectedVersion": 0, "stage": "PLAN", "action": "APPROVE"}))
    assert stage["plan"]["sampleFallback"] is False
    assert stage["result"]["twins"] == {"real": 5, "sample": 0}
