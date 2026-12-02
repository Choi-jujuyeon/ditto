"""Join the installed catalog's source records to the review data in this database."""

from functools import lru_cache

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.errors import ApiError
from db import catalog as catalog_files
from db.models import Review
from services.products import catalog_product, is_archived_record
from schemas.user import CatalogReview, DatasetAttribution, ProductSources


@lru_cache(maxsize=2)
def _source_index(directory):
    return {p["id"]: p["evidence"] for p in catalog_files.read_catalog(directory)["products"]}


def dataset_attribution() -> DatasetAttribution | None:
    """kaggle_catalog.json 의 attribution. 라이선스는 올린 사람이 표기한 값이다."""
    a = catalog_files.read_catalog(catalog_files.SEED_DIR).get("attribution") or {}
    if not a.get("url"):
        return None
    return DatasetAttribution(name=a.get("dataset") or a["url"], uploader=a.get("uploader"), url=a["url"],
                              license_as_listed=a.get("license_as_listed_by_uploader"), license_url=a.get("license_url"))


def product_evidence(product_id: str) -> dict:
    return _source_index(catalog_files.SEED_DIR).get(product_id, {})


def possible_ingredients(product_id: str) -> str:
    """Optional ingredients belong to a separate part of the archived label."""
    return product_evidence(product_id).get("may_contain") or ""


def unresolved_label(product_id: str) -> bool:
    return product_evidence(product_id).get("label_tokenization") in {"unseparated_source", "source_with_joined_terms"}


def get_sources(db: Session, product_id: str, skin_type: str | None,
                *, limit: int = 50, offset: int = 0) -> ProductSources:
    product = catalog_product(db, product_id)
    if product is None:
        raise ApiError(404, "NOT_FOUND", "상품을 찾을 수 없습니다.")
    statement = select(Review).where(
        Review.product_id == product.id, Review.source == "KAGGLE", Review.data_label == "REAL"
    )
    if skin_type:
        statement = statement.where(Review.reviewer_attrs["skinType"].astext == skin_type)
    total = db.scalar(select(func.count()).select_from(statement.with_only_columns(Review.id).subquery()))
    items = []
    for row in db.scalars(statement.order_by(Review.id).limit(limit).offset(offset)):
        attrs = row.reviewer_attrs or {}
        items.append(CatalogReview(
            id=row.id, rating=row.rating, skin_type=attrs.get("skinType"),
            original_text=row.text_original, submitted_on=attrs.get("submittedOn"),
            recommended_by_reviewer=attrs.get("recommendedByReviewer"),
            topics=attrs["topics"], source_file=attrs["sourceFile"],
            record_number=attrs["recordNumber"], source_url=row.source_url,
        ))
    return ProductSources(
        product_id=product.id, source_url=product.source_url,
        product_evidence=product_evidence(product.id) or None,
        dataset=dataset_attribution() if is_archived_record(product.id) else None, items=items,
        limit=limit, offset=offset, total=total,
    )
