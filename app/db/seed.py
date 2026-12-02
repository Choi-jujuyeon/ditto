"""시드 로더. 기준: docs/03-데이터-명세서.md 5절의 "시드를 DB에 넣는 규칙".

시드 JSON(`app/seed/*.json`)은 만들지 않고 읽기만 한다. 고정 ID로 upsert하므로 여러 번 실행해도 결과가 같다.
데모 계정의 비밀번호는 SEED_USER_PASSWORD, SEED_ADMIN_PASSWORD에서 읽는다. 값이 없으면
password_hash를 비워 비밀번호 로그인을 막는다.
"""

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import case, literal_column, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.config import get_settings
from core.errors import ApiError
from core.isolation import in_demo_scope
from core.security import hash_password, verify_password
from db import catalog as catalog_files
from db import models

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"
PUBLIC_PREVIEW_USER = "usr_public_preview"

# 집계용 사용자의 동의 (docs/03 5절)
SIGNAL_USER_CONSENTS = {"personalization": True, "marketing": True, "experiment": False}

# upsert 할 때 덮어쓰지 않는 열. 임베딩과 번역 캐시는 시드 뒤에 채우는 값이다
_KEEP_COLUMNS = {"created_at", "embedding", "text_translated"}


@lru_cache
def _load(name: str) -> Any:
    with open(SEED_DIR / name, encoding="utf-8") as f:
        return json.load(f)


@lru_cache
def public_signal_quotes() -> dict[str, str]:
    """The public demo may quote only the text shipped with the synthetic signal fixtures."""
    return {f"sig_seed_{person['alias'].split('-', 1)[1]}": person["signal"]["text_original"]
            for person in _load("signal_users.json")["users"]}


@lru_cache
def public_sample_users() -> frozenset[str]:
    return frozenset(f"usr_seed_{p['alias'].split('-', 1)[1]}" for p in _load("signal_users.json")["users"])


def non_fixture_account_query():
    allowed_ids = public_sample_users() | {a["id"] for a in _load("accounts.json")["accounts"]} | {PUBLIC_PREVIEW_USER}
    # 시연용 설문 패널(SEED_DEMO_PANEL)은 고정 id 의 가짜 사용자라 시드로 본다.
    return select(models.User.id).where(models.User.id.not_in(demo_panel_user_ids()),
                                        or_(models.User.data_label.is_distinct_from("SAMPLE"),
                                            models.User.id.not_in(allowed_ids))).limit(1)


def _upsert(
    session: Session, model: type[models.Base], rows: list[dict[str, Any]], *, skip_unchanged: bool = False
) -> int:
    if not rows:
        return 0
    table = model.__table__
    pk = [c.name for c in table.primary_key.columns]
    stmt = insert(table).values(rows)
    columns = set().union(*(r.keys() for r in rows))
    update = {c: stmt.excluded[c] for c in columns if c not in pk and c not in _KEEP_COLUMNS}
    if update:
        changed = or_(*(table.c[c].is_distinct_from(value) for c, value in update.items())) if skip_unchanged else None
        if model is models.Review and "text_original" in update:
            body_changed = table.c.text_original.is_distinct_from(stmt.excluded.text_original)
            update["text_translated"] = case((body_changed, literal_column("'{}'::jsonb")), else_=table.c.text_translated)
            update["embedding"] = case((body_changed, None), else_=table.c.embedding)
        stmt = stmt.on_conflict_do_update(index_elements=pk, set_=update, where=changed)
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=pk)
    session.execute(stmt)
    return len(rows)


def _pick(row: dict[str, Any], columns: list[str]) -> dict[str, Any]:
    return {c: row.get(c) for c in columns}


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


USER_COLS = ["id", "email", "role", "display_name", "alias", "locale", "country", "first_time_categories", "data_label", "is_demo"]
CRITERION_COLS = ["id", "key", "value", "condition", "required", "weight", "origin", "confirmed", "source_utterance", "active", "superseded_by"]
ROUTINE_COLS = ["id", "product_id", "custom_name", "category", "slot", "step_order", "status", "note"]
PRODUCT_COLS = [c.name for c in models.Product.__table__.columns if c.name != "created_at"]
REVIEW_COLS = [c.name for c in models.Review.__table__.columns if c.name not in ("created_at", "embedding")]
PROMOTION_COLS = [c.name for c in models.Promotion.__table__.columns if c.name != "created_at"]
COMPETITOR_COLS = [c.name for c in models.Competitor.__table__.columns if c.name != "created_at"]
OFFER_COLS = [c.name for c in models.CompetitorOffer.__table__.columns if c.name != "created_at"]


