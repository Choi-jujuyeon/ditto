"""Consumer Insight. 기준: docs/05 2절. 응답에는 가명만 넣는다."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.deps import require_admin
from db.models import User
from db.session import get_db
from schemas.admin import InsightSummary, SegmentFilter, SignalItem, SignalList
from schemas.common import ProductCategory, SignalCategory
from schemas.mission import SignalCategoryPatch
from services import insights

router = APIRouter(prefix="/insights", tags=["admin-insights"])


def segment_query(
    country: str | None = Query(default=None, max_length=8),
    category: ProductCategory | None = None,
    first_time_buyer: bool | None = Query(default=None, alias="firstTimeBuyer"),
    owns_category: ProductCategory | None = Query(default=None, alias="ownsCategory"),
) -> SegmentFilter:
    return SegmentFilter(
        country=country, category=category, first_time_buyer=first_time_buyer, owns_category=owns_category
    )


@router.get("/summary", response_model=InsightSummary)
def summary(
    segment: SegmentFilter = Depends(segment_query),
    weeks: int = Query(default=4, ge=1, le=52),
    db: Session = Depends(get_db),
) -> InsightSummary:
    return insights.summarize(db, segment, weeks)


@router.get("/signals", response_model=SignalList)
def signals(
    segment: SegmentFilter = Depends(segment_query),
    weeks: int = Query(default=4, ge=1, le=52),
    signal_category: SignalCategory | None = Query(default=None, alias="signalCategory"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> SignalList:
    return insights.list_signals(db, segment, weeks, signal_category, page, size)


@router.patch("/signals/{signal_id}", response_model=SignalItem)
def reclassify(signal_id: str, body: SignalCategoryPatch, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)) -> SignalItem:
    """분류를 고친다. classified_by=ADMIN 으로 바꾸고 audit_logs 에 남긴다(docs/05 2절)."""
    return insights.reclassify_signal(db, signal_id, body.category, admin.id)
