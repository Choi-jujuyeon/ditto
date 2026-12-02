"""시드 로더와 테이블 (docs/03 3절, 5절). 수량, 고정 ID, 나눠 넣는 규칙, 여러 번 실행해도 같은 결과."""

import re
from db import catalog as catalog_files

import pytest
from sqlalchemy import delete, func, inspect, select, text

EXPECTED_ROWS = {
    "audit_logs": 1,
    "users": 315,
    "consents": 315,
    "products": 11,
    "reviews": 136,
    "promotions": 6,
    "competitors": 5,
    "competitor_offers": 5,
    # 샘플 Twin 312명과 그 기준 1225개(+ 예산 기준 158개), 추천 선택 96건과 그중 고른 69건의 ACCEPT 신호(M8, docs/03 5절)
    "twins": 2 + 312,
    "twin_criteria": 9 + 1225 + 158,
    "recommendations": 96,
    "routine_items": 842,
    "panels": 1,
    "panel_members": 12,
    "validation_questions": 16,
    "signals": 312 + 69,
}

ALL_TABLES = {
    "brand_research_consents",
    "users", "consents", "products", "reviews", "promotions", "review_feedback", "twins", "twin_criteria",
    "routine_items", "conversations", "messages", "validation_questions", "validation_sessions",
    "validation_items", "twin_tests", "recommendations", "signals", "competitors", "competitor_offers",
    "competitor_changes", "panels", "panel_members", "missions", "mission_steps", "strategies",
    "simulation_results", "experiments", "experiment_exposures", "agent_traces", "llm_calls", "eval_runs",
    "audit_logs", "launch_tests",
}


def _row_counts(db):
    from db import models

    return {
        t.name: db.scalar(select(func.count()).select_from(t))
        for t in models.Base.metadata.sorted_tables
    }


def test_all_tables_in_schema(client):
    from db.schema import schema_name
    from db.session import get_engine

    with get_engine().connect() as conn:
        tables = set(inspect(conn).get_table_names(schema=schema_name()))
        assert tables == ALL_TABLES
        cols = {c["name"] for c in inspect(conn).get_columns("reviews", schema=schema_name())}
        assert "embedding" in cols and "created_at" in cols
        dim = conn.execute(text(
            "SELECT atttypmod FROM pg_attribute WHERE attrelid = to_regclass(:t) AND attname = 'embedding'"
        ), {"t": f"{schema_name()}.reviews"}).scalar()
        assert dim == 1536
        for table in ALL_TABLES:
            names = {c["name"] for c in inspect(conn).get_columns(table, schema=schema_name())}
            assert "created_at" in names, table


def test_seed_counts(client):
    from db.models import Product, Review
    from db.session import session_scope

    catalog = catalog_files.read_catalog(catalog_files.SEED_DIR)
    with session_scope() as db:
        counts = _row_counts(db)
        for model in (Product, Review):
            name = model.__tablename__
            real_ids = set(db.scalars(select(model.id).where(model.data_label == "REAL")))
            if name == "products":
                assert real_ids == {record["id"] for record in catalog[name]}
            else:
                assert len(real_ids) == catalog["manifest"]["review_count"]
            assert real_ids
            assert db.scalar(select(func.count()).select_from(model).where(
                model.data_label == "SAMPLE")) == EXPECTED_ROWS[name]
            counts[name] -= len(real_ids)
    for table, expected in EXPECTED_ROWS.items():
        assert counts[table] == expected, table
    for table in ALL_TABLES - set(EXPECTED_ROWS):
        assert counts[table] == 0, table


def test_seed_is_idempotent(client):
    from db.seed import run_seed
    from db.session import session_scope

    with session_scope() as db:
        before = _row_counts(db)
        run_seed(db)
    with session_scope() as db:
        assert _row_counts(db) == before


