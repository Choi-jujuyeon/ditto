"""Twin Pick. 기준: docs/04 9절."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.reco import FeedbackOut, FeedbackRequest, RecommendationOut, RecommendationRequest
from services import recommend

router = APIRouter(prefix="/recommendations", tags=["user-recommendations"])


@router.post("", response_model=RecommendationOut, status_code=201)
def create_recommendation(body: RecommendationRequest, user: User = Depends(require_user),
                          db: Session = Depends(get_db)) -> RecommendationOut:
    """최대 5개. 순위와 적합도는 코드, 이유 문장은 모델."""
    return recommend.recommend(db, user, body)


@router.post("/{recommendation_id}/feedback", response_model=FeedbackOut)
def post_feedback(recommendation_id: str, body: FeedbackRequest, user: User = Depends(require_user),
                  db: Session = Depends(get_db)) -> FeedbackOut:
    """사유가 있으면 분류해 signals 에 저장하고, Twin을 고칠 제안을 확인 전 상태로 돌려준다."""
    return recommend.feedback(db, user, recommendation_id, body)
