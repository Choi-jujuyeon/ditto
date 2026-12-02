"""상품. 기준: docs/04 3절."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.common import ProductCategory
from schemas.user import BrandList, ProductDetail, ProductIdentifyOut, ProductIdentifyRequest, ProductList, ProductSources
from services import catalog_sources, photo_search, products

router = APIRouter(prefix="/products", tags=["user-products"])


@router.get("", response_model=ProductList)
def list_products(
    category: ProductCategory | None = None,
    q: str | None = Query(default=None, max_length=100),
    brand: str | None = Query(default=None, max_length=100),
    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ProductList:
    return products.list_products(db, category, q, brand=brand, limit=limit, offset=offset)


@router.get("/brands", response_model=BrandList)
def list_brands(
    category: ProductCategory | None = None,
    q: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
) -> BrandList:
    """지금 조건(q, category)에 맞는 상품의 브랜드와 상품 수. 최대 60개 (docs/04 3절)."""
    return products.list_brands(db, category, q)


@router.post("/identify", response_model=ProductIdentifyOut)
def identify_product(body: ProductIdentifyRequest, db: Session = Depends(get_db)) -> ProductIdentifyOut:
    """사진으로 찾기. 사진은 저장하지 않는다. 모델이 못 읽어도 200(후보 없음)."""
    return photo_search.identify(db, body)


@router.get("/{product_id}", response_model=ProductDetail)
def get_product(product_id: str, db: Session = Depends(get_db)) -> ProductDetail:
    return products.get_product(db, product_id)


@router.get("/{product_id}/sources", response_model=ProductSources)
def product_sources(
    product_id: str,
    skin_type: Literal["dry", "combination", "oily", "normal"] | None = Query(None, alias="skinType"),
    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ProductSources:
    return catalog_sources.get_sources(db, product_id, skin_type, limit=limit, offset=offset)
