"""시연용 설문 패널: 켜면 조사에 동의한 Twin 이 생겨 출시 전 설문이 돌아간다 (db.seed.seed_demo_panel)."""
from db import models
from db.seed import DEMO_PANEL_SIZE, seed_demo_panel
from db.session import session_scope
from core.isolation import demo_scope


def _admin(client):
    return {"Authorization": "Bearer " + client.post("/api/v1/admin/auth/demo-login", json={}).json()["token"]}


def test_demo_panel_makes_survey_twins(client):
    h = _admin(client)
    body = {"concept": {"name": "t", "category": "MOISTURIZER", "keyIngredients": ["Niacinamide"], "priceUsd": 28},
            "surveyPanelOnly": False}
    assert client.post("/api/v1/admin/launch-tests", json=body, headers=h).json()["plan"]["eligibleSurveyTwins"] == 0
    try:
        with demo_scope(), session_scope() as s:  # 관리자 데모 로그인은 데모 스키마를 쓴다
            assert seed_demo_panel(s) == DEMO_PANEL_SIZE
            assert seed_demo_panel(s) == DEMO_PANEL_SIZE  # 다시 불러도 같다
        with demo_scope(), session_scope() as s:  # 관리자 데모 로그인은 데모 스키마를 쓴다
            users = s.query(models.User).filter(models.User.id.like("usr_panel_%")).all()
            assert len(users) == DEMO_PANEL_SIZE
            assert all(u.email.endswith("@panel.example.test") for u in users)
        made = client.post("/api/v1/admin/launch-tests", json=body, headers=h).json()
        assert made["plan"]["eligibleSurveyTwins"] > 0
        done = client.post(f"/api/v1/admin/launch-tests/{made['id']}/decision",
                           json={"expectedVersion": len(made["decisions"]), "stage": "PLAN", "action": "APPROVE"}, headers=h).json()
        assert len(done["survey"]["responses"]) > 0
    finally:
        with demo_scope(), session_scope() as s:  # 다른 테스트의 수(샘플 312명)를 건드리지 않게 지운다. 참조하는 표부터
            twin_ids = [t.id for t in s.query(models.Twin).filter(models.Twin.user_id.like("usr_panel_%"))]
            s.query(models.TwinCriterion).filter(models.TwinCriterion.twin_id.in_(twin_ids)).delete(synchronize_session=False)
            for model in (models.Twin, models.RoutineItem, models.Consent, models.BrandResearchConsent):
                s.query(model).filter(model.user_id.like("usr_panel_%")).delete(synchronize_session=False)
            s.query(models.User).filter(models.User.id.like("usr_panel_%")).delete(synchronize_session=False)
