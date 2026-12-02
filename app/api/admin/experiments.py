"""실험. 기준: docs/05 6절. 재검토(recheck)는 미션 단계를 다시 돌리므로 요청마다 트랜잭션을 직접 연다."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ai import mission_runner
from core.deps import require_admin
from db.models import User
from db.session import get_db, session_scope
from schemas.market import RecheckRequest
from schemas.mission import Experiment, ExperimentList, ExperimentStatusRequest
from services import experiments

router = APIRouter(prefix="/experiments", tags=["admin-experiments"])


@router.get("", response_model=ExperimentList)
def list_experiments(db: Session = Depends(get_db)) -> ExperimentList:
    return ExperimentList(items=[experiments.experiment_out(db, e) for e in experiments.list_experiments(db)])


@router.get("/{experiment_id}", response_model=Experiment)
def get_experiment(experiment_id: str, db: Session = Depends(get_db)) -> Experiment:
    return experiments.experiment_out(db, experiments.get_experiment(db, experiment_id))


@router.post("/{experiment_id}/status", response_model=Experiment)
def set_status(experiment_id: str, body: ExperimentStatusRequest, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)) -> Experiment:
    exp = experiments.set_status(db, experiments.get_experiment(db, experiment_id), body.status, admin.id)
    return experiments.experiment_out(db, exp)


@router.post("/{experiment_id}/recheck", response_model=Experiment)
def recheck(experiment_id: str, body: RecheckRequest, admin: User = Depends(require_admin)) -> Experiment:
    """NEEDS_RECHECK 에서만. KEEP 은 ACTIVE 로, REOPEN 은 PAUSED 로 두고 미션의 3, 6, 7, 8단계를 다시 실행한다."""
    mission_runner.recheck_experiment(admin.id, experiment_id, body.action, body.note)
    with session_scope() as db:
        return experiments.experiment_out(db, experiments.get_experiment(db, experiment_id))
