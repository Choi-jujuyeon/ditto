"""ADMIN API. `/api/v1/admin`에 붙는다. 기준: docs/05-API-명세서-ADMIN.md.

로그인과 데모 로그인(`/auth/**`)은 토큰 없이 열리는 라우터에, 나머지는 `require_admin`
(aud=admin, role=ADMIN)이 걸린 라우터에 둔다. 하위 라우터를 더할 때는 `protected`에 include_router 한다.
"""

from fastapi import APIRouter, Depends

from api.admin import auth, demo, experiments, insights, market, me, missions, panels
from core.deps import require_admin
from api.admin import dashboard, quality  # M6
from api.admin import launch_tests  # M8
from api.admin import ditto  # 디자인(Ditto) 화면의 집계

protected = APIRouter(dependencies=[Depends(require_admin)])
protected.include_router(dashboard.router)  # M6
protected.include_router(quality.router)  # M6
protected.include_router(me.router)
protected.include_router(insights.router)
protected.include_router(demo.router)
protected.include_router(missions.router)
protected.include_router(panels.router)
protected.include_router(experiments.router)
protected.include_router(market.router)
protected.include_router(launch_tests.router)  # M8
protected.include_router(ditto.router)

router = APIRouter()
router.include_router(auth.router)
router.include_router(protected)
