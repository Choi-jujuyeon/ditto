"""점검용 공개 API 중 관리자 미션. `/api/v1/demo`에 붙는다. 기준: docs/04 11절.

`DEMO_PUBLIC_ENABLED=true`일 때만 열린다. 인증 없음. 계획만 세우고 저장하지 않는다.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.market import OfferTable
from schemas.mission import PlanPreview, PlanPreviewRequest
from schemas.launch import LaunchPreviewRequest, LaunchResult, Trends
from services import launch_tests, market, missions, trends

router = APIRouter(tags=["demo"])


@router.post("/admin/missions/plan", response_model=PlanPreview)
def plan_mission(body: PlanPreviewRequest, db: Session = Depends(get_db)) -> PlanPreview:
    out, ai = missions.plan_goal(db, body.goal_text, public_preview=True)
    return PlanPreview(plan=out.plan, notes=out.notes, ai=ai)


@router.get("/admin/competitor-offers", response_model=OfferTable)
def competitor_offers(db: Session = Depends(get_db)) -> OfferTable:
    """경쟁사 조건표(ACTIVE). 관리자 화면의 GET /admin/competitor-offers 와 같은 값이다."""
    return market.offer_table(db, seed_only=True)


@router.get("/admin/trends", response_model=Trends)
def trends_preview(db: Session = Depends(get_db)) -> Trends:
    """트렌드 대시보드(대상 조건 없음). 관리자 화면의 GET /admin/trends 와 같은 값이다."""
    return trends.build(db, samples_only=True)


@router.post("/admin/launch-tests/preview", response_model=LaunchResult)
def launch_preview(body: LaunchPreviewRequest, db: Session = Depends(get_db)) -> LaunchResult:
    """저장하지 않고 시드 Twin 에 돌린 LaunchResult 만 돌려준다(docs/05 10절)."""
    return launch_tests.preview(db, body.concept)
