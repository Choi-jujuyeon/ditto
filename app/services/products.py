"""상품 목록과 상세. 기준: docs/04 3절."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Text, any_, bindparam, case, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session

from core.errors import ApiError
from db import catalog as catalog_files
from db.models import Product, Promotion, Review
from db.seed import _load
from schemas.common import PRODUCT_CATEGORIES
from schemas.user import BrandCount, BrandList, ProductBrief, ProductDetail, ProductList, ReviewCount
from schemas.user import Promotion as PromotionOut


@lru_cache(maxsize=2)
def _catalog_ids(directory: Path) -> frozenset[str]:
    products = catalog_files.read_catalog(directory)["products"] + _load("products.json")["products"]
    return frozenset(p["id"] for p in products if p["category"] in PRODUCT_CATEGORIES
                     and (p.get("full_ingredients") or "").strip())


def catalog_scope():
    ids = _catalog_ids(catalog_files.SEED_DIR)
    return Product.id == any_(bindparam("active_catalog_ids", list(ids), type_=ARRAY(Text())))


# 2023년 기록 상품(docs/03 5절의 `prod_kaggle_`). 지금의 가격과 판매 여부는 알 수 없다
ARCHIVE_PREFIX = "prod_kaggle_"
ARCHIVE_NOTE = "2023년 기록이에요. 지금의 가격과 판매 여부는 확인이 필요해요."


def is_archived_record(product_id: str) -> bool:
    return product_id.startswith(ARCHIVE_PREFIX)


def catalog_product(db: Session, product_id: str) -> Product | None:
    if product_id not in _catalog_ids(catalog_files.SEED_DIR):
        return None
    return db.get(Product, product_id)


_CATEGORY_ORDER = {c: i for i, c in enumerate(PRODUCT_CATEGORIES)}


def _num(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def brief(p: Product) -> ProductBrief:
    return ProductBrief(
        id=p.id,
        brand=p.brand or "",
        name=p.name or "",
        category=p.category,
        price_usd=_num(p.price_usd),
        volume_ml=p.volume_ml,
        texture=p.texture,
        data_label=p.data_label,
    )


def _filtered(stmt, category: str | None, q: str | None, brand: str | None = None):
    stmt = stmt.where(catalog_scope())
    if category:
        stmt = stmt.where(Product.category == category)
    if q and q.strip():
        term = q.strip()
        stmt = stmt.where(or_(*(c.icontains(term, autoescape=True)
            for c in (Product.name, Product.brand, Product.full_ingredients))))
    if brand and brand.strip():
        stmt = stmt.where(func.lower(Product.brand) == brand.strip().lower())
    return stmt


def list_products(db: Session, category: str | None = None, q: str | None = None,
                  *, brand: str | None = None, limit: int = 50, offset: int = 0) -> ProductList:
    stmt = _filtered(select(Product), category, q, brand)
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(Product.id).subquery()))
    order = case(_CATEGORY_ORDER, value=Product.category, else_=99)
    rows = db.scalars(stmt.order_by(order, Product.name, Product.id).limit(limit).offset(offset))
    return ProductList(items=[brief(p) for p in rows], total=total, limit=limit, offset=offset)


BRAND_LIMIT = 60


def list_brands(db: Session, category: str | None = None, q: str | None = None) -> BrandList:
    """조건에 맞는 상품의 브랜드와 상품 수. 많은 순, 같으면 이름 순. 대소문자만 다른 브랜드는 하나로 센다."""
    key = func.lower(Product.brand)
    stmt = (_filtered(select(func.min(Product.brand).label("name"), func.count().label("n")), category, q)
            .where(Product.brand.is_not(None), func.trim(Product.brand) != "")
            .group_by(key))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(func.count().desc(), key).limit(BRAND_LIMIT)).all()
    return BrandList(items=[BrandCount(name=r.name, count=r.n) for r in rows], total=total)


def promotion_out(db: Session, promo: Promotion) -> PromotionOut:
    sample_options = None
    if promo.sample_options:
        found = {p.id: p for p in db.scalars(select(Product).where(catalog_scope(), Product.id.in_(promo.sample_options)))}
        sample_options = [brief(found[pid]) for pid in promo.sample_options if pid in found]
    return PromotionOut(
        id=promo.id,
        product_id=promo.product_id,
        type=promo.type,
        label=promo.label or "",
        discount_pct=_num(promo.discount_pct),
        price_after_usd=_num(promo.price_after_usd),
        min_order_usd=_num(promo.min_order_usd),
        gift_text=promo.gift_text,
        sample_options=sample_options,
        is_experiment=promo.experiment_id is not None,
    )


def get_product(db: Session, product_id: str) -> ProductDetail:
    p = catalog_product(db, product_id)
    if p is None:
        raise ApiError(404, "NOT_FOUND", "상품을 찾을 수 없습니다.")

    set_items = None
    if p.set_items:
        ids = [item.get("productId") for item in p.set_items]
        found = {x.id: x for x in db.scalars(select(Product).where(catalog_scope(), Product.id.in_(ids)))}
        set_items = [brief(found[i]) for i in ids if i in found]

    # 실험으로 열린 프로모션은 대상 조건과 동의를 보는 /offers 로만 보여 준다
    promos = db.scalars(
        select(Promotion)
        .where(Promotion.product_id == p.id, Promotion.active.is_(True), Promotion.experiment_id.is_(None))
        .order_by(Promotion.id)
    )
    counts = dict(
        db.execute(select(Review.lang, func.count()).where(Review.product_id == p.id,
            Review.source.is_distinct_from("KAGGLE_ARCHIVE")).group_by(Review.lang)).all()
    )
    return ProductDetail(
        **brief(p).model_dump(),
        key_ingredients=list(p.key_ingredients or []),
        full_ingredients=p.full_ingredients or "",
        usage_note=p.usage_note,
        set_items=set_items,
        promotions=[promotion_out(db, x) for x in promos],
        review_count=ReviewCount(ko=counts.get("ko", 0), en=counts.get("en", 0), und=counts.get("und", 0), total=sum(counts.values())),
    )
