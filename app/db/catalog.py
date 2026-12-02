"""Versioned Kaggle files. COPY and its completion record commit in the caller's transaction.

상품은 시작할 때 넣는다(load_products). 후기 908,209건은 시작을 막지 않게 따로 넣는다(load_reviews,
services/catalog_import.py 의 백그라운드 실행). 테스트와 데모 초기화는 같은 함수를 동기로 부른다.
"""

import gzip
import hashlib
import json
import logging
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from db.models import AuditLog, Product

SEED_DIR = Path(__file__).resolve().parents[1] / "seed"
IMPORT_ID = "kaggle_catalog_import_v2"
logger = logging.getLogger("app.db")
REVIEW_HEADER = "id,product_id,rating,skin_type,submission_time,is_recommended,source_file,record_number,topics,lang"


@lru_cache(maxsize=2)
def read_catalog(directory: Path) -> dict:
    with (directory / "kaggle_catalog.json").open(encoding="utf-8") as f:
        return json.load(f)


def _copy(session: Session, path: Path, digest: str, header: str, statement: str) -> None:
    with path.open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != digest:
            raise ValueError(f"Catalog checksum mismatch: {path.name}")
        raw.seek(0)
        with gzip.GzipFile(fileobj=raw) as source:
            if source.readline(512).decode("utf-8-sig").rstrip("\r\n") != header:
                raise ValueError(f"Unexpected catalog columns: {path.name}")
            driver = session.connection().connection.driver_connection
            with driver.cursor() as cursor, cursor.copy(statement) as copy:
                while block := source.read(128 * 1024):
                    copy.write(block)


def _stage_text(db: Session, directory: Path, manifest: dict) -> None:
    db.execute(text("""
        CREATE TEMP TABLE imported_text (
            id text PRIMARY KEY, body text NOT NULL CHECK (length(btrim(body)) > 0)
        ) ON COMMIT DROP
    """))
    _copy(db, directory / manifest["text_file"], manifest["text_sha256"], "id,text_original",
          "COPY imported_text FROM STDIN WITH (FORMAT CSV)")
    if db.scalar(text("SELECT count(*) FROM imported_text")) != manifest["text_count"]:
        raise ValueError("Unexpected local text count")


def _stage_metadata(db: Session, directory: Path, manifest: dict) -> None:
    db.execute(text("""
        CREATE TEMP TABLE imported_reviews (
            id text PRIMARY KEY, product_id text NOT NULL, rating int CHECK (rating BETWEEN 1 AND 5),
            skin_type text, submission_time date, recommended boolean, source_file text NOT NULL,
            record_number int NOT NULL CHECK (record_number > 0), topics text, lang text NOT NULL
        ) ON COMMIT DROP
    """))
    _copy(db, directory / manifest["review_file"], manifest["review_sha256"], REVIEW_HEADER,
          "COPY imported_reviews FROM STDIN WITH (FORMAT CSV)")
    if db.scalar(text("SELECT count(*) FROM imported_reviews")) != manifest["review_count"]:
        raise ValueError("Unexpected catalog review count")
    db.execute(text("ANALYZE imported_reviews"))


def receipt(db: Session) -> dict:
    """적재 기록(audit_logs 한 행). revision=상품, review=후기 메타데이터, private=로컬 원문."""
    row = db.get(AuditLog, IMPORT_ID, populate_existing=True)
    return dict(row.detail or {}) if row else {}


def _save_receipt(db: Session, patch: dict) -> None:
    # 상품(시작 경로)과 후기(백그라운드)가 서로의 값을 덮지 않게 바뀐 키만 합친다
    db.execute(text("""
        INSERT INTO audit_logs (id, action, entity, detail)
        VALUES (:id, 'IMPORT_CATALOG', 'kaggle_catalog', CAST(:patch AS jsonb))
        ON CONFLICT (id) DO UPDATE SET detail = coalesce(audit_logs.detail, '{}'::jsonb) || EXCLUDED.detail
    """), {"id": IMPORT_ID, "patch": json.dumps(patch)})