def test_kaggle_review_text_refresh(fresh_client, private_catalog):
    from db import seed
    from db.models import Review
    from db.session import session_scope

    with session_scope() as db:
        linked = db.scalar(select(Review).where(Review.product_id == "prod_kaggle_P482693", Review.source == "KAGGLE"))
        assert linked is not None and linked.data_label == "REAL"
        review_id = linked.id
        linked.text_original = None

    # 공개 데이터만 적재하면 빈 원문, 로컬 원본을 읽으면 본문이 생긴다.
    with session_scope() as db:
        seed.run_seed(db)
        assert db.get(Review, review_id).text_original is None
        path = private_catalog([(review_id, "Original text for this test.")])
        seed.run_seed(db)
        review = db.get(Review, review_id)
        assert review.text_original == "Original text for this test."
        review.text_translated = {"ko": "테스트 원문"}
        review.embedding = [0.5] * 1536

    with session_scope() as db:
        seed.run_seed(db)
        assert db.get(Review, review_id).text_translated == {"ko": "테스트 원문"}
        assert db.get(Review, review_id).embedding[0] == 0.5
        path.unlink()
        seed.run_seed(db)
        assert db.get(Review, review_id).text_original == "Original text for this test."
        assert db.get(Review, review_id).text_translated == {"ko": "테스트 원문"}
        private_catalog([(review_id, "Updated text for this test.")])
        seed.run_seed(db)
        db.expire_all()
        assert db.get(Review, review_id).text_original == "Updated text for this test."
        assert db.get(Review, review_id).text_translated == {}
        assert db.get(Review, review_id).embedding is None


def test_local_review_cannot_overwrite_sample(fresh_client, private_catalog):
    from db import seed
    from db.models import Review
    from db.session import session_scope

    with session_scope() as db:
        sample = db.scalar(select(Review).where(Review.source == "SEED"))
        review_id, original = sample.id, sample.text_original
    private_catalog([(review_id, "Wrong-source test text.")])
    with pytest.raises(ValueError), session_scope() as db:
        seed.run_seed(db)
    with session_scope() as db:
        assert db.get(Review, review_id).text_original == original


def test_populated_schema_gets_catalog_without_resetting_people(fresh_client, private_catalog):
    from db import seed
    from db.models import Product, Review, User
    from db.schema import init_db
    from db.session import session_scope

    with session_scope() as db:
        review_id = db.scalar(select(Review.id).where(Review.product_id == "prod_kaggle_P482693"))
        assert review_id
        db.execute(delete(Review).where(Review.product_id == "prod_kaggle_P482693"))
        db.execute(delete(Product).where(Product.id == "prod_kaggle_P482693"))
        db.get(User, "usr_consumer_a").display_name = "직접 바꾼 사용자 이름"
    private_catalog([(review_id, "Local source text in test.")])
    init_db()
    with session_scope() as db:
        assert db.get(User, "usr_consumer_a").display_name == "직접 바꾼 사용자 이름"
        restored = db.get(Review, review_id)
        assert restored and restored.text_original == "Local source text in test."
        assert db.get(Product, restored.product_id).data_label == "REAL"


def test_seed_rules(client):
    from db.models import CompetitorOffer, Consent, Panel, PanelMember, RoutineItem, Signal, User
    from db.session import session_scope

    with session_scope() as db:
        u = db.get(User, "usr_seed_0001")
        assert (u.email, u.display_name, u.alias, u.role, u.is_demo) == (
            "u0001@seed.example.test", "U-0001", "U-0001", "USER", False)
        assert u.password_hash is None
        assert db.scalar(select(func.count()).select_from(User).where(
            (User.google_sub.is_not(None)) | (User.email_verified.is_not(False)))) == 0
        c = db.get(Consent, "usr_seed_0001")
        assert (c.personalization, c.marketing, c.experiment) == (True, True, False)
        s = db.get(Signal, "sig_seed_0001")
        assert (s.classified_by, s.classifier_confidence, s.source) == ("RULE", None, "SEED")
        assert all(re.fullmatch(r"U-\d{4}", a) for a in db.scalars(select(User.alias).where(User.is_demo.is_(False))))

        routine = db.scalars(select(RoutineItem).where(RoutineItem.user_id == "usr_seed_0001")).all()
        assert {r.category for r in routine} == {"MOISTURIZER", "SUNSCREEN", "TREATMENT", "TONER"}
        assert all(r.slot == "AM" and r.status == "IN_USE" and r.custom_name == r.category for r in routine)

        # 데모 계정은 비밀번호 환경 변수가 있으면 해시가 들어간다 (평문이 아니다)
        a = db.get(User, "usr_consumer_a")
        assert a.password_hash.startswith("scrypt$")

        own = {o.offer_type: o for o in db.scalars(select(CompetitorOffer).where(CompetitorOffer.competitor_id == "cmp_own"))}
        assert set(own) == {"SHIPPING", "NEW_CUSTOMER"}
        assert float(own["SHIPPING"].free_shipping_threshold_usd) == 35.0
        assert own["NEW_CUSTOMER"].benefit_text == "가입 시 샘플 키트"
        assert own["NEW_CUSTOMER"].free_shipping_threshold_usd is None

        assert db.get(Panel, "pnl_default").created_by == "usr_admin"
        members = db.scalars(select(PanelMember).where(PanelMember.panel_id == "pnl_default")).all()
        assert len(members) == 12 and all(m.kind == "DEMO_PERSONA" for m in members)
        assert set(members[0].persona) == {"label", "type", "criteria", "routine"}


