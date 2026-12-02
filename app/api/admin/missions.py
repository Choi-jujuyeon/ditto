"""AI Beauty Lab (미션). 기준: docs/05 5절, docs/06 4절.

상태 전이는 ai/mission_runner.py 가 맡는다. 요청마다 트랜잭션을 직접 열고 닫는다
(결정을 커밋한 뒤에 다음 단계를 실행기에 넘겨야 하기 때문이다).
"""

from fastapi import APIRouter, Depends

from ai import mission_runner
from core.deps import require_admin
from db.models import User
from schemas.mission import CreateMissionRequest, DecisionRequest, Mission, MissionList, MissionTrace

router = APIRouter(prefix="/missions", tags=["admin-missions"])


@router.post("", response_model=Mission, status_code=201)
def create_mission(body: CreateMissionRequest, admin: User = Depends(require_admin)) -> Mission:
    """만들자마자 1단계가 실행을 시작한다."""
    mission_id = mission_runner.create_mission(admin.id, body.goal_text, body.panel_id)
    return mission_runner.read_mission(mission_id)


@router.get("", response_model=MissionList)
def list_missions() -> MissionList:
    return mission_runner.list_missions()


@router.get("/{mission_id}", response_model=Mission)
def get_mission(mission_id: str) -> Mission:
    """화면이 2초마다 읽는다."""
    return mission_runner.read_mission(mission_id)


@router.post("/{mission_id}/steps/{step_no}/decision", response_model=Mission)
def decide(mission_id: str, step_no: int, body: DecisionRequest, admin: User = Depends(require_admin)) -> Mission:
    """허용되지 않은 결정과 대기 상태가 아닌 단계는 409. 반려에 사유가 없으면 422."""
    mission_runner.decide(admin.id, mission_id, step_no, body)
    return mission_runner.read_mission(mission_id)


@router.post("/{mission_id}/steps/{step_no}/retry", response_model=Mission)
def retry(mission_id: str, step_no: int) -> Mission:
    """FAILED 단계를 다시 실행한다."""
    mission_runner.retry(mission_id, step_no)
    return mission_runner.read_mission(mission_id)


@router.get("/{mission_id}/trace", response_model=MissionTrace)
def trace(mission_id: str) -> MissionTrace:
    return mission_runner.mission_trace(mission_id)
