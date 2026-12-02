"""Kaggle 통합 검토에서 정한 규칙: 추천 후보(docs/04 9절), 자료 출처 표시, 후기 백그라운드 적재(docs/02 7절)."""

from sqlalchemy import delete, func, select, text

from conftest import bearer, user_token

from services.products import ARCHIVE_NOTE


def test_archive_records_fill_only_the_remaining_places(client):
    h = bearer(user_token(client))
    sun = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    # 샘플 선크림과 세트로 다섯 자리가 찬다. 2023년 기록은 들어오지 않는다
    assert len(sun["items"]) == 5
    assert not [i for i in sun["items"] if i["product"]["id"].startswith("prod_kaggle_")]
    assert all(ARCHIVE_NOTE not in i["expectedDownsides"] for i in sun["items"])

    # 보습제는 지금 살 수 있는 상품이 네 개(샘플 둘, 세트, 미국 판매 옵션)라 한 자리를 2023년 기록으로 채운다
    moist = client.post("/api/v1/recommendations", headers=h, json={"category": "MOISTURIZER"}).json()
    ids = [i["product"]["id"] for i in moist["items"]]
    assert len(ids) == 5 and ids[-1] == "prod_kaggle_P482693"
    assert "prod_us_wb50" in ids[:-1]
    archive = moist["items"][-1]
    assert archive["expectedDownsides"][0] == ARCHIVE_NOTE
    assert all(ARCHIVE_NOTE not in i["expectedDownsides"] for i in moist["items"][:-1])


def test_archive_sources_carry_dataset_attribution(client):
    h = bearer(user_token(client))
    archive = client.get("/api/v1/products/prod_kaggle_P482693/sources", headers=h).json()
    assert archive["dataset"]["url"] == "https://example.test/test-dataset"   # 가짜 카탈로그의 attribution
    assert "licenseAsListed" in archive["dataset"]
    current = client.get("/api/v1/products/prod_us_wb50/sources", headers=h).json()
    assert current["dataset"] is None


def test_review_import_does_not_wait_for_another_session(fresh_client):
    from db.seed import kaggle_reviews_pending, load_kaggle_reviews
    from db.session import session_scope
    from services import catalog_import

    with session_scope() as db:
        assert kaggle_reviews_pending(db) is False
    assert catalog_import.start_background_import() is None   # 넣을 것이 없으면 시작하지 않는다
    with session_scope() as holder:
        holder.execute(text("SELECT pg_advisory_xact_lock(hashtext(current_schema() || '_catalog_reviews'))"))
        with session_scope() as db:
            assert load_kaggle_reviews(db) is None              # 기다리지 않고 건너뛴다
    assert catalog_import.import_once() == 4                    # 잠금이 풀리면 넣을 수 있다(가짜 카탈로그 4건)


def test_startup_path_defers_reviews_to_the_background(fresh_client):
    from db.models import Review
    from db.schema import init_db
    from db.session import session_scope
    from services import catalog_import

    kaggle = select(func.count()).select_from(Review).where(Review.source == "KAGGLE")
    with session_scope() as db:
        db.execute(delete(Review).where(Review.source == "KAGGLE"))
        db.execute(text("""UPDATE audit_logs SET detail = detail || '{"review": null}'::jsonb"""))
    init_db(catalog_reviews=False)
    with session_scope() as db:
        assert db.scalar(kaggle) == 0
    thread = catalog_import.start_background_import()
    assert thread is not None
    thread.join(timeout=60)
    with session_scope() as db:
        assert db.scalar(kaggle) == 4