def test_create_user_without_password(client):
    """가입·구글 로그인 작업이 다시 쓸 사용자 만들기 함수. 비밀번호 없는 계정도 만든다."""
    from conftest import bearer
    from core.security import create_token
    from db.models import Consent, User
    from db.session import session_scope
    from services.accounts import create_user, find_by_email

    with session_scope() as db:
        user = create_user(db, email="New.Person@Example.test", display_name="새 사용자", google_sub="g-123",
                           email_verified=True)
        user_id, alias = user.id, user.alias
        assert user.email == "new.person@example.test" and user.password_hash is None
        assert find_by_email(db, "NEW.person@example.test").id == user_id
        c = db.get(Consent, user_id)
        assert (c.personalization, c.marketing, c.experiment) == (True, False, False)
    assert re.fullmatch(r"usr_[0-9a-f]{12}", user_id)
    assert alias == "U-0313"

    me = client.get("/api/v1/me", headers=bearer(create_token(user_id, "USER", "user"))).json()
    assert me["hasPassword"] is False and me["hasGoogle"] is True and me["twinStatus"] is None
    # 마케팅 동의가 꺼진 채로 시작하므로 집계에 들어가지 않는다
    with session_scope() as db:
        db.delete(db.get(Consent, user_id))
        db.flush()
        db.delete(db.get(User, user_id))


def test_password_hash_and_ids():
    from core.ids import new_id
    from core.security import hash_password, verify_password

    stored = hash_password("correct horse")
    assert verify_password("correct horse", stored)
    assert not verify_password("correct horsE", stored)
    assert not verify_password("anything", None)
    assert hash_password("correct horse") != stored  # 소금이 다르다
    assert re.fullmatch(r"sig_[0-9a-f]{12}", new_id("sig"))

def test_product_change_skips_full_review_import(fresh_client, monkeypatch):
    from db import catalog, seed
    from db.models import Product
    from db.session import session_scope

    installed = catalog.read_catalog(catalog.SEED_DIR)
    row = next(p for p in installed["products"] if p["id"] == "prod_us_wb50")
    monkeypatch.setitem(row, "price_usd", 21.25)
    def unexpected_copy(*args):
        pytest.fail("unchanged review data should not be copied again")
    monkeypatch.setattr(catalog, "_stage_metadata", unexpected_copy)
    with session_scope() as db:
        seed.load_kaggle_catalog(db)
        assert float(db.get(Product, row["id"]).price_usd) == 21.25

def test_changed_sample_text_invalidates_its_old_translation(fresh_client):
    from db.models import Review
    from db.seed import run_seed
    from db.session import session_scope

    with session_scope() as db:
        row = db.get(Review, "rev_sun_a_13")
        row.text_original = "Earlier sample formula."
        row.text_translated = {"ko": "이전 시연용 설명"}
        row.embedding = [0.25] * 1536
    with session_scope() as db:
        run_seed(db)
        row = db.get(Review, "rev_sun_a_13")
        assert row.text_original != "Earlier sample formula."
        assert row.text_translated == {} and row.embedding is None
