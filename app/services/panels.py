"""AI Consumer Panel. 기준: docs/05 4절, docs/06 8절.

- 패널은 조건에 맞고 marketing 동의가 있으며 재검증(HOLDOUT)을 끝낸 실제 Twin을 먼저 넣고,
  모자라면 시연용 페르소나(시드 pnl_default 의 구성원)로 채운다. 두 수를 따로 돌려준다.
- `run_panel`은 구성원마다 `predict_choice`를 한 번 부른다. 동시에 4개까지. 구성원끼리 답을 보지 않는다.
- 관리자 응답에는 가명만 넣는다. 실제 Twin의 이름, 이메일, 사용자 ID를 쓰지 않는다.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ai.client import AiMeta, run_task
from ai.guards import find_avoided_ingredients
from ai.tasks.predict_choice import ChoiceMember, ChoiceOption, MemberCriterion, PredictChoiceInput, PredictChoiceOutput
from ai.trace import Trace
from core.errors import ApiError
from core.ids import new_id
from db.models import Consent, Panel, PanelMember, RoutineItem, Twin, TwinCriterion, User, ValidationSession
from schemas.mission import Panel as PanelOut
from schemas.mission import PanelFilters, PanelMember as PanelMemberOut, Score

DEFAULT_PANEL_ID = "pnl_default"
PANEL_CONCURRENCY = 4


@dataclass
class RunMember:
    """패널 실험에 넣는 구성원 한 명."""

    id: str
    kind: str
    label: str
    type: str
    criteria: list[dict[str, Any]]
    routine: list[str]
    avoid: list[str] = field(default_factory=list)
    holdout: Score | None = None


def _criterion_text(c: dict[str, Any]) -> str:
    value = c.get("value")
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    return f"{c.get('key')}: {value}" + (" (필수)" if c.get("required") else "")


def _avoid(criteria: list[dict[str, Any]]) -> list[str]:
    out = []
    for c in criteria:
        if c.get("key") == "avoid_ingredient" and c.get("required"):
            values = c.get("value") if isinstance(c.get("value"), list) else [c.get("value")]
            out += [str(v) for v in values if v]
    return out


def _real_twins(db: Session, filters: PanelFilters, limit: int) -> list[tuple[Twin, User, ValidationSession]]:
    """조건에 맞고 marketing 동의가 있으며 HOLDOUT 재검증을 끝낸 Twin."""
    stmt = (
        select(Twin, User, ValidationSession)
        .join(User, User.id == Twin.user_id)
        .join(Consent, Consent.user_id == User.id)
        .join(ValidationSession, ValidationSession.twin_id == Twin.id)
        .where(User.role == "USER", Consent.marketing.is_(True), ValidationSession.kind == "HOLDOUT",
               ValidationSession.completed_at.is_not(None))
        .order_by(ValidationSession.completed_at.desc())
    )
    if filters.country:
        stmt = stmt.where(User.country == filters.country)
    if filters.first_time_buyer is not None and filters.category:
        has = User.first_time_categories.contains([filters.category])
        stmt = stmt.where(has if filters.first_time_buyer else ~has)
    seen: set[str] = set()
    out = []
    for twin, user, session in db.execute(stmt).all():
        if twin.id in seen:
            continue
        seen.add(twin.id)
        out.append((twin, user, session))
        if len(out) >= limit:
            break
    return out


def build_panel(db: Session, name: str, filters: PanelFilters, size: int, created_by: str | None) -> Panel:
    """실제 Twin을 먼저, 모자라면 시연용 페르소나로 채운 패널을 만든다."""
    panel = Panel(id=new_id("pnl"), name=name, filters=filters.model_dump(by_alias=True, mode="json"),
                  created_by=created_by)
    db.add(panel)
    db.flush()
    count = 0
    for twin, _user, session in _real_twins(db, filters, size):
        db.add(PanelMember(id=new_id("pmb"), panel_id=panel.id, kind="REAL_VALIDATED", twin_id=twin.id, persona=None,
                           holdout_total=session.total, holdout_match=session.match_count))
        count += 1
    if count < size:
        personas = db.scalars(
            select(PanelMember).where(PanelMember.panel_id == DEFAULT_PANEL_ID, PanelMember.kind == "DEMO_PERSONA")
            .order_by(PanelMember.id)
        ).all()
        if filters.types:
            personas = [p for p in personas if (p.persona or {}).get("type") in filters.types]
        for p in personas[: size - count]:
            db.add(PanelMember(id=new_id("pmb"), panel_id=panel.id, kind="DEMO_PERSONA", twin_id=None,
                               persona=dict(p.persona or {}), holdout_total=None, holdout_match=None))
    db.flush()
    return panel


def _members(db: Session, panel_id: str) -> list[PanelMember]:
    consented = (select(Twin.id).join(Consent, Consent.user_id == Twin.user_id)
                 .where(Twin.id == PanelMember.twin_id, Consent.marketing.is_(True)).exists())
    allowed = or_(PanelMember.kind == "DEMO_PERSONA", and_(PanelMember.kind == "REAL_VALIDATED", consented))
    return list(db.scalars(select(PanelMember).where(PanelMember.panel_id == panel_id, allowed)
                           .order_by(PanelMember.kind.desc(), PanelMember.id)))


def run_members(db: Session, panel_id: str) -> list[RunMember]:
    """패널 실험에 넣을 구성원. 실제 Twin은 활성 기준과 루틴을, 페르소나는 시드 값을 쓴다."""
    out = []
    for m in _members(db, panel_id):
        if m.kind == "REAL_VALIDATED" and m.twin_id:
            twin = db.get(Twin, m.twin_id)
            user = db.get(User, twin.user_id) if twin else None
            crits = db.scalars(select(TwinCriterion).where(TwinCriterion.twin_id == m.twin_id,
                                                           TwinCriterion.active.is_not(False))).all()
            criteria = [{"key": c.key, "value": c.value, "required": bool(c.required)} for c in crits]
            routine = [r.category for r in db.scalars(select(RoutineItem).where(
                RoutineItem.user_id == (twin.user_id if twin else None), RoutineItem.status != "STOPPED")).all()]
            label = f"{user.alias}의 Twin" if user and user.alias else "실제 Twin"
            holdout = Score(total=m.holdout_total, match=m.holdout_match or 0) if m.holdout_total is not None else None
            out.append(RunMember(m.id, m.kind, label, "실제 Twin", criteria, routine, _avoid(criteria), holdout))
        else:
            p = m.persona or {}
            criteria = list(p.get("criteria") or [])
            out.append(RunMember(m.id, "DEMO_PERSONA", str(p.get("label", "")), str(p.get("type", "")), criteria,
                                 list(p.get("routine") or []), _avoid(criteria)))
    return out


def panel_out(db: Session, panel: Panel) -> PanelOut:
    members = []
    for rm in run_members(db, panel.id):
        members.append(PanelMemberOut(id=rm.id, kind=rm.kind, label=rm.label, type=rm.type, holdout=rm.holdout,
                                      key_criteria=[_criterion_text(c) for c in rm.criteria]))
    real = sum(1 for m in members if m.kind == "REAL_VALIDATED")
    return PanelOut(id=panel.id, name=panel.name or "", filters=PanelFilters.model_validate(panel.filters or {}),
                    size=len(members), real_validated=real, demo_persona=len(members) - real, members=members)


def get_panel(db: Session, panel_id: str) -> Panel:
    panel = db.get(Panel, panel_id)
    if panel is None:
        raise ApiError(404)
    return panel


def list_panels(db: Session) -> list[Panel]:
    return list(db.scalars(select(Panel).order_by(Panel.created_at.desc(), Panel.id)).all())


# ---------------------------------------------------------------- run_panel


@dataclass
class StrategyOption:
    """패널에 보여 줄 선택지 하나(코드가 만든 값)."""

    strategy_id: str
    label: str
    composition: str
    promotion_type: str
    benefit_text: str
    price_usd: float
    includes_categories: list[str]
    ingredient_labels: list[str]          # 본 상품(세트면 세트 전체)의 전성분
    sample_labels: list[str]              # 샘플 선택지마다 전성분


@dataclass
class MemberChoice:
    member: RunMember
    strategy_id: str | None
    reason: str
    mode: str


def _option_for(member: RunMember, opt: StrategyOption) -> ChoiceOption:
    blocked = any(find_avoided_ingredients(member.avoid, label) for label in opt.ingredient_labels)
    samples_ok = sum(1 for label in opt.sample_labels if not find_avoided_ingredients(member.avoid, label))
    return ChoiceOption(
        key=opt.label, composition=opt.composition, promotion_type=opt.promotion_type, benefit_text=opt.benefit_text,
        price_usd=opt.price_usd, includes_categories=opt.includes_categories, blocked_by_required=blocked,
        samples_total=len(opt.sample_labels), samples_ok=samples_ok,
    )


def run_panel(members: list[RunMember], options: list[StrategyOption], trace: Trace | None = None
              ) -> tuple[list[MemberChoice], str]:
    """구성원마다 predict_choice 한 번. (결과, 대표 ai 모드). 하나라도 규칙으로 내려가면 FALLBACK_RULE."""
    by_label = {o.label: o for o in options}

    def one(member: RunMember) -> tuple[RunMember, PredictChoiceOutput, AiMeta]:
        inp = PredictChoiceInput(
            member=ChoiceMember(label=member.label, type=member.type,
                                criteria=[MemberCriterion(key=str(c.get("key")), value=c.get("value"),
                                                          required=bool(c.get("required"))) for c in member.criteria],
                                routine=member.routine),
            options=[_option_for(member, o) for o in options],
        )
        out, ai = run_task("predict_choice", inp, PredictChoiceOutput, trace=trace)
        return member, out, ai

    with ThreadPoolExecutor(max_workers=PANEL_CONCURRENCY) as pool:
        futures = [pool.submit(copy_context().run, one, member) for member in members]
        results = [future.result() for future in futures]
    choices = []
    mode = "MODEL"
    for member, out, ai in results:
        if ai.mode != "MODEL":
            mode = "FALLBACK_RULE"
        opt = by_label.get(out.option_key)
        choices.append(MemberChoice(member=member, strategy_id=opt.strategy_id if opt else None, reason=out.reason,
                                    mode=ai.mode))
    return choices, mode
