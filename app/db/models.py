"""SQLAlchemy 모델. 기준: docs/03-데이터-명세서.md 3절. 테이블과 열 이름은 문서와 글자까지 같다.

- 기본 키는 TEXT. 시각은 TIMESTAMPTZ(UTC). 금액은 NUMERIC(8,2). 목록과 구조는 JSONB.
- 모든 테이블에 created_at.
- 테이블 정의를 바꾸면 SCHEMA_VERSION 기본값과 k8s/deployment.yaml의 값을 함께 올린다.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from core.config import get_settings

TZ = TIMESTAMP(timezone=True)
MONEY = Numeric(8, 2)
PCT = Numeric(5, 2)


class Base(DeclarativeBase):
    pass


class _Row:
    """모든 테이블의 created_at."""

    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now(), nullable=False)


def _pk() -> Mapped[str]:
    return mapped_column(Text, primary_key=True)


def _fk(target: str, **kw: Any) -> Any:
    return ForeignKey(target, **kw)


# ---------- 3-1. 계정과 동의 ----------
class User(_Row, Base):
    __tablename__ = "users"
    id: Mapped[str] = _pk()
    email: Mapped[str | None] = mapped_column(Text, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    role: Mapped[str | None] = mapped_column(Text)
    google_sub: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)  # 구글의 사용자 식별값
    email_verified: Mapped[bool | None] = mapped_column(Boolean, server_default=text("false"))
    display_name: Mapped[str | None] = mapped_column(Text)
    alias: Mapped[str | None] = mapped_column(Text, unique=True)  # 관리자 화면용 가명 U-0001
    locale: Mapped[str | None] = mapped_column(Text, server_default=text("'en'"))
    country: Mapped[str | None] = mapped_column(Text, server_default=text("'US'"))
    first_time_categories: Mapped[list | None] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    data_label: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool | None] = mapped_column(Boolean, server_default=text("false"))


class Consent(_Row, Base):
    __tablename__ = "consents"
    user_id: Mapped[str] = mapped_column(Text, _fk("users.id"), primary_key=True)
    personalization: Mapped[bool | None] = mapped_column(Boolean)
    marketing: Mapped[bool | None] = mapped_column(Boolean)
    experiment: Mapped[bool | None] = mapped_column(Boolean)
    updated_at: Mapped[datetime | None] = mapped_column(TZ)


class BrandResearchConsent(_Row, Base):
    __tablename__ = "brand_research_consents"
    __table_args__ = (
        Index("ix_brand_research_participants", "brand", "user_id", postgresql_where=text("granted")),
    )

    user_id: Mapped[str] = mapped_column(Text, _fk("users.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str] = mapped_column(Text, primary_key=True)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(TZ, nullable=False, server_default=func.now())


# ---------- 3-2. 상품, 후기, 프로모션 ----------
class Product(_Row, Base):
    __tablename__ = "products"
    id: Mapped[str] = _pk()
    brand: Mapped[str | None] = mapped_column(Text)
    name: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    price_usd: Mapped[Decimal | None] = mapped_column(MONEY)
    volume_ml: Mapped[int | None] = mapped_column(Integer)
    unit_cost_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    sample_cost_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    texture: Mapped[str | None] = mapped_column(Text)
    finish: Mapped[str | None] = mapped_column(Text)
    scent: Mapped[str | None] = mapped_column(Text)
    key_ingredients: Mapped[list | None] = mapped_column(JSONB)
    full_ingredients: Mapped[str | None] = mapped_column(Text)
    usage_note: Mapped[str | None] = mapped_column(Text)
    set_items: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_label: Mapped[str | None] = mapped_column(Text)


class Review(_Row, Base):
    __tablename__ = "reviews"
    id: Mapped[str] = _pk()
    product_id: Mapped[str | None] = mapped_column(Text, _fk("products.id"))
    lang: Mapped[str | None] = mapped_column(Text)
    text_original: Mapped[str | None] = mapped_column(Text)
    text_translated: Mapped[dict | None] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewer_attrs: Mapped[dict | None] = mapped_column(JSONB)
    used_with: Mapped[list | None] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    source: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    collected_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    embedding: Mapped[Any] = mapped_column(Vector(get_settings().embedding_dim), nullable=True)
    data_label: Mapped[str | None] = mapped_column(Text)


class Promotion(_Row, Base):
    __tablename__ = "promotions"
    id: Mapped[str] = _pk()
    product_id: Mapped[str | None] = mapped_column(Text, _fk("products.id"))
    type: Mapped[str | None] = mapped_column(Text)
    label: Mapped[str | None] = mapped_column(Text)
    discount_pct: Mapped[Decimal | None] = mapped_column(PCT, nullable=True)
    price_after_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    min_order_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    gift_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_options: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    # experiments.promotion_id 와 서로 가리키므로 테이블을 만든 뒤 제약을 건다
    experiment_id: Mapped[str | None] = mapped_column(
        Text, _fk("experiments.id", use_alter=True, name="fk_promotions_experiment_id"), nullable=True
    )
    active: Mapped[bool | None] = mapped_column(Boolean, server_default=text("true"))
    data_label: Mapped[str | None] = mapped_column(Text)


class ReviewFeedback(_Row, Base):
    __tablename__ = "review_feedback"
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    review_id: Mapped[str | None] = mapped_column(Text, _fk("reviews.id"))
    helpful: Mapped[bool | None] = mapped_column(Boolean)


# ---------- 3-3. Twin ----------
class Twin(_Row, Base):
    __tablename__ = "twins"
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"), unique=True)
    status: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int | None] = mapped_column(Integer, server_default=text("1"))
    updated_at: Mapped[datetime | None] = mapped_column(TZ)


class TwinCriterion(_Row, Base):
    __tablename__ = "twin_criteria"
    id: Mapped[str] = _pk()
    twin_id: Mapped[str | None] = mapped_column(Text, _fk("twins.id"))
    key: Mapped[str | None] = mapped_column(Text)
    value: Mapped[Any] = mapped_column(JSONB)
    condition: Mapped[str | None] = mapped_column(Text, nullable=True)
    required: Mapped[bool | None] = mapped_column(Boolean, server_default=text("false"))
    weight: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), server_default=text("1.0"))
    origin: Mapped[str | None] = mapped_column(Text)
    confirmed: Mapped[bool | None] = mapped_column(Boolean)
    source_utterance: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool | None] = mapped_column(Boolean, server_default=text("true"))
    superseded_by: Mapped[str | None] = mapped_column(Text, nullable=True)


class RoutineItem(_Row, Base):
    __tablename__ = "routine_items"
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"), index=True)
    product_id: Mapped[str | None] = mapped_column(Text, _fk("products.id"), nullable=True)
    custom_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(Text)
    slot: Mapped[str | None] = mapped_column(Text)
    step_order: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class Conversation(_Row, Base):
    __tablename__ = "conversations"
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    context: Mapped[dict | None] = mapped_column(JSONB)


class Message(_Row, Base):
    __tablename__ = "messages"
    id: Mapped[str] = _pk()
    conversation_id: Mapped[str | None] = mapped_column(Text, _fk("conversations.id"))
    role: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    lang: Mapped[str | None] = mapped_column(Text)
    trace_id: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------- 3-4. 검증 ----------
class ValidationQuestion(_Row, Base):
    __tablename__ = "validation_questions"
    id: Mapped[str] = _pk()
    pool: Mapped[str | None] = mapped_column(Text)  # 'CALIBRATION' | 'HOLDOUT'
    prompt: Mapped[str | None] = mapped_column(Text)
    options: Mapped[list | None] = mapped_column(JSONB)
    data_label: Mapped[str | None] = mapped_column(Text)


class ValidationSession(_Row, Base):
    __tablename__ = "validation_sessions"
    id: Mapped[str] = _pk()
    twin_id: Mapped[str | None] = mapped_column(Text, _fk("twins.id"))
    kind: Mapped[str | None] = mapped_column(Text)
    twin_version: Mapped[int | None] = mapped_column(Integer)
    total: Mapped[int | None] = mapped_column(Integer)
    match_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)


class ValidationItem(_Row, Base):
    __tablename__ = "validation_items"
    __table_args__ = (
        # actual_option 을 쓸 때 predicted_at 이 이미 있어야 하고 answered_at > predicted_at
        CheckConstraint(
            "actual_option IS NULL OR (predicted_at IS NOT NULL AND answered_at IS NOT NULL "
            "AND answered_at > predicted_at)",
            name="ck_validation_items_answer_after_prediction",
        ),
    )
    id: Mapped[str] = _pk()
    session_id: Mapped[str | None] = mapped_column(Text, _fk("validation_sessions.id"))
    question_id: Mapped[str | None] = mapped_column(Text, _fk("validation_questions.id"))
    predicted_option: Mapped[str | None] = mapped_column(Text)
    predicted_reason: Mapped[str | None] = mapped_column(Text)
    predicted_at: Mapped[datetime | None] = mapped_column(TZ)
    predicted_mode: Mapped[str | None] = mapped_column(Text)
    actual_option: Mapped[str | None] = mapped_column(Text, nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    mismatch_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------- 3-5. 평가, 추천, 신호 ----------
class TwinTest(_Row, Base):
    __tablename__ = "twin_tests"
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    kind: Mapped[str | None] = mapped_column(Text)
    target: Mapped[dict | None] = mapped_column(JSONB)
    result: Mapped[dict | None] = mapped_column(JSONB)
    ai_mode: Mapped[str | None] = mapped_column(Text)
    trace_id: Mapped[str | None] = mapped_column(Text, nullable=True)


class Recommendation(_Row, Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    query: Mapped[dict | None] = mapped_column(JSONB)
    items: Mapped[list | None] = mapped_column(JSONB)
    hold_suggested: Mapped[bool | None] = mapped_column(Boolean)
    ai_mode: Mapped[str | None] = mapped_column(Text)


class Signal(_Row, Base):
    __tablename__ = "signals"
    __table_args__ = (Index("ix_signals_user_created", "user_id", "created_at"),)
    id: Mapped[str] = _pk()
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    product_id: Mapped[str | None] = mapped_column(Text, _fk("products.id"), nullable=True)
    kind: Mapped[str | None] = mapped_column(Text)
    text_original: Mapped[str | None] = mapped_column(Text)
    lang: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    classified_by: Mapped[str | None] = mapped_column(Text)
    classifier_confidence: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    competitor_id: Mapped[str | None] = mapped_column(Text, _fk("competitors.id"), nullable=True)
    compare_basis: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(Text)
    recommendation_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    exposure_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_label: Mapped[str | None] = mapped_column(Text)


# ---------- 3-6. 경쟁사 ----------
class Competitor(_Row, Base):
    __tablename__ = "competitors"
    id: Mapped[str] = _pk()
    name: Mapped[str | None] = mapped_column(Text)
    site_url: Mapped[str | None] = mapped_column(Text)
    is_own: Mapped[bool | None] = mapped_column(Boolean, server_default=text("false"))
    positioning_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    positioning_quotes: Mapped[list | None] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    data_label: Mapped[str | None] = mapped_column(Text)


class CompetitorOffer(_Row, Base):
    __tablename__ = "competitor_offers"
    id: Mapped[str] = _pk()
    competitor_id: Mapped[str | None] = mapped_column(Text, _fk("competitors.id"))
    offer_type: Mapped[str | None] = mapped_column(Text)
    product_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    volume_ml: Mapped[int | None] = mapped_column(Integer, nullable=True)
    benefit_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    discount_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    discount_pct: Mapped[Decimal | None] = mapped_column(PCT, nullable=True)
    min_order_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    free_shipping_threshold_usd: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    condition_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text)
    source_quotes: Mapped[dict | None] = mapped_column(JSONB)
    quotes_verified: Mapped[dict | None] = mapped_column(JSONB)
    checked_at: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str | None] = mapped_column(Text)
    data_label: Mapped[str | None] = mapped_column(Text)


class CompetitorChange(_Row, Base):
    __tablename__ = "competitor_changes"
    id: Mapped[str] = _pk()
    competitor_id: Mapped[str | None] = mapped_column(Text, _fk("competitors.id"))
    before_offer_id: Mapped[str | None] = mapped_column(Text, _fk("competitor_offers.id"))
    after_offer_id: Mapped[str | None] = mapped_column(Text, _fk("competitor_offers.id"))
    summary: Mapped[str | None] = mapped_column(Text)
    impact: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    detected_at: Mapped[datetime | None] = mapped_column(TZ)
    data_label: Mapped[str | None] = mapped_column(Text)


# ---------- 3-7. 패널, 미션, 실험 ----------
class Panel(_Row, Base):
    __tablename__ = "panels"
    id: Mapped[str] = _pk()
    name: Mapped[str | None] = mapped_column(Text)
    filters: Mapped[dict | None] = mapped_column(JSONB)
    created_by: Mapped[str | None] = mapped_column(Text, _fk("users.id"))


class PanelMember(_Row, Base):
    __tablename__ = "panel_members"
    id: Mapped[str] = _pk()
    panel_id: Mapped[str | None] = mapped_column(Text, _fk("panels.id"))
    kind: Mapped[str | None] = mapped_column(Text)
    twin_id: Mapped[str | None] = mapped_column(Text, _fk("twins.id"), nullable=True)
    persona: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    holdout_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    holdout_match: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Mission(_Row, Base):
    __tablename__ = "missions"
    id: Mapped[str] = _pk()
    admin_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    goal_text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    panel_id: Mapped[str | None] = mapped_column(Text, _fk("panels.id"), nullable=True)
    current_step: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime | None] = mapped_column(TZ)


class MissionStep(_Row, Base):
    __tablename__ = "mission_steps"
    __table_args__ = (UniqueConstraint("mission_id", "step_no", name="uq_mission_steps_mission_step"),)
    id: Mapped[str] = _pk()
    mission_id: Mapped[str | None] = mapped_column(Text, _fk("missions.id"))
    step_no: Mapped[int | None] = mapped_column(Integer)
    key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    run_count: Mapped[int | None] = mapped_column(Integer, server_default=text("0"))
    output: Mapped[Any] = mapped_column(JSONB, nullable=True)
    ai_mode: Mapped[str | None] = mapped_column(Text, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_patch: Mapped[Any] = mapped_column(JSONB, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Strategy(_Row, Base):
    __tablename__ = "strategies"
    id: Mapped[str] = _pk()
    mission_id: Mapped[str | None] = mapped_column(Text, _fk("missions.id"))
    round: Mapped[int | None] = mapped_column(Integer)
    label: Mapped[str | None] = mapped_column(Text)
    composition: Mapped[str | None] = mapped_column(Text)
    product_ids: Mapped[list | None] = mapped_column(JSONB)
    promotion_type: Mapped[str | None] = mapped_column(Text)
    benefit_text: Mapped[str | None] = mapped_column(Text)
    price_usd: Mapped[Decimal | None] = mapped_column(MONEY)
    promo_cost_usd: Mapped[Decimal | None] = mapped_column(MONEY)
    target_rule: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    quantity_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[Any] = mapped_column(JSONB)


class SimulationResult(_Row, Base):
    __tablename__ = "simulation_results"
    id: Mapped[str] = _pk()
    mission_id: Mapped[str | None] = mapped_column(Text, _fk("missions.id"))
    round: Mapped[int | None] = mapped_column(Integer)
    panel_member_id: Mapped[str | None] = mapped_column(Text, _fk("panel_members.id"))
    choice_strategy_id: Mapped[str | None] = mapped_column(Text, nullable=True)  # NULL 이면 구매하지 않음
    reason: Mapped[str | None] = mapped_column(Text)
    ai_mode: Mapped[str | None] = mapped_column(Text)


class Experiment(_Row, Base):
    __tablename__ = "experiments"
    id: Mapped[str] = _pk()
    mission_id: Mapped[str | None] = mapped_column(Text, _fk("missions.id"))
    strategy_id: Mapped[str | None] = mapped_column(Text, _fk("strategies.id"))
    status: Mapped[str | None] = mapped_column(Text)
    target_rule: Mapped[dict | None] = mapped_column(JSONB)
    quantity_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)
    promotion_id: Mapped[str | None] = mapped_column(Text, _fk("promotions.id"))
    recheck_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(TZ)


class ExperimentExposure(_Row, Base):
    __tablename__ = "experiment_exposures"
    __table_args__ = (UniqueConstraint("experiment_id", "user_id", name="uq_experiment_exposures_experiment_user"),)
    id: Mapped[str] = _pk()
    experiment_id: Mapped[str | None] = mapped_column(Text, _fk("experiments.id"))
    user_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    outcome: Mapped[str | None] = mapped_column(Text)
    twin_check: Mapped[dict | None] = mapped_column(JSONB)
    choice: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    reason_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)


# ---------- 3-8. 기록과 품질 ----------
class AgentTrace(_Row, Base):
    __tablename__ = "agent_traces"
    id: Mapped[str] = _pk()
    agent: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[str | None] = mapped_column(Text)
    # [{seq, type:'tool'|'model'|'guard', name, inputSummary, outputSummary, ms, ok}]
    steps: Mapped[list | None] = mapped_column(JSONB)
    started_at: Mapped[datetime | None] = mapped_column(TZ)
    finished_at: Mapped[datetime | None] = mapped_column(TZ)


class LlmCall(_Row, Base):
    __tablename__ = "llm_calls"
    id: Mapped[str] = _pk()
    task: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    ok: Mapped[bool | None] = mapped_column(Boolean)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)


class EvalRun(_Row, Base):
    __tablename__ = "eval_runs"
    id: Mapped[str] = _pk()
    task: Mapped[str | None] = mapped_column(Text)
    total: Mapped[int | None] = mapped_column(Integer)
    model_correct: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_correct: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[Any] = mapped_column(JSONB)
    ran_at: Mapped[datetime | None] = mapped_column(TZ)


class AuditLog(_Row, Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = _pk()
    actor_id: Mapped[str | None] = mapped_column(Text)
    action: Mapped[str | None] = mapped_column(Text)
    entity: Mapped[str | None] = mapped_column(Text)
    entity_id: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[Any] = mapped_column(JSONB)


# ---------- 3-9. 출시 시뮬레이션 ----------
class LaunchTest(_Row, Base):
    __tablename__ = "launch_tests"
    id: Mapped[str] = _pk()
    admin_id: Mapped[str | None] = mapped_column(Text, _fk("users.id"))
    title: Mapped[str | None] = mapped_column(Text)
    concept: Mapped[Any] = mapped_column(JSONB)                       # ProductConcept (4-4)
    plan: Mapped[Any] = mapped_column(JSONB)                          # LaunchPlan
    status: Mapped[str | None] = mapped_column(Text)                  # LaunchTestStatus
    result: Mapped[Any] = mapped_column(JSONB, nullable=True)         # 원안의 LaunchResult
    proposal: Mapped[Any] = mapped_column(JSONB, nullable=True)       # LaunchProposal. 반려하면 round 가 오른다
    revised_concept: Mapped[Any] = mapped_column(JSONB, nullable=True)
    revised_result: Mapped[Any] = mapped_column(JSONB, nullable=True)
    decisions: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))  # [{stage, action, note, at}]
    ai_mode: Mapped[str | None] = mapped_column(Text)
    trace_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_label: Mapped[str | None] = mapped_column(Text)


# demo/reset 이 지우지 않는 테이블. 품질 기록과 감사 기록은 남긴다 (docs/05 9절)
KEEP_ON_RESET = frozenset({"agent_traces", "llm_calls", "eval_runs", "audit_logs"})
