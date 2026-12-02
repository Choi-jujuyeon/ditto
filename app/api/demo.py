"""점검용 공개 API. `/api/v1/demo`에 붙는다. 기준: docs/02-기술-명세서.md 13절, docs/04 11절.

인증이 없다. 로그인한 화면과 같은 서비스 함수를 부르고, 시드 데이터만 읽는다.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.admin import InsightSummary
from schemas.common import ProductCategory
from schemas.user import ProductList
from services import insights, products

router = APIRouter()


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}


@router.get("/products", response_model=ProductList, tags=["demo"])
def demo_products(category: ProductCategory | None = None, q: str | None = Query(None, max_length=100),
                  limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                  db: Session = Depends(get_db)) -> ProductList:
    """상품 목록 (GET /products 와 같은 함수)."""
    return products.list_products(db, category, q, limit=limit, offset=offset)


@router.get("/admin/insights", response_model=InsightSummary, tags=["demo"])
def demo_admin_insights(db: Session = Depends(get_db)) -> InsightSummary:
    """미국 선크림 첫 구매자 집계 (GET /admin/insights/summary 와 같은 함수)."""
    return insights.summarize(db, insights.SUNSCREEN_FIRST_TIME, samples_only=True)


# 소비자 줄기(M2)의 점검용 경로: /demo/twin, /demo/twin-tests, /demo/recommendations
from api import demo_consumer  # noqa: E402

router.include_router(demo_consumer.router)
