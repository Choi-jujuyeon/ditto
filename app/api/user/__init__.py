"""USER API. `/api/v1`에 붙는다. 기준: docs/04-API-명세서-USER.md.

로그인과 데모 로그인은 토큰 없이 열리는 라우터에, 나머지는 `require_user`(aud=user)가 걸린 라우터에 둔다.
하위 라우터를 더할 때는 `protected`에 include_router 한다.
"""

from fastapi import APIRouter, Depends

from api.user import auth, me, offers, products
from core.deps import require_user

protected = APIRouter(dependencies=[Depends(require_user)])
protected.include_router(me.router)
protected.include_router(products.router)
protected.include_router(offers.router)

# M2 소비자 줄기: Twin, 루틴, Twin Test, Twin Pick
from api.user import recommendations, routine, tests, twin  # noqa: E402

protected.include_router(twin.router)
protected.include_router(routine.router)
protected.include_router(tests.router)
protected.include_router(recommendations.router)

# M4 후기와 검증, 대화: Twin Review
from api.user import chat, reviews, validation  # noqa: E402

protected.include_router(reviews.router)
protected.include_router(validation.router)
protected.include_router(chat.router)

router = APIRouter()
router.include_router(auth.router)
router.include_router(protected)
