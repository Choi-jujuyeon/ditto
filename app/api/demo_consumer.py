"""점검용 공개 API 중 소비자 줄기. `/api/v1/demo`에 붙는다(api/demo.py 가 include). 기준: docs/04 11절.

인증 없이 데모 사용자(소비자 A)의 자료로 로그인한 화면과 같은 서비스 함수를 부른다.
쓰는 동작(테스트·추천 기록)은 데모 사용자에게만 한다.
"""

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy.orm import Session

from core.errors import ApiError
from db.models import User
from db.seed import PUBLIC_PREVIEW_USER
from db.session import get_db
from schemas.common import ApiModel, ProductCategory
from schemas.reco import RecommendationOut, RecommendationRequest, TwinTestOut, TwinTestRequest
from schemas.twin import Twin
from schemas.review import MatchedReviewList
from services import matched_reviews, recommend, twin_test
from services import twin as twin_service

router = APIRouter(tags=["demo"])


class DemoTwinTestRequest(ApiModel):
    product_id: str = Field(min_length=1, max_length=64)
    with_product_ids: list[str] | None = Field(default=None, max_length=10)


class DemoRecommendationRequest(ApiModel):
    category: ProductCategory


def _demo_user(db: Session) -> User:
    user = db.get(User, PUBLIC_PREVIEW_USER)
    if user is None or not user.is_demo:
        raise ApiError(404)
    return user


@router.get("/twin", response_model=Twin)
def demo_twin(db: Session = Depends(get_db)) -> Twin:
    """소비자 A의 Twin (GET /twin 과 같은 함수)."""
    return twin_service.get_twin(db, _demo_user(db))


@router.post("/twin-tests", response_model=TwinTestOut, status_code=201)
def demo_twin_test(body: DemoTwinTestRequest, db: Session = Depends(get_db)) -> TwinTestOut:
    """조합 평가 (POST /twin/tests 와 같은 함수, kind=COMBINATION)."""
    req = TwinTestRequest(kind="COMBINATION", product_id=body.product_id, with_product_ids=body.with_product_ids)
    return twin_test.run_test(db, _demo_user(db), req)


@router.post("/recommendations", response_model=RecommendationOut, status_code=201)
def demo_recommendations(body: DemoRecommendationRequest, db: Session = Depends(get_db)) -> RecommendationOut:
    """추천 (POST /recommendations 와 같은 함수)."""
    return recommend.recommend(db, _demo_user(db), RecommendationRequest(category=body.category))


@router.get("/reviews/matched", response_model=MatchedReviewList)
def demo_matched_reviews(productId: str = Query(min_length=1, max_length=64),  # noqa: N803  문서의 쿼리 이름
                         db: Session = Depends(get_db)) -> MatchedReviewList:
    """맞춤 후기 (GET /products/{productId}/reviews/matched 와 같은 함수)."""
    return matched_reviews.matched_reviews(db, _demo_user(db), productId)
