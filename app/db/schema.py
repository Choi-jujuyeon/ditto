"""스키마 준비. 기준: docs/02-기술-명세서.md 7절.

마이그레이션 도구를 쓰지 않는다. 시작할 때 스키마 `tt_<SCHEMA_VERSION>`이 없거나 비어 있으면
테이블을 만들고(`create_all`) 시드를 넣는다. 테이블 정의를 바꾸면 SCHEMA_VERSION을 올린다.
브랜드 조사 동의 테이블은 기존 Twin과 후기를 이어 쓰기 위해 현재 스키마에 추가한다.
"""

import logging
import re

from sqlalchemy import inspect, select, text

from core.config import get_settings
from core.isolation import in_demo_scope
from db import models
from db.session import get_engine, session_scope

logger = logging.getLogger("app.db")

_SAFE_SCHEMA = re.compile(r"^[a-z_][a-z0-9_]*$")
_MAX_IDENTIFIER_LENGTH = 63  # PostgreSQL identifier limit in bytes. Our identifiers are ASCII.


def schema_name() -> str:
    schema = get_settings().db_schema
    if not _SAFE_SCHEMA.fullmatch(schema):
        raise ValueError("SCHEMA_VERSION은 영어 소문자, 숫자, 밑줄만 쓴다")
    if len(schema) > _MAX_IDENTIFIER_LENGTH:
        raise ValueError("스키마 이름은 접두어를 포함해 63자까지 사용할 수 있습니다.")
    return schema


def _ensure_vector_extension() -> None:
    """pgvector 확장. 운영 DB에는 이미 있고 권한이 없을 수 있으므로 실패해도 이어 간다."""
    try:
        with get_engine().begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public"))
    except Exception as exc:  # noqa: BLE001 - 권한 부족 등. 실패 사실만 한 줄 남긴다
        logger.warning("create extension vector failed", extra={"error": type(exc).__name__})


def init_db(*, catalog_reviews: bool = True) -> dict[str, int] | None:
    """빈 스키마에는 전체 시드를 넣고, 사용자가 있으면 외부 상품·후기만 갱신한다.

    catalog_reviews=False 면 외부 후기 908,209건은 넣지 않는다. 앱 시작은 이렇게 부르고 후기는
    services/catalog_import.py 가 백그라운드에서 넣는다(docs/02 7절). 테스트는 기본값으로 동기로 넣는다.
    처음 전체 시드를 넣었으면 테이블별 행 수를, 그 밖에는 None을 돌려준다.
    """
    from db.seed import (
        ensure_public_preview, load_kaggle_catalog, non_fixture_account_query, run_seed, seed_demo_panel,
        sync_account_passwords,
    )

    schema = schema_name()
    _ensure_vector_extension()
    with get_engine().begin() as conn:
        # 프로세스 여러 개가 동시에 시작해도 한 번만 만든다
        conn.execute(text("SELECT set_config('lock_timeout', '60s', true)"))
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:s))"), {"s": schema})
        # A same-named table in public must never satisfy SQLAlchemy's table existence checks.
        conn = conn.execution_options(schema_translate_map={None: schema})
        created = not inspect(conn).has_table("users", schema=schema)
        if created:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
            conn.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
            models.Base.metadata.create_all(conn)
        else:
            if in_demo_scope() and conn.scalar(non_fixture_account_query()) is not None:
                raise RuntimeError("Demo schema contains an account outside the seed fixtures")
            first_grants = not inspect(conn).has_table("brand_research_consents", schema=schema)
            if first_grants:
                # 기존 Twin과 후기를 보존하며, 기존 가입자는 모두 브랜드 조사 미동의로 시작한다.
                models.BrandResearchConsent.__table__.create(conn)
            if inspect(conn).has_table("launch_tests", schema=schema):
                # Older single-brand builds could also save a launch after the grant-table upgrade.
                # Recover those rows only for an admin with a known launch in this single-brand database.
                conn.execute(text("""
                    UPDATE launch_tests AS legacy
                       SET plan = jsonb_set(legacy.plan, '{researchBrand}', to_jsonb(CAST(:brand AS text)))
                     WHERE jsonb_typeof(legacy.plan) = 'object' AND legacy.plan->>'researchBrand' IS NULL
                       AND (:first_grants OR EXISTS (
                            SELECT 1 FROM launch_tests AS known
                             WHERE known.admin_id = legacy.admin_id AND known.plan->>'researchBrand' = :brand))
                       AND NOT EXISTS (SELECT 1 FROM launch_tests WHERE plan->>'researchBrand' <> :brand)
                       AND NOT EXISTS (SELECT 1 FROM brand_research_consents WHERE brand <> :brand)
                """), {"brand": get_settings().own_brand, "first_grants": first_grants})
    if created:
        logger.info("schema created", extra={"schema": schema})
    if not get_settings().seed_on_start:
        return None
    with session_scope() as session:
        # 초기 시드 판정과 카탈로그 갱신까지 같은 트랜잭션에서 직렬화한다.
        # 죽은 프로세스의 세션이 잠금을 쥐고 남아도 시작이 끝없이 멈추지 않게 기다리는 시간을 둔다.
        session.execute(text("SELECT set_config('lock_timeout', '60s', true)"))
        session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:s))"), {"s": schema})
        if session.scalar(select(models.User.id).limit(1)) is not None:
            load_kaggle_catalog(session, reviews=catalog_reviews)
            ensure_public_preview(session)
            sync_account_passwords(session)  # 나중에 정한 시연 계정의 비밀번호를 반영한다
            if get_settings().seed_demo_panel:
                seed_demo_panel(session)  # 시연용 설문 패널 (기본은 끔)
            return None
        counts = run_seed(session, catalog_reviews=catalog_reviews)
        if get_settings().seed_demo_panel:
            counts["demo_panel_users"] = seed_demo_panel(session)
    logger.info("seed loaded", extra={"schema": schema, "rows": counts})
    return counts


def drop_schema(schema: str) -> None:
    """테스트 정리용. 지정한 스키마만 지운다."""
    if not _SAFE_SCHEMA.fullmatch(schema) or len(schema) > _MAX_IDENTIFIER_LENGTH:
        raise ValueError("bad schema name")
    with get_engine().begin() as conn:
        conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
