"""CMO 전략 에이전트의 9단계 상태 기계. 기준: docs/06 4절, docs/05 5절.

- 단계: PENDING → RUNNING → WAITING_DECISION → DONE. 실패 FAILED, 건너뜀 SKIPPED, 다시 돌아야 하면 STALE.
- 미션: 단계가 도는 동안 RUNNING, 결정을 기다리면 WAITING_DECISION, 9단계 ACK 뒤 COMPLETED, 실패하면 FAILED.
- 결정을 받으면 그 단계는 DONE 이 되고 `advance()`가 번호 순으로 다음 PENDING·STALE 단계를 실행한다.
  번호가 더 앞선 단계가 결정을 기다리면 거기서 멈춘다.
- 다시 실행되는 ACK 단계(2, 3, 5)는 두 번째부터 기다리지 않는다. 승인 단계(4, 6, 7, 8)는 매번 기다린다.
- 상태는 모두 DB에 둔다. 단계 실행은 스레드 풀(작업자 4). 테스트는 `set_runner(MissionRunner(sync=True))`로
  같은 스레드에서 돌린다.
- 실행기는 미션 행을 잠근 트랜잭션에서 단계를 실행한다. 주기적으로 미등록 작업과 만료된 실행을 회수한다.

허용되지 않은 결정과 대기 상태가 아닌 단계는 409. 6·7·8단계 REJECT 에 사유가 없으면 422.
실험 재검토(recheck_experiment): KEEP 은 실험을 ACTIVE 로, REOPEN 은 PAUSED 로 두고 3, 6, 7, 8단계를 다시 실행한다.
예외: 1단계 REVISE 는 1단계가 이미 DONE 이어도 받는다(T-21: 1~3단계를 지난 뒤 대상을 고친다).
미션이 결정을 기다리는 중이고, 도는 단계가 없고, 실험을 만들기 전일 때만이다.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import copy_context
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select

from ai.trace import Trace
from core.config import get_settings
from core.errors import ApiError
from core.ids import new_id
from core.isolation import demo_scope, in_demo_scope
from core.language import copy_text, request_language
from db.models import AgentTrace, AuditLog, Competitor, Experiment, Panel
from db.models import Mission as MissionRow
from db.models import MissionStep as StepRow
from db.models import Strategy as StrategyRow
from db.session import session_scope
from schemas.admin import SegmentFilter
from schemas.mission import DecisionRequest, MissionPlan
from schemas.mission_steps import ACK_STEPS, STEP_DEFS
from services import missions as svc
from services import pricing

logger = logging.getLogger("ai.mission_runner")

WORKERS = 4
STUCK_AFTER = timedelta(minutes=2)
MAX_REVISION_RUNS = 3

# 1단계 계획에서 고친 필드 → STALE 이 되는 단계 (docs/06 4-4절)
PLAN_STALE = {
    "segment": {2, 4, 5, 6},
    "competitorIds": {3, 6},
    "strategyTypes": {4, 5, 6},
    "panelFilters": {4, 5, 6},
    "assumptions": {6, 8},
}
# 실험 재검토에서 REOPEN 하면 다시 도는 단계 (docs/06 4-4절)
REOPEN_STALE = (3, 6, 7, 8)
_DICT_FIELDS = ("segment", "panelFilters", "assumptions")
_PLAN_KEYS = {"objective", "segment", "records", "competitorIds", "strategyTypes", "panelFilters", "assumptions"}
_STRATEGY_PATCH_KEYS = {"id", "label", "composition", "benefitText", "priceUsd", "rationale"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- 실행기


class MissionRunner:
    """단계 실행기. sync=True 면 submit 한 스레드에서 바로 돈다(테스트용)."""

    def __init__(self, *, sync: bool = False, workers: int = WORKERS) -> None:
        self.sync = sync
        self._pool = None if sync else ThreadPoolExecutor(max_workers=workers, thread_name_prefix="mission")
        self._stop = threading.Event()
        self._scanner: threading.Thread | None = None
        self._lock = threading.Lock()
        self._submitted: set[tuple[bool, str]] = set()

    def submit(self, mission_id: str) -> None:
        if self.sync:
            advance(mission_id)
            return
        key = (in_demo_scope(), mission_id)
        with self._lock:
            if self._stop.is_set() or key in self._submitted:
                return
            self._submitted.add(key)
            self._pool.submit(copy_context().run, self._work, key)

    def _work(self, key: tuple[bool, str]) -> None:
        try:
            _safe_advance(key[1])
        finally:
            with self._lock:
                self._submitted.discard(key)

    def start_recovery(self) -> None:
        with self._lock:
            if not self.sync and self._scanner is None:
                self._scanner = threading.Thread(target=self._scan, name="mission-recovery", daemon=True)
                self._scanner.start()

    def _scan(self) -> None:
        settings = get_settings()
        scopes = (False, True) if settings.demo_login_enabled or settings.demo_public_enabled else (False,)
        while not self._stop.is_set():
            for demo in scopes:
                try:
                    with demo_scope(demo):
                        self.recover()
                except Exception as exc:
                    logger.warning("mission recovery scan failed", extra={"error": type(exc).__name__})
            self._stop.wait(10)

    def recover(self, now: datetime | None = None) -> None:
        limit = (now or _now()) - STUCK_AFTER
        # A live executor holds its mission lock until all step changes commit. SKIP LOCKED
        # leaves long but healthy tasks alone, even when their nominal lease has expired.
        with session_scope() as db:
            available = db.scalars(select(MissionRow).where(MissionRow.status == "RUNNING")
                                   .order_by(MissionRow.id).with_for_update(skip_locked=True)).all()
            runnable = []
            for mission in available:
                running = db.scalars(select(StepRow).where(StepRow.mission_id == mission.id,
                                                           StepRow.status == "RUNNING")).all()
                if any(s.started_at and s.started_at > limit for s in running):
                    continue
                for step in running:
                    step.status = "PENDING" if step.output is None else "STALE"
                runnable.append(mission.id)
        for mission_id in runnable:
            self.submit(mission_id)

    def shutdown(self) -> None:
        self._stop.set()
        if self._scanner is not None:
            self._scanner.join()
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=True)


_runner: MissionRunner | None = None
_runner_lock = threading.Lock()


def get_runner() -> MissionRunner:
    global _runner
    with _runner_lock:
        if _runner is None:
            _runner = MissionRunner()
        return _runner


def set_runner(runner: MissionRunner | None) -> MissionRunner | None:
    """실행기를 바꾼다(테스트). 이전 실행기를 돌려준다."""
    global _runner
    with _runner_lock:
        old, _runner = _runner, runner
    return old


def stop_runner() -> None:
    runner = set_runner(None)
    if runner:
        runner.shutdown()


def _safe_advance(mission_id: str) -> None:
    try:
        advance(mission_id)
    except Exception as exc:  # noqa: BLE001 - 작업자 스레드에서 예외를 삼키지 않으면 조용히 사라진다
        logger.error("mission advance failed", extra={"mission": mission_id, "error": type(exc).__name__})


def _recheck_pending(db, mission_id: str) -> bool:
    """이 미션의 실험 가운데 재검토를 기다리는 것이 있는지. 있으면 미션 상태를 NEEDS_RECHECK 로 둔다."""
    return db.scalar(select(Experiment.id).where(Experiment.mission_id == mission_id,
                                                 Experiment.status == "NEEDS_RECHECK")) is not None


def _lock_mission(db, mission_id: str) -> MissionRow | None:
    return db.execute(select(MissionRow).where(MissionRow.id == mission_id).with_for_update()).scalar_one_or_none()


def _claim(mission_id: str) -> tuple[int, int] | None:
    """다음에 돌 단계를 RUNNING 으로 잡는다. 멈출 곳(결정 대기, 실패, 끝)이면 None."""
    with session_scope() as db:
        mission = _lock_mission(db, mission_id)
        if mission is None:
            return None
        rows = svc.step_rows(db, mission_id)
        if any(r.status == "RUNNING" for r in rows.values()):
            return None
        now = _now()
        for n in sorted(rows):
            step = rows[n]
            if step.status == "FAILED":
                mission.status, mission.current_step, mission.updated_at = "FAILED", n, now
                return None
            if step.status == "WAITING_DECISION":
                mission.status, mission.current_step, mission.updated_at = "WAITING_DECISION", n, now
                return None
            if step.status in ("PENDING", "STALE"):
                step.status = "RUNNING"
                step.run_count = (step.run_count or 0) + 1
                step.started_at, step.finished_at, step.error = now, None, None
                mission.status, mission.current_step, mission.updated_at = "RUNNING", n, now
                return n, step.run_count
        if rows.get(9) is not None and rows[9].status == "DONE":
            mission.status = "NEEDS_RECHECK" if _recheck_pending(db, mission_id) else "COMPLETED"
        mission.updated_at = now
        return None


@contextmanager
def _mission_language(db, mission_id: str):
    detail = db.scalar(select(AuditLog.detail).where(AuditLog.action == "MISSION_CREATE",
                                                     AuditLog.entity_id == mission_id))
    token = request_language.set("en" if detail and detail.get("language") == "en" else "ko")
    try:
        yield
    finally:
        request_language.reset(token)


def _execute(mission_id: str, step_no: int, run_count: int) -> bool:
    trace = Trace(agent="mission_runner", owner_id=mission_id)
    try:
        with session_scope() as db:
            mission = _lock_mission(db, mission_id)
            rows = svc.step_rows(db, mission_id)
            step = rows.get(step_no)
            if step is None or step.status != "RUNNING" or step.run_count != run_count:
                return False
            trace.add_step("tool", "start_step", input_summary=f"stepNo={step_no}, runCount={step.run_count}")
            had_output = step.output is not None
            with _mission_language(db, mission_id):
                result = svc.EXECUTORS[step_no](db, mission, rows, trace)
            wait = step_no not in ACK_STEPS or not had_output
            now = _now()
            step.output = result.output
            step.ai_mode = result.ai_mode
            step.trace_id = trace.id
            step.finished_at = now
            step.status = "WAITING_DECISION" if wait else "DONE"
            mission.status = "WAITING_DECISION" if wait else "RUNNING"
            mission.updated_at = now
        trace.finish()
        return True
    except Exception as exc:  # noqa: BLE001 - 단계 실패는 FAILED 로 남기고 화면까지 올리지 않는다
        logger.error("mission step failed", extra={"mission": mission_id, "step": step_no, "error": type(exc).__name__})
        trace.finish()
        with session_scope() as db:
            mission = _lock_mission(db, mission_id)
            step = svc.step_rows(db, mission_id).get(step_no)
            if step is None or step.status != "RUNNING" or step.run_count != run_count:
                return False
            step.status = "FAILED"
            with _mission_language(db, mission_id):
                step.error = copy_text(f"단계 실행 중 오류가 났습니다 ({type(exc).__name__}). 다시 실행할 수 있습니다.",
                                       f"This step failed ({type(exc).__name__}). You can retry it.")
            step.finished_at = _now()
            step.trace_id = trace.id
            mission.status, mission.current_step, mission.updated_at = "FAILED", step_no, _now()
        return False


def advance(mission_id: str) -> None:
    """번호 순으로 다음 PENDING·STALE 단계를 실행한다. 결정 대기, 실패, 끝에서 멈춘다."""
    while True:
        claim = _claim(mission_id)
        if claim is None:
            return
        if not _execute(mission_id, *claim):
            return


# ---------------------------------------------------------------- 미션 만들기와 읽기


def create_mission(admin_id: str, goal_text: str, panel_id: str | None) -> str:
    with session_scope() as db:
        if panel_id and db.get(Panel, panel_id) is None:
            raise ApiError(404, "NOT_FOUND", "패널을 찾을 수 없습니다.")
        now = _now()
        mission = MissionRow(id=new_id("msn"), admin_id=admin_id, goal_text=goal_text.strip(), status="RUNNING",
                             plan=None, panel_id=panel_id, current_step=1, updated_at=now)
        db.add(mission)
        db.flush()
        db.add(AuditLog(id=new_id("aud"), actor_id=admin_id, action="MISSION_CREATE", entity="mission",
                        entity_id=mission.id, detail={"language": request_language.get() or "ko"}))
        for d in STEP_DEFS:
            db.add(StepRow(id=new_id("mst"), mission_id=mission.id, step_no=d.no, key=d.key, status="PENDING",
                           run_count=0))
        mission_id = mission.id
    get_runner().submit(mission_id)
    return mission_id


def read_mission(mission_id: str):
    with session_scope() as db:
        mission = db.get(MissionRow, mission_id)
        if mission is None:
            raise ApiError(404, "NOT_FOUND", "미션을 찾을 수 없습니다.")
        return svc.mission_out(db, mission)


def list_missions():
    from schemas.mission import MissionBrief, MissionList

    with session_scope() as db:
        rows = db.scalars(select(MissionRow).order_by(MissionRow.updated_at.desc(), MissionRow.id)).all()
        return MissionList(items=[MissionBrief(id=m.id, goal_text=m.goal_text or "", status=m.status,
                                               current_step=m.current_step or 1, updated_at=svc.iso(m.updated_at))
                                  for m in rows])


# ---------------------------------------------------------------- 결정


def _mark_rerun(step: StepRow | None) -> None:
    """이미 돈 단계는 STALE, 아직 안 돈 단계는 PENDING."""
    if step is None:
        return
    step.status = "STALE" if (step.run_count or 0) > 0 else "PENDING"


def _bad(message: str, **details: Any) -> ApiError:
    return ApiError(422, "VALIDATION_ERROR", message, details=details or None)


def _norm(value: Any) -> Any:
    return value if not isinstance(value, dict) else {k: v for k, v in value.items() if v is not None}


def _revise_plan(db, mission: MissionRow, rows: dict[int, StepRow], patch: Any) -> dict[str, Any]:
    if not isinstance(patch, dict) or not patch:
        raise _bad("고칠 계획 값(patch)을 보내 주세요.")
    unknown = set(patch) - _PLAN_KEYS
    if unknown:
        raise _bad("계획에서 고칠 수 없는 값입니다.", fields=sorted(unknown))
    current = dict(mission.plan or {})
    merged = dict(current)
    for key, value in patch.items():
        if key in _DICT_FIELDS:
            if not isinstance(value, dict):
                raise _bad("값의 형식이 맞지 않습니다.", fields=[key])
            merged[key] = {**(current.get(key) or {}), **value}
        else:
            merged[key] = value
    try:
        plan = MissionPlan.model_validate(merged)
    except ValidationError:
        raise _bad("계획 값의 형식이 맞지 않습니다.") from None
    known = {c for c, in db.execute(select(Competitor.id)).all()}
    if any(cid not in known for cid in plan.competitor_ids):
        raise _bad("없는 경쟁사입니다.", fields=["competitorIds"])
    new_plan = svc.dump(plan)
    old_plan = svc.dump(MissionPlan.model_validate(current)) if current else {}
    changed = [k for k in patch if _norm(new_plan.get(k)) != _norm(old_plan.get(k))]
    stale: set[int] = set()
    for key in changed:
        stale |= PLAN_STALE.get(key, set())
    if "segment" in changed:
        stale |= {n for n in (7, 8) if (rows[n].run_count or 0) > 0}
    for n in stale:
        if rows[n].status == "SKIPPED" and (rows[n].run_count or 0) == 0:
            continue
        _mark_rerun(rows[n])
    if "panelFilters" in changed:
        mission.panel_id = None  # 바뀐 패널 조건으로 4단계가 패널을 새로 만든다
    mission.plan = new_plan
    out1 = dict(rows[1].output or {})
    out1["plan"] = new_plan
    rows[1].output = out1
    return {k: patch[k] for k in patch}


def _revise_candidates(db, mission: MissionRow, rows: dict[int, StepRow], patch: Any) -> dict[str, Any]:
    if not isinstance(patch, dict) or not (set(patch) & {"panelId", "strategies"}):
        raise _bad("panelId 나 strategies 를 보내 주세요.")
    if set(patch) - {"panelId", "strategies"}:
        raise _bad("4단계에서 고칠 수 없는 값입니다.", fields=sorted(set(patch) - {"panelId", "strategies"}))
    out4 = dict(rows[4].output or {})
    if patch.get("panelId") is not None:
        panel = db.get(Panel, str(patch["panelId"]))
        if panel is None:
            raise _bad("없는 패널입니다.", fields=["panelId"])
        mission.panel_id = panel.id
        pout = svc.panels.panel_out(db, panel)
        out4["panel"] = {"id": pout.id, "size": pout.size, "realValidated": pout.real_validated,
                         "demoPersona": pout.demo_persona}
    current = {s.id: s for s in svc.current_strategies(db, mission.id, rows)}
    by_label = {s.label: s for s in current.values()}
    for item in patch.get("strategies") or []:
        if not isinstance(item, dict) or set(item) - _STRATEGY_PATCH_KEYS:
            raise _bad("전략에서 고칠 수 있는 값은 구성, 혜택 문장, 가격, 근거 문장입니다.")
        s = current.get(item.get("id")) or by_label.get(item.get("label"))
        if s is None:
            raise _bad("없는 전략입니다.", fields=["strategies"])
        for key, attr in (("composition", "composition"), ("benefitText", "benefit_text"), ("rationale", "rationale")):
            if key in item:
                if not isinstance(item[key], str) or not item[key].strip():
                    raise _bad("문장이 비어 있습니다.", fields=[key])
                setattr(s, attr, item[key].strip())
        if "priceUsd" in item:
            try:
                price = float(item["priceUsd"])
            except (TypeError, ValueError):
                raise _bad("가격은 수로 보내 주세요.", fields=["priceUsd"]) from None
            if price <= 0:
                raise _bad("가격은 0보다 커야 합니다.", fields=["priceUsd"])
            main = db.get(svc.Product, (s.product_ids or [""])[0])
            s.price_usd = pricing.money(price)
            if s.promotion_type in ("DISCOUNT", "BUNDLE_DISCOUNT") and main is not None:
                s.promo_cost_usd = pricing.mission_promo_cost(s.promotion_type, main.price_usd, s.price_usd)
    db.flush()
    out4["strategies"] = [svc.dump(svc.strategy_out(s)) for s in svc.current_strategies(db, mission.id, rows)]
    rows[4].output = out4
    for n in (5, 6):
        _mark_rerun(rows[n]) if (rows[n].run_count or 0) > 0 else None
    return dict(patch)


def _revise_final(rows: dict[int, StepRow], patch: Any) -> dict[str, Any]:
    if not isinstance(patch, dict) or not (set(patch) & {"quantityCap", "targetRule"}):
        raise _bad("quantityCap 이나 targetRule 을 보내 주세요.")
    if set(patch) - {"quantityCap", "targetRule"}:
        raise _bad("8단계에서 고칠 수 없는 값입니다.", fields=sorted(set(patch) - {"quantityCap", "targetRule"}))
    clean: dict[str, Any] = {}
    if "quantityCap" in patch:
        cap = patch["quantityCap"]
        if cap is not None and (not isinstance(cap, int) or isinstance(cap, bool) or cap < 1):
            raise _bad("수량 상한은 1 이상의 정수입니다.", fields=["quantityCap"])
        clean["quantityCap"] = cap
    if "targetRule" in patch:
        try:
            clean["targetRule"] = SegmentFilter.model_validate(patch["targetRule"]).model_dump(by_alias=True, mode="json")
        except ValidationError:
            raise _bad("대상 조건의 형식이 맞지 않습니다.", fields=["targetRule"]) from None
    step = rows[8]
    previous = (step.decision_patch or {}) if step.decision == "REVISE" else {}
    return {**previous, **clean}


def _waiting_step(rows: dict[int, StepRow]) -> int | None:
    for n in sorted(rows):
        if rows[n].status == "WAITING_DECISION":
            return n
    return None


def decide(admin_id: str, mission_id: str, step_no: int, req: DecisionRequest) -> None:
    if step_no not in range(1, 10):
        raise ApiError(404, "NOT_FOUND", "없는 단계입니다.")
    with session_scope() as db:
        mission = _lock_mission(db, mission_id)
        if mission is None:
            raise ApiError(404, "NOT_FOUND", "미션을 찾을 수 없습니다.")
        rows = svc.step_rows(db, mission_id)
        step = rows[step_no]
        action = req.action
        has_experiment = db.scalar(select(Experiment.id).where(Experiment.mission_id == mission_id)) is not None
        late_revise = (
            step_no == 1 and action == "REVISE" and step.status == "DONE" and mission.status == "WAITING_DECISION"
            and not any(r.status == "RUNNING" for r in rows.values()) and not has_experiment
        )
        if not late_revise:
            if step.status != "WAITING_DECISION" or _waiting_step(rows) != step_no:
                raise ApiError(409, "CONFLICT", "결정을 기다리는 단계가 아닙니다.",
                               details={"stepNo": step_no, "status": step.status})
            if action not in svc.allowed_actions(step):
                raise ApiError(409, "CONFLICT", "이 단계에서 받지 않는 결정입니다.",
                               details={"stepNo": step_no, "allowedActions": svc.allowed_actions(step)})
        reason = (req.reason or "").strip() or None
        if action == "REJECT" and reason is None:
            raise _bad("반려 사유를 적어 주세요.", fields=["reason"])
        constraints = req.constraints.model_dump(by_alias=True, exclude_none=True) if req.constraints else {}

        patch: Any = None
        next_status = "DONE"
        if step_no == 1 and action == "REVISE":
            patch = _revise_plan(db, mission, rows, req.patch)
        elif step_no == 4 and action == "REVISE":
            patch = _revise_candidates(db, mission, rows, req.patch)
        elif step_no == 6:
            _mark_rerun(rows[8]) if (rows[8].run_count or 0) > 0 else None
            if action == "APPROVE":
                rows[7].status = "SKIPPED"
            else:
                _mark_rerun(rows[7])
                patch = {"constraints": constraints} if constraints else None
        elif step_no == 7:
            if action == "APPROVE":
                _mark_rerun(rows[8])
            else:
                if (step.run_count or 0) >= MAX_REVISION_RUNS:
                    raise ApiError(409, "CONFLICT", "수정 전략은 세 번까지 다시 짭니다.")
                # 앞서 7단계를 반려하며 준 제약을 이어받는다(같은 행의 결정을 덮어쓰기 때문)
                prev = ((step.decision_patch or {}).get("constraints") or {}) if step.decision == "REJECT" else {}
                merged = {**prev, **constraints}
                patch = {"constraints": merged} if merged else None
                next_status = "STALE"
        elif step_no == 8:
            if action == "REVISE":
                patch = _revise_final(rows, req.patch)
                next_status = "STALE"
            elif action == "REJECT":
                patch = {"constraints": constraints} if constraints else None
                _mark_rerun(rows[7])
            else:  # APPROVE: 실험을 만들고 9를 실행한다
                from services import experiments

                experiments.create_experiment(db, mission, step.output or {}, admin_id)
                # 재검토(REOPEN) 뒤 다시 승인하면 9단계도 새 실험으로 다시 돈다
                _mark_rerun(rows[9]) if (rows[9].run_count or 0) > 0 else None
        now = _now()
        step.decision, step.decision_reason, step.decision_patch, step.decided_at = action, reason, patch, now
        if not late_revise:
            step.status = next_status
        db.add(AuditLog(id=new_id("aud"), actor_id=admin_id, action="MISSION_DECISION", entity="mission_step",
                        entity_id=step.id, detail={"missionId": mission_id, "stepNo": step_no, "action": action}))
        if step_no == 9:
            mission.status = "NEEDS_RECHECK" if _recheck_pending(db, mission_id) else "COMPLETED"
        else:
            mission.status = "RUNNING"
        mission.updated_at = now
    if step_no != 9:
        get_runner().submit(mission_id)


def recheck_experiment(admin_id: str, experiment_id: str, action: str, note: str | None) -> None:
    """실험 재검토(docs/05 6절, docs/06 4-4·4-7절). NEEDS_RECHECK 인 실험만 받는다.

    - KEEP: 실험을 ACTIVE 로 되돌린다. 미션에 재검토할 실험이 더 없으면 미션 상태를 단계에 맞게 되돌린다.
    - REOPEN: 실험을 PAUSED 로 두고 3, 6, 7, 8단계를 다시 실행 예정으로 표시한 뒤 실행기에 넘긴다.
      3단계(바뀐 조건표)와 6단계가 다시 돌고 6단계에서 결정을 기다린다. 2, 4, 5단계는 다시 돌지 않는다.
      실험을 만든 뒤에도 다시 돈다(1단계의 뒤늦은 수정을 막는 조건을 여기서는 쓰지 않는다).
      8단계를 다시 승인하면 새 실험이 열리고 9단계도 다시 돈다. 멈춘 실험은 PAUSED 로 남는다.
    """
    from services import experiments

    with session_scope() as db:
        exp = db.get(Experiment, experiment_id)
        if exp is None:
            raise ApiError(404, "NOT_FOUND", "실험을 찾을 수 없습니다.")
        mission = _lock_mission(db, exp.mission_id) if exp.mission_id else None
        rows = svc.step_rows(db, mission.id) if mission is not None else {}
        if action == "REOPEN":
            if mission is None or not rows:
                raise ApiError(409, "CONFLICT", "원래 미션이 없어 다시 검토할 수 없습니다.")
            if any(r.status == "RUNNING" for r in rows.values()):
                raise ApiError(409, "CONFLICT", "미션 단계가 실행 중입니다. 끝난 뒤에 다시 요청해 주세요.")
        experiments.apply_recheck(db, exp, action, note, admin_id)
        submit = False
        if mission is not None:
            if action == "REOPEN":
                for n in REOPEN_STALE:
                    _mark_rerun(rows.get(n))
                mission.status, submit = "RUNNING", True
            elif not _recheck_pending(db, mission.id):
                mission.status, submit = "RUNNING", True  # advance 가 결정 대기·끝 상태로 되돌린다
            mission.updated_at = _now()
            db.add(AuditLog(id=new_id("aud"), actor_id=admin_id, action="MISSION_RECHECK", entity="mission",
                            entity_id=mission.id, detail={"experimentId": exp.id, "action": action,
                                                          "staleSteps": list(REOPEN_STALE) if action == "REOPEN" else []}))
        mission_id = mission.id if mission is not None else None
    if submit and mission_id:
        get_runner().submit(mission_id)


def retry(mission_id: str, step_no: int) -> None:
    if step_no not in range(1, 10):
        raise ApiError(404, "NOT_FOUND", "없는 단계입니다.")
    with session_scope() as db:
        mission = _lock_mission(db, mission_id)
        if mission is None:
            raise ApiError(404, "NOT_FOUND", "미션을 찾을 수 없습니다.")
        step = svc.step_rows(db, mission_id)[step_no]
        if step.status != "FAILED":
            raise ApiError(409, "CONFLICT", "실패한 단계만 다시 실행합니다.")
        step.status = "STALE" if step.output is not None else "PENDING"
        step.error = None
        mission.status, mission.updated_at = "RUNNING", _now()
    get_runner().submit(mission_id)


# ---------------------------------------------------------------- 실행 기록


def _parse_start(steps: list[dict[str, Any]]) -> tuple[int, int] | None:
    if not steps or steps[0].get("name") != "start_step":
        return None
    try:
        parts = dict(p.strip().split("=") for p in steps[0].get("inputSummary", "").split(","))
        return int(parts["stepNo"]), int(parts["runCount"])
    except (ValueError, KeyError):
        return None


def mission_trace(mission_id: str):
    """단계와 실행 횟수마다 도구·모델·검증 장치 순서. agent_traces(연결되면)와 메모리 기록을 함께 읽는다."""
    from ai import recorder
    from schemas.mission import MissionTrace, StepTrace, TraceStep

    with session_scope() as db:
        if db.get(MissionRow, mission_id) is None:
            raise ApiError(404, "NOT_FOUND", "미션을 찾을 수 없습니다.")
        rows = {t.id: {"id": t.id, "steps": t.steps or [], "started_at": t.started_at}
                for t in db.scalars(select(AgentTrace).where(AgentTrace.owner_id == mission_id)).all()}
    for t in recorder.memory_traces():
        if t.get("owner_id") == mission_id and t.get("id") not in rows:
            rows[t["id"]] = {"id": t["id"], "steps": t.get("steps") or [], "started_at": t.get("started_at")}
    out = []
    for t in rows.values():
        key = _parse_start(t["steps"])
        if key is None:
            continue
        steps = [TraceStep.model_validate(s) for s in t["steps"][1:]]
        out.append((key, StepTrace(step_no=key[0], run_count=key[1], steps=steps)))
    out.sort(key=lambda kv: kv[0])
    return MissionTrace(traces=[st for _, st in out])


__all__ = ["MissionRunner", "advance", "create_mission", "decide", "get_runner", "list_missions", "mission_trace",
           "read_mission", "recheck_experiment", "retry", "set_runner", "stop_runner", "StrategyRow"]
