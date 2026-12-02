"""Twin Review. 기준: docs/04 7절."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.review import HelpfulRequest, MatchedReviewList
from services import matched_reviews

router = APIRouter(prefix="/products", tags=["user-reviews"])


@router.get("/{product_id}/reviews/matched", response_model=MatchedReviewList)
def get_matched_reviews(
    product_id: str,
    limit: int = Query(default=5, ge=1, le=20),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> MatchedReviewList:
    """Twin과 조건이 비슷한 후기를 먼저 돌려준다. 일치 조건이 2개 이상인 후기가 3건 미만이면 insufficient=true."""
    return matched_reviews.matched_reviews(db, user, product_id, limit=limit)


@router.post("/{product_id}/reviews/{review_id}/helpful", status_code=204)
def mark_helpful(product_id: str, review_id: str, body: HelpfulRequest, user: User = Depends(require_user),
                 db: Session = Depends(get_db)) -> Response:
    """다음 매칭의 순서에 쓴다."""
    matched_reviews.mark_helpful(db, user, product_id, review_id, body.helpful)
    return Response(status_code=204)
