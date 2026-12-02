"""출시 시뮬레이션(Launch Test)과 트렌드, 우리 브랜드를 고른 비율. 기준: docs/05 2절·10절.

응답에는 사용자의 이메일, 이름, ID와 다른 브랜드의 이름이 없다.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.deps import require_admin
from db.models import User
from db.session import get_db
from schemas.common import ProductCategory
from schemas.launch import (
    BrandChoice,
    CreateLaunchTestRequest,
    LaunchDecisionRequest,
    LaunchTest,
    LaunchTestList,
    LaunchTrace,
    Trends,
)
from services import brand_choice, launch_tests, trends

router = APIRouter(tags=["admin-launch-tests"])


@router.get("/trends", response_model=Trends)
def get_trends(category: ProductCategory | None = None, db: Session = Depends(get_db)) -> Trends:
    return trends.build(db, category)


@router.get("/insights/brand-choice", response_model=BrandChoice)
def get_brand_choice(category: ProductCategory | None = None, weeks: int = Query(default=4, ge=1, le=52),
                     db: Session = Depends(get_db)) -> BrandChoice:
    return brand_choice.build(db, category, weeks)


@router.post("/launch-tests", response_model=LaunchTest, status_code=201)
def create_launch_test(body: CreateLaunchTestRequest, admin: User = Depends(require_admin),
                       db: Session = Depends(get_db)) -> LaunchTest:
    """계획을 세운 상태(WAITING_PLAN)로 돌려준다. 전성분 표기와 주요 성분이 모두 없으면 422."""
    return launch_tests.create(db, admin, body)


@router.get("/launch-tests", response_model=LaunchTestList)
def list_launch_tests(db: Session = Depends(get_db)) -> LaunchTestList:
    return launch_tests.list_tests(db)


@router.get("/launch-tests/{launch_id}", response_model=LaunchTest)
def get_launch_test(launch_id: str, db: Session = Depends(get_db)) -> LaunchTest:
    return launch_tests.get(db, launch_id)


@router.post("/launch-tests/{launch_id}/decision", response_model=LaunchTest)
def decide(launch_id: str, body: LaunchDecisionRequest, admin: User = Depends(require_admin),
           db: Session = Depends(get_db)) -> LaunchTest:
    """상태에 맞지 않는 결정은 409, 사유 없는 반려는 422."""
    return launch_tests.decide(db, admin, launch_id, body)


@router.get("/launch-tests/{launch_id}/trace", response_model=LaunchTrace)
def get_trace(launch_id: str, db: Session = Depends(get_db)) -> LaunchTrace:
    """화면의 "에이전트가 한 일". 단계마다의 실행 기록(agent_traces)."""
    return launch_tests.trace_of(db, launch_id)