def _public_preview_account() -> dict[str, Any]:
    source = next(a for a in _load("accounts.json")["accounts"] if a["id"] == "usr_consumer_a")
    # No login can change the public preview profile.
    return {**source, "id": PUBLIC_PREVIEW_USER, "email": None, "alias": None,
            "twin": {**source["twin"], "id": "twn_public_preview"},
            "twin_criteria": [{**c, "id": f"public_{c['id']}"} for c in source["twin_criteria"]],
            "routine_items": [{**r, "id": f"public_{r['id']}"} for r in source["routine_items"]]}


def _account_rows(now: datetime, accounts: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    settings = get_settings()
    out: dict[str, list[dict[str, Any]]] = {"users": [], "consents": [], "twins": [], "twin_criteria": [], "routine_items": []}
    for acc in accounts:
        user = _pick(acc, USER_COLS)
        password = settings.seed_admin_password if acc["role"] == "ADMIN" else settings.seed_user_password
        user["password_hash"] = hash_password(password) if password and user["email"] else None
        user["google_sub"] = None
        user["email_verified"] = False
        out["users"].append(user)
        out["consents"].append({"user_id": acc["id"], **acc["consents"], "updated_at": now})
        twin = acc.get("twin")
        if twin:
            out["twins"].append({**_pick(twin, ["id", "status", "summary", "version"]), "user_id": acc["id"], "updated_at": now})
            for c in acc.get("twin_criteria", []):
                out["twin_criteria"].append({**_pick(c, CRITERION_COLS), "twin_id": twin["id"]})
        for r in acc.get("routine_items", []):
            out["routine_items"].append({**_pick(r, ROUTINE_COLS), "user_id": acc["id"]})
    return out


def ensure_public_preview(session: Session) -> None:
    if not in_demo_scope() or session.get(models.User, PUBLIC_PREVIEW_USER) is not None:
        return
    rows = _account_rows(datetime.now(timezone.utc), [_public_preview_account()])
    for model in (models.User, models.Consent, models.Twin, models.TwinCriterion, models.RoutineItem):
        _upsert(session, model, rows[model.__tablename__])


def sync_account_passwords(session: Session) -> int:
    """시드 계정(accounts.json)의 비밀번호를 SEED_USER_PASSWORD, SEED_ADMIN_PASSWORD 에 맞춘다. 바꾼 계정 수를 돌려준다.

    시드는 사용자 표가 비어 있을 때만 들어간다. 이미 시드가 든 DB(배포)에 비밀번호를 나중에 정해도
    다음 시작 때 반영되게 따로 맞춘다. 값이 없으면 건드리지 않는다. 가입한 사용자의 비밀번호는 보지 않는다.
    """
    settings = get_settings()
    changed = 0
    for acc in _load("accounts.json")["accounts"]:
        password = settings.seed_admin_password if acc["role"] == "ADMIN" else settings.seed_user_password
        user = session.get(models.User, acc["id"])
        if not password or user is None or verify_password(password, user.password_hash):
            continue
        user.password_hash = hash_password(password)
        changed += 1
    return changed


DEMO_PANEL_SIZE = 40


def demo_panel_user_ids() -> frozenset[str]:
    return frozenset(f"usr_panel_{k:04d}" for k in range(1, DEMO_PANEL_SIZE + 1))


def seed_demo_panel(session: Session) -> int:
    """시연용 설문 패널을 넣는다. SEED_DEMO_PANEL 이 켜져 있을 때만 부른다. 넣은 사용자 수를 돌려준다.

    출시 전 설문은 "이 브랜드의 조사에 동의한 실제 사용자(data_label=REAL)의 Twin"만 대상으로 한다.
    시드만 있는 DB 에는 그런 사용자가 없어 설문이 0명으로 끝난다. 시연에서 설문이 돌아가게,
    시드 사용자의 Twin 을 베껴 만든 가짜 사용자를 REAL 로 넣고 우리 브랜드 조사에 동의한 것으로 둔다.

    이 사용자들은 실제 사람이 아니다. id 가 usr_panel_ 로 시작하고 이메일이 @panel.example.test 다.
    켜면 관리자 화면의 "실제 Twin" 수와 설문 응답에 이들이 들어가므로, 실제 서비스 자료와 섞어 쓰지 않는다.
    고정 id 로 upsert 하므로 여러 번 불러도 결과가 같다.
    """
    now = datetime.now(timezone.utc)
    seeded = _signal_user_rows(now)
    step = max(1, len(seeded["users"]) // DEMO_PANEL_SIZE)
    picked = seeded["users"][::step][:DEMO_PANEL_SIZE]
    ids = {u["id"]: f"usr_panel_{k:04d}" for k, u in enumerate(picked, 1)}
    twins = {t["id"]: t["id"].replace("twn_seed_", "twn_panel_") for t in seeded["twins"] if t["user_id"] in ids}
    users = [{**u, "id": ids[u["id"]], "email": f"p{k:04d}@panel.example.test", "display_name": f"P-{k:04d}",
              "alias": f"P-{k:04d}", "data_label": "REAL"} for k, u in enumerate(picked, 1)]
    _upsert(session, models.User, users)
    _upsert(session, models.Consent, [{**c, "user_id": ids[c["user_id"]]} for c in seeded["consents"] if c["user_id"] in ids])
    _upsert(session, models.Twin, [{**t, "id": twins[t["id"]], "user_id": ids[t["user_id"]]}
                                   for t in seeded["twins"] if t["id"] in twins])
    _upsert(session, models.TwinCriterion, [
        {**c, "id": c["id"].replace("crt_seed_", "crt_panel_"), "twin_id": twins[c["twin_id"]]}
        for c in seeded["twin_criteria"] if c["twin_id"] in twins
    ])
    _upsert(session, models.RoutineItem, [
        {**r, "id": r["id"].replace("rtn_seed_", "rtn_panel_"), "user_id": ids[r["user_id"]]}
        for r in seeded["routine_items"] if r["user_id"] in ids
    ])
    _upsert(session, models.BrandResearchConsent, [
        {"user_id": uid, "brand": get_settings().own_brand, "granted": True, "updated_at": now} for uid in ids.values()
    ])
    return len(users)


def _signal_user_rows(now: datetime) -> dict[str, list[dict[str, Any]]]:
    """signal_users.json 의 한 사람 → users, consents, routine_items, signals 각 행.

    twin 항목은 twins 한 행과 twin_criteria(USER_STATED, 확인됨)로, choice 항목은 recommendations 한 행과
    고른 상품이 있으면 signals(kind=ACCEPT, source=SEED) 한 행으로 넣는다. 검증 기록은 만들지 않는다.
    """
    out: dict[str, list[dict[str, Any]]] = {"users": [], "consents": [], "routine_items": [], "signals": [],
                                            "twins": [], "twin_criteria": [], "recommendations": []}
    for person in _load("signal_users.json")["users"]:
        alias = person["alias"]  # U-0001
        num = alias.split("-", 1)[1]  # 0001
        user_id = f"usr_seed_{num}"
        out["users"].append({
            "id": user_id,
            "email": f"u{num}@seed.example.test",
            "password_hash": None,
            "role": "USER",
            "google_sub": None,
            "email_verified": False,
            "display_name": alias,
            "alias": alias,
            "locale": "en",
            "country": person.get("country", "US"),
            "first_time_categories": person.get("first_time_categories", []),
            "data_label": person.get("data_label", "SAMPLE"),
            "is_demo": False,
        })
        out["consents"].append({"user_id": user_id, **SIGNAL_USER_CONSENTS, "updated_at": now})

        owns: list[str] = list(person.get("owns_categories", []))
        # layers_before_sunscreen=true 면 TREATMENT 루틴 한 행을 AM 으로 더한다. 이미 있으면 겹쳐 넣지 않는다
        if person.get("layers_before_sunscreen") and "TREATMENT" not in owns:
            owns.append("TREATMENT")
        for step, category in enumerate(owns, start=1):
            out["routine_items"].append({
                "id": f"rtn_seed_{num}_{category.lower()}",
                "user_id": user_id,
                "product_id": None,
                "custom_name": category,
                "category": category,
                "slot": "AM",
                "step_order": step,
                "status": "IN_USE",
                "note": None,
            })

        s = person["signal"]
        out["signals"].append({
            "id": f"sig_seed_{num}",
            "user_id": user_id,
            "product_id": s.get("product_id"),
            "kind": s["kind"],
            "text_original": s["text_original"],
            "lang": s["lang"],
            "category": s["category"],
            "classified_by": "RULE",
            "classifier_confidence": None,
            "competitor_id": s.get("competitor_id"),
            "compare_basis": s.get("compare_basis"),
            "source": "SEED",
            "recommendation_id": None,
            "exposure_id": None,
            "data_label": person.get("data_label", "SAMPLE"),
            "created_at": now - timedelta(days=int(s["days_ago"])),
        })

        twin = person.get("twin")
        if twin:
            twin_id = f"twn_seed_{num}"
            out["twins"].append({"id": twin_id, "user_id": user_id, "status": "CONFIRMED", "summary": "", "version": 1,
                                 "updated_at": now})
            for k, c in enumerate(twin["criteria"], start=1):
                out["twin_criteria"].append({
                    "id": f"crt_seed_{num}_{k}", "twin_id": twin_id, "key": c["key"], "value": c["value"],
                    "condition": None, "required": bool(c.get("required")), "weight": 1.0, "origin": "USER_STATED",
                    "confirmed": True, "source_utterance": None, "active": True, "superseded_by": None,
                })
        choice = person.get("choice")
        if choice:
            rec_id = f"rec_seed_{num}"
            at = now - timedelta(days=int(choice["days_ago"]))
            out["recommendations"].append({
                "id": rec_id, "user_id": user_id, "query": {"category": choice["category"]},
                "items": [{"rank": i, "product": {"id": pid}} for i, pid in enumerate(choice["items"], start=1)],
                "hold_suggested": False, "ai_mode": "FALLBACK_RULE", "created_at": at,
            })
            if choice.get("picked"):
                out["signals"].append({
                    "id": f"sig_seed_{num}_accept", "user_id": user_id, "product_id": choice["picked"], "kind": "ACCEPT",
                    "text_original": None, "lang": None, "category": None, "classified_by": None,
                    "classifier_confidence": None, "competitor_id": None, "compare_basis": None, "source": "SEED",
                    "recommendation_id": rec_id, "exposure_id": None, "data_label": person.get("data_label", "SAMPLE"),
                    "created_at": at,
                })
    return out


def seed_offer_rows() -> list[dict[str, Any]]:
    rows = []
    for o in _load("competitors.json")["competitor_offers"]:
        row = _pick(o, OFFER_COLS)
        row["checked_at"] = _date(o.get("checked_at"))
        if o["competitor_id"] == "cmp_own" and o["offer_type"] == "SHIPPING" and o.get("benefit_text"):
            # 자사 조건은 두 행으로 나눠 넣는다: 무료 배송 35달러(SHIPPING)와 가입 시 샘플 키트(NEW_CUSTOMER)
            kit = {**row, "id": "off_own_new_customer", "offer_type": "NEW_CUSTOMER",
                   "benefit_text": o["benefit_text"], "free_shipping_threshold_usd": None}
            threshold = o.get("free_shipping_threshold_usd")
            row["benefit_text"] = f"{threshold:g}달러 이상 무료 배송" if threshold is not None else None
            rows.extend([row, kit])
        else:
            rows.append(row)
    return rows


def _upgrade_sample_defaults(session: Session) -> None:
    """Translate old fixture values without modifying real accounts or customer edits."""
    old_categories = {"CUSHION": "TREATMENT", "FOUNDATION": "EYE_CARE"}
    for before, after in old_categories.items():
        session.execute(text("""
            UPDATE routine_items SET category=:after, custom_name=:after
            WHERE user_id ~ '^usr_seed_[0-9]{4}$'
              AND id = 'rtn_seed_' || right(user_id,4) || '_' || lower(:before)
              AND category=:before AND custom_name=:before AND product_id IS NULL
              AND slot='AM' AND status='IN_USE' AND note IS NULL
        """), {"before": before, "after": after})
        session.execute(text("""
            UPDATE users SET first_time_categories=replace(first_time_categories::text,
                to_jsonb(CAST(:before AS text))::text, to_jsonb(CAST(:after AS text))::text)::jsonb
            WHERE id ~ '^usr_seed_[0-9]{4}$' AND data_label='SAMPLE'
              AND jsonb_exists(first_time_categories,:before)
        """), {"before": before, "after": after})
    session.execute(text("""
        UPDATE routine_items SET product_id='prd_treatment_a', category='TREATMENT'
        WHERE id='rtn_a_cushion' AND user_id='usr_consumer_a' AND product_id='prd_cushion_a'
          AND custom_name IS NULL AND category='CUSHION' AND slot='AM' AND step_order=4
          AND status='IN_USE' AND note='매일 아침'
    """))
    session.execute(text("""
        UPDATE twin_criteria SET key='layering_frequency'
        WHERE (id,twin_id,value) IN (
            ('crt_a_makeup','twn_consumer_a','"daily"'::jsonb), ('crt_b_makeup','twn_consumer_b','"rarely"'::jsonb)
        ) AND key='makeup_frequency' AND origin='USER_STATED' AND active
          AND confirmed AND source_utterance IS NULL AND superseded_by IS NULL AND condition IS NULL
    """))
    session.execute(text("""
        UPDATE twin_criteria SET value='["MOISTURIZER","TREATMENT"]'::jsonb
        WHERE id='crt_a_owned' AND twin_id='twn_consumer_a' AND key='owned_category'
          AND value='["MOISTURIZER","CUSHION"]'::jsonb AND active AND confirmed
          AND origin='USER_STATED' AND source_utterance IS NULL AND superseded_by IS NULL
    """))
    original_summaries = {"twn_consumer_a": "건성 피부, 가벼운 제형 선호, 매일 화장. 향료는 피한다. 선크림은 처음 산다.",
                          "twn_consumer_b": "지성 피부, 촉촉한 제형 선호, 화장은 거의 안 한다."}
    for account in _load("accounts.json")["accounts"]:
        twin = account.get("twin") or {}
        if twin.get("id") in original_summaries:
            session.execute(text("""
                UPDATE twins SET summary=:after WHERE id=:id AND user_id=:user AND summary=:before AND version=1
            """), {"id": twin["id"], "user": account["id"], "before": original_summaries[twin["id"]],
                   "after": twin["summary"]})


def load_kaggle_catalog(session: Session, *, reviews: bool = True) -> dict[str, int]:
    """외부 상품을 넣는다. reviews=False 면 후기는 넣지 않는다(시작 경로, 후기는 백그라운드에서)."""
    directory = catalog_files.SEED_DIR
    catalog = catalog_files.read_catalog(directory)

    sample_inputs = [_load(name) for name in ("products.json", "reviews.json", "promotions.json")]
    sample_revision = hashlib.sha256(json.dumps(sample_inputs, sort_keys=True).encode()).hexdigest()

    def put_products(products):
        # Existing schemas retain user history when the demo replaces a discontinued example.
        _upsert(session, models.Product, [_pick(p, PRODUCT_COLS) for p in sample_inputs[0]["products"]], skip_unchanged=True)
        _upsert(session, models.Review, [{**_pick(r, REVIEW_COLS), "collected_at": _date(r.get("collected_at"))}
                for r in sample_inputs[1]["reviews"]], skip_unchanged=True)
        _upsert(session, models.Promotion, [_pick(p, PROMOTION_COLS) for p in sample_inputs[2]["promotions"]], skip_unchanged=True)
        _upgrade_sample_defaults(session)
        for offset in range(0, len(products), 150):
            rows = [_pick(p, PRODUCT_COLS) for p in products[offset:offset + 150]]
            _upsert(session, models.Product, rows, skip_unchanged=True)

    counts = {"products": catalog_files.load_products(session, catalog, put_products, sample_revision), "reviews": 0}
    if reviews:
        counts["reviews"] = load_kaggle_reviews(session) or 0
    return counts


def load_kaggle_reviews(session: Session) -> int | None:
    """후기 메타데이터(와 로컬 원문). 다른 세션이 적재 중이면 기다리지 않고 None."""
    directory = catalog_files.SEED_DIR
    return catalog_files.load_reviews(session, directory, catalog_files.read_catalog(directory))


def kaggle_reviews_pending(session: Session) -> bool:
    directory = catalog_files.SEED_DIR
    return catalog_files.reviews_pending(session, directory, catalog_files.read_catalog(directory))


def run_seed(session: Session, *, catalog_reviews: bool = True) -> dict[str, int]:
    """모든 시드를 upsert 한다. 테이블별로 넣은 행 수를 돌려준다. catalog_reviews=False 면 외부 후기는 뺀다."""
    now = datetime.now(timezone.utc)
    profiles = _load("accounts.json")["accounts"]
    if in_demo_scope():
        profiles = [*profiles, _public_preview_account()]
    accounts = _account_rows(now, profiles)
    seeded = _signal_user_rows(now)
    personas = _load("personas.json")
    counts: dict[str, int] = {}

    def put(model: type[models.Base], rows: list[dict[str, Any]]) -> None:
        name = model.__tablename__
        counts[name] = counts.get(name, 0) + _upsert(session, model, rows)

    put(models.User, accounts["users"] + seeded["users"])
    put(models.Consent, accounts["consents"] + seeded["consents"])
    put(models.Product, [_pick(p, PRODUCT_COLS) for p in _load("products.json")["products"]])
    put(models.Competitor, [_pick(c, COMPETITOR_COLS) for c in _load("competitors.json")["competitors"]])
    put(models.CompetitorOffer, seed_offer_rows())
    put(models.Promotion, [_pick(p, PROMOTION_COLS) for p in _load("promotions.json")["promotions"]])
    put(models.Review, [
        {**_pick(r, REVIEW_COLS), "collected_at": _date(r.get("collected_at"))}
        for r in _load("reviews.json")["reviews"]
    ])
    for table, total in load_kaggle_catalog(session, reviews=catalog_reviews).items():
        counts[table] += total
    put(models.Twin, accounts["twins"] + seeded["twins"])
    put(models.TwinCriterion, accounts["twin_criteria"] + seeded["twin_criteria"])
    put(models.RoutineItem, accounts["routine_items"] + seeded["routine_items"])

    panel = personas["panel"]
    put(models.Panel, [_pick(panel, ["id", "name", "filters", "created_by"])])
    put(models.PanelMember, [
        {
            "id": p["id"],
            "panel_id": panel["id"],
            "kind": p["kind"],
            "twin_id": None,
            "persona": {"label": p["label"], "type": p["type"], "criteria": p["criteria"], "routine": p["routine"]},
            "holdout_total": None,
            "holdout_match": None,
        }
        for p in personas["personas"]
    ])
    put(models.ValidationQuestion, [
        _pick(q, ["id", "pool", "prompt", "options", "data_label"])
        for q in _load("validation_questions.json")["validation_questions"]
    ])
    put(models.Recommendation, seeded["recommendations"])
    put(models.Signal, seeded["signals"])
    session.flush()
    return counts


def reset_demo(session: Session) -> dict[str, int]:
    """Restore the disposable demo schema. Never run on application accounts."""
    demo_schema = get_settings().demo_db_schema
    if not in_demo_scope() or session.scalar(text("SELECT current_schema()")) != demo_schema:
        raise ApiError(403, "FORBIDDEN")
    tables = (
        "users", "consents", "brand_research_consents", "promotions", "review_feedback",
        "twins", "twin_criteria", "routine_items", "conversations", "messages",
        "validation_questions", "validation_sessions", "validation_items", "twin_tests",
        "recommendations", "signals", "competitors", "competitor_offers", "competitor_changes",
        "panels", "panel_members", "missions", "mission_steps", "strategies", "simulation_results",
        "experiments", "experiment_exposures", "launch_tests",
    )
    schema = session.get_bind().dialect.identifier_preparer.quote_identifier(demo_schema)
    session.execute(text(f"LOCK TABLE {schema}.users IN EXCLUSIVE MODE"))
    if session.scalar(non_fixture_account_query()) is not None:
        raise ApiError(409, "CONFLICT")
    session.execute(text("TRUNCATE TABLE " + ", ".join(f'{schema}."{name}"' for name in tables)))
    counts = run_seed(session, catalog_reviews=False)
    if get_settings().seed_demo_panel:
        counts["demo_panel_users"] = seed_demo_panel(session)
    return counts