def product_revision(catalog: dict, sample_revision: str) -> str:
    manifest = catalog["manifest"]
    if manifest["format_version"] != 2:
        raise ValueError("Unsupported catalog format")
    inputs = [manifest["review_sha256"], catalog["attribution"], catalog["products"], sample_revision]
    return hashlib.sha256(json.dumps(inputs, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def load_products(db: Session, catalog: dict, upsert_products, sample_revision: str) -> int:
    """상품 1,868개. 시작 경로에서 부른다. 바뀐 것이 없으면 아무것도 쓰지 않는다."""
    products = catalog["products"]
    revision = product_revision(catalog, sample_revision)
    identifiers = [p["id"] for p in products]
    # Foreign-key dependants can disappear with their parent on an incomplete local installation.
    missing = db.scalar(select(func.count()).select_from(Product).where(Product.id.in_(identifiers))) != len(products)
    if receipt(db).get("revision") == revision and not missing:
        return len(products)
    upsert_products(products)
    _save_receipt(db, {"revision": revision, **({"review": None} if missing else {})})
    db.flush()
    return len(products)


def reviews_pending(db: Session, directory: Path, catalog: dict) -> bool:
    manifest = catalog["manifest"]
    previous = receipt(db)
    if previous.get("review") != manifest["review_sha256"]:
        return True
    return (directory / manifest["text_file"]).is_file() and previous.get("private") != manifest["text_sha256"]


def load_reviews(db: Session, directory: Path, catalog: dict) -> int | None:
    """후기 메타데이터(와 있으면 로컬 원문). 다른 세션이 적재 중이면 기다리지 않고 None을 돌려준다."""
    manifest = catalog["manifest"]
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtext(current_schema() || '_catalog_reviews'))")):
        logger.info("catalog review import skipped", extra={"reason": "another session holds the import lock"})
        return None
    previous = receipt(db)
    private_exists = (directory / manifest["text_file"]).is_file()
    refresh = previous.get("review") != manifest["review_sha256"]
    hydrate = private_exists and (refresh or previous.get("private") != manifest["text_sha256"])
    if not (refresh or hydrate):
        return manifest["review_count"]
    if hydrate:
        _stage_text(db, directory, manifest)
        db.execute(text("ANALYZE imported_text"))
    if refresh:
        _stage_metadata(db, directory, manifest)
        if db.scalar(text("""
            SELECT EXISTS (SELECT 1 FROM imported_reviews i JOIN reviews r USING (id)
                           WHERE r.source IS DISTINCT FROM 'KAGGLE' AND r.source IS DISTINCT FROM 'KAGGLE_ARCHIVE')
        """)):
            raise ValueError("Conflicting review source")
        # Retain identifiers used by feedback/history, but retire records no longer in this release.
        db.execute(text("""
            UPDATE reviews r SET source = 'KAGGLE_ARCHIVE'
            WHERE source = 'KAGGLE' AND NOT EXISTS (SELECT 1 FROM imported_reviews i WHERE i.id = r.id)
        """))
        body_join = "LEFT JOIN imported_text t ON i.id = t.id" if hydrate else ""
        body = "t.body" if hydrate else "NULL"
        installed_body = "EXCLUDED.text_original" if hydrate else "r.text_original"
        body_changed = "EXCLUDED.text_original IS DISTINCT FROM r.text_original" if hydrate else "FALSE"
        db.execute(text(f"""
            INSERT INTO reviews AS r (id,product_id,lang,rating,reviewer_attrs,source,source_url,
                                      data_label,text_original)
            SELECT i.id,i.product_id,i.lang,i.rating,
                   jsonb_strip_nulls(jsonb_build_object('skinType',i.skin_type,
                       'submittedOn',i.submission_time,'recommendedByReviewer',i.recommended,
                       'sourceFile',i.source_file,'recordNumber',i.record_number,
                       'topics',coalesce(string_to_array(i.topics,'|'),ARRAY[]::text[]))),
                   'KAGGLE',:dataset || '?select=' || i.source_file,'REAL',{body}
            FROM imported_reviews i {body_join}
            ON CONFLICT (id) DO UPDATE SET product_id=EXCLUDED.product_id,lang=EXCLUDED.lang,
                rating=EXCLUDED.rating,reviewer_attrs=EXCLUDED.reviewer_attrs,source=EXCLUDED.source,
                source_url=EXCLUDED.source_url,data_label=EXCLUDED.data_label,
                text_original={installed_body},
                text_translated=CASE WHEN {body_changed} THEN '{{}}'::jsonb ELSE r.text_translated END,
                embedding=CASE WHEN {body_changed} THEN NULL ELSE r.embedding END
        """), {"dataset": catalog["attribution"]["url"]})
        db.execute(text("CREATE INDEX IF NOT EXISTS ix_reviews_catalog_page ON reviews (product_id,id)"))
    if hydrate:
        if db.scalar(text("""
            SELECT EXISTS(SELECT 1 FROM imported_text t LEFT JOIN reviews r ON r.id=t.id AND r.source='KAGGLE'
                          WHERE r.id IS NULL)
        """)):
            raise ValueError("Local review IDs do not match the installed catalog")
        if not refresh:
            db.execute(text("""
                UPDATE reviews r SET text_original=t.body, text_translated='{}'::jsonb, embedding=NULL
                FROM imported_text t WHERE r.id=t.id AND r.source='KAGGLE' AND r.text_original IS DISTINCT FROM t.body
            """))
            db.execute(text("""
                UPDATE reviews r SET text_original=NULL, text_translated='{}'::jsonb, embedding=NULL
                WHERE r.source='KAGGLE' AND r.text_original IS NOT NULL AND
                      NOT EXISTS (SELECT 1 FROM imported_text t WHERE t.id=r.id)
            """))
        db.execute(text("DROP TABLE imported_text"))
    if refresh:
        db.execute(text("DROP TABLE imported_reviews"))
    _save_receipt(db, {"review": manifest["review_sha256"],
                       "private": manifest["text_sha256"] if hydrate else (None if refresh else previous.get("private"))})
    db.flush()
    return manifest["review_count"]


def guard_import_session(db: Session) -> None:
    """적재 중 프로세스가 죽으면 DB 쪽 세션이 잠금을 쥔 채 남지 않게 한다(TCP keepalive, 유휴 트랜잭션 제한)."""
    for setting, value in (("tcp_keepalives_idle", "30"), ("tcp_keepalives_interval", "10"),
                           ("tcp_keepalives_count", "3"), ("idle_in_transaction_session_timeout", "120000")):
        db.execute(text("SELECT set_config(:name, :value, true)"), {"name": setting, "value": value})
