from conftest import bearer, user_token


PATH = "/api/v1/me/brand-research-consent"


def test_brand_research_opt_in_is_explicit_and_personal(fresh_client, passwords):
    client = fresh_client
    me = client.post("/api/v1/auth/signup", json={
        "email": "research@example.test", "password": passwords["user"], "displayName": "Research tester",
        "consents": {"personalization": True, "marketing": True, "experiment": True},
    })
    assert me.status_code == 201
    headers = bearer(me.json()["token"])
    other_user = bearer(user_token(client, "consumer_b"))
    default = client.get(PATH, headers=headers).json()
    assert default["brand"] and default["granted"] is False
    grant = {**default, "granted": True}
    assert client.put(PATH, headers=headers, json=grant).json() == grant
    assert client.put(PATH, headers=headers, json=grant).json() == grant
    assert client.get(PATH, headers=other_user).json() == default
    assert client.put(PATH, headers=headers, json={"brand": "other-brand", "granted": True}).status_code == 409
    assert client.put(PATH, headers=headers, json={**default, "granted": "true"}).status_code == 422
    assert client.get(PATH, headers=headers).json() == grant
    general = {"personalization": True, "marketing": False, "experiment": False}
    assert client.put("/api/v1/me/consents", headers=headers, json=general).json() == general
    assert client.get(PATH, headers=headers).json() == grant
    assert client.put(PATH, headers=headers, json=default).json() == default
    assert client.get(PATH, headers=headers).json() == default
    assert client.get("/api/v1/me", headers=headers).json()["consents"] == general


def test_add_grants_to_existing_populated_schema(fresh_client):
    from sqlalchemy import text
    from conftest import admin_token
    from db.models import BrandResearchConsent
    from db.schema import init_db
    from db.session import get_engine

    headers = bearer(user_token(fresh_client))
    user_before = fresh_client.get("/api/v1/me", headers=headers).json()
    admin = bearer(admin_token(fresh_client))
    launch = fresh_client.post("/api/v1/admin/launch-tests", headers=admin, json={
        "concept": {"name": "기존 보습제", "category": "MOISTURIZER", "fullIngredients": "Water"},
    }).json()
    # Recreate the pre-upgrade table layout inside this test's disposable random schema.
    with get_engine().begin() as connection:
        BrandResearchConsent.__table__.drop(connection)
        connection.execute(text("UPDATE launch_tests SET plan = plan - 'researchBrand' WHERE id = :id"),
                           {"id": launch["id"]})
    init_db(catalog_reviews=False)
    assert fresh_client.get("/api/v1/me", headers=headers).json() == user_before
    choice = fresh_client.get(PATH, headers=headers).json()
    assert fresh_client.get(f"/api/v1/admin/launch-tests/{launch['id']}", headers=admin).json() == launch
    with get_engine().connect() as connection:
        assert connection.scalar(text("SELECT plan->>'researchBrand' FROM launch_tests WHERE id = :id"),
                                 {"id": launch["id"]}) == choice["brand"]
    assert choice["granted"] is False
    grant = {**choice, "granted": True}
    assert fresh_client.put(PATH, headers=headers, json=grant).json() == grant
    init_db(catalog_reviews=False)
    assert fresh_client.get(PATH, headers=headers).json() == grant


def test_untagged_launch_after_upgrade_requires_single_known_brand(fresh_client):
    from sqlalchemy import text
    from conftest import admin_token
    from db.schema import init_db
    from db.session import get_engine

    admin = bearer(admin_token(fresh_client))
    api = "/api/v1/admin/launch-tests"
    body = {"concept": {"name": "기존 보습제", "category": "MOISTURIZER", "fullIngredients": "Water"}}
    known, legacy = [fresh_client.post(api, headers=admin, json=body).json()["id"] for _ in range(2)]
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE launch_tests SET plan = plan - 'researchBrand' WHERE id = :id"), {"id": legacy})
    init_db(catalog_reviews=False)
    assert fresh_client.get(f"{api}/{legacy}", headers=admin).status_code == 200
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE launch_tests SET plan = plan - 'researchBrand' WHERE id = :id"), {"id": legacy})
        conn.execute(text("""UPDATE launch_tests SET plan = jsonb_set(plan, '{researchBrand}', '"another brand"')
                              WHERE id = :id"""), {"id": known})
    init_db(catalog_reviews=False)
    assert fresh_client.get(f"{api}/{legacy}", headers=admin).status_code == 404
    assert fresh_client.get(f"{api}/{known}", headers=admin).status_code == 404
