"""Dashboard 집계. 기준: docs/05-API-명세서-ADMIN.md 2절 `GET /dashboard`, docs/08 2-2절.

모든 수는 코드가 센다. 관리자 응답에는 가명도 넣지 않는다(사람을 가리키는 칸이 없다).

- consentedUsers: marketing 동의가 있는 USER 수. 신호가 없는 사용자도 센다.
- signalsLast4Weeks, topHoldCategories, dataLabels: 대상 조건 없는 Consumer Insight 집계(insights.summarize, 4주)와
  같은 값이다. topHoldCategories 는 사용자마다 가장 최근의 보류·반려 신호 하나로 센 사유별 수, signalsLast4Weeks 는
  같은 기간의 신호 건수(종류 무관), dataLabels 는 그 신호들의 REAL·SAMPLE 건수다.
- activeExperiments: 끝나지 않은 실험(ACTIVE, PAUSED, NEEDS_RECHECK). 수는 실험 상세와 같은 코드로 센다.
- recheckNotices: status=NEEDS_RECHECK 인 실험(M5의 services/market.py 가 그 상태를 만든다). summary 는
  recheck_reason, detectedAt 은 그 실험을 impact.experimentIds 에 담은 가장 최근 competitor_changes 의 시각이다.
  그런 변경이 없으면 실험이 열린 시각이다(실험 행에 재검토 시각 칸이 없다).
- missionsWaiting: 결정을 기다리는 단계가 있는 미션과 그 가운데 번호가 가장 앞선 단계.
- launchTestsWaiting: 확정(CONFIRMED) 전의 출시 시뮬레이션. brandChoice: GET /insights/brand-choice 의 기본 조건 값(4주).
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db.models import CompetitorChange, Consent, Experiment, Mission, MissionStep, User
from schemas.admin import SegmentFilter
from schemas.quality import (
    ActiveExperiment,
    Dashboard,
    DashboardDataLabels,
    HoldCategoryCount,
    MissionWaiting,
    RecheckNotice,
)
from services import brand_choice, experiments, insights, launch_tests

WEEKS = 4
OPEN_STATUSES = ("ACTIVE", "PAUSED", "NEEDS_RECHECK")
_STATUS_ORDER = {"NEEDS_RECHECK": 0, "ACTIVE": 1, "PAUSED": 2}


def _iso(value: datetime | None) -> str:
    return (value or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()


def consented_users(db: Session) -> int:
    return db.scalar(
        select(func.count()).select_from(User).join(Consent, Consent.user_id == User.id)
        .where(User.role == "USER", Consent.marketing.is_(True))
    ) or 0


def _recheck_notice(db: Session, exp: Experiment, changes: list[CompetitorChange]) -> RecheckNotice:
    # 이 실험을 재검토로 만든 변경: impact.experimentIds 에 실험 ID가 있는 가장 최근 변경(services/market.py 와 같다)
    hit = next((ch for ch in changes if exp.id in ((ch.impact or {}).get("experimentIds") or [])), None)
    detected = (hit.detected_at or hit.created_at) if hit else exp.started_at
    summary = (exp.recheck_reason or "").strip() or "경쟁사 조건이 바뀌어 다시 검토해야 합니다."
    return RecheckNotice(experiment_id=exp.id, summary=summary, detected_at=_iso(detected))


def _missions_waiting(db: Session) -> list[MissionWaiting]:
    rows = db.execute(
        select(Mission.id, Mission.goal_text, Mission.updated_at, MissionStep.step_no, MissionStep.key)
        .join(MissionStep, MissionStep.mission_id == Mission.id)
        .where(MissionStep.status == "WAITING_DECISION")
    ).all()
    first: dict[str, tuple] = {}
    for mid, goal, updated, step_no, key in rows:
        cur = first.get(mid)
        if cur is None or step_no < cur[2]:
            first[mid] = (goal, updated, step_no, key)
    ordered = sorted(first.items(), key=lambda kv: (kv[1][1] or datetime.min.replace(tzinfo=timezone.utc), kv[0]),
                     reverse=True)
    return [MissionWaiting(id=mid, goal_text=goal or "", step_no=step_no, step_key=key)
            for mid, (goal, _, step_no, key) in ordered]


def build(db: Session, now: datetime | None = None) -> Dashboard:
    now = now or datetime.now(timezone.utc)
    summary = insights.summarize(db, SegmentFilter(), WEEKS, now)
    signals_in_period, _ = insights._scope(db, SegmentFilter(), WEEKS, now)  # 집계와 같은 범위(동의, 기간)
    signals_total = len(signals_in_period)

    open_exps = db.scalars(select(Experiment).where(Experiment.status.in_(OPEN_STATUSES))).all()
    open_exps = sorted(open_exps, key=lambda e: (_STATUS_ORDER.get(e.status, 9),
                                                 -(e.started_at.timestamp() if e.started_at else 0), e.id))
    active = []
    for exp in open_exps:
        out = experiments.experiment_out(db, exp)
        active.append(ActiveExperiment(id=out.id, title=out.title, status=out.status, shown=out.counts.shown,
                                       chosen=out.counts.chosen, held=out.counts.held))
    rechecks = [e for e in open_exps if e.status == "NEEDS_RECHECK"]
    changes = list(db.scalars(select(CompetitorChange).order_by(CompetitorChange.detected_at.desc(),
                                                                CompetitorChange.id)).all()) if rechecks else []
    notices = [_recheck_notice(db, e, changes) for e in rechecks]

    return Dashboard(
        consented_users=consented_users(db),
        signals_last4_weeks=signals_total,
        top_hold_categories=[HoldCategoryCount(category=c.category, count=c.count) for c in summary.by_category],
        active_experiments=active,
        recheck_notices=notices,
        missions_waiting=_missions_waiting(db),
        launch_tests_waiting=launch_tests.waiting(db),
        brand_choice=brand_choice.build(db, None, WEEKS, now),
        data_labels=DashboardDataLabels(real=summary.data_labels.real, sample=summary.data_labels.sample),
    )
