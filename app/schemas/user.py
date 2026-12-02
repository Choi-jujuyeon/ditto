"""USER API 요청과 응답. 기준: docs/04-API-명세서-USER.md 2절, 3절."""

import base64
import binascii
from typing import Literal

from pydantic import ConfigDict, Field, StrictBool, field_validator

from schemas.common import AiMeta, ApiModel, DataLabel, PlainModel, ProductCategory, PromotionType, TwinStatus


class LoginRequest(PlainModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class DemoLoginRequest(PlainModel):
    persona: Literal["consumer_a", "consumer_b"] = "consumer_a"


class Consents(PlainModel):
    personalization: bool
    marketing: bool
    experiment: bool


class BrandResearchPreference(PlainModel):
    model_config = ConfigDict(extra="forbid")

    brand: str = Field(min_length=1)
    granted: StrictBool


class Me(ApiModel):
    id: str
    email: str
    display_name: str
    has_password: bool
    has_google: bool
    locale: Literal["en", "ko"]
    country: str
    consents: Consents
    twin_status: TwinStatus | None
    is_demo: bool


class AuthResponse(ApiModel):
    token: str
    user: Me


class ProductBrief(ApiModel):
    id: str
    brand: str
    name: str
    category: ProductCategory
    price_usd: float | None
    # 문서는 number 지만 SET 상품은 시드에 용량이 없다(null)
    volume_ml: int | None
    texture: str | None = None
    data_label: DataLabel


class ProductList(ApiModel):
    total: int
    limit: int
    offset: int
    items: list[ProductBrief]


class BrandCount(ApiModel):
    name: str
    count: int


class BrandList(ApiModel):
    """GET /products/brands. items 는 최대 60개, total 은 조건에 맞는 브랜드 수 (docs/04 3절)."""

    items: list[BrandCount]
    total: int


# ---------------------------------------------------------------- 사진으로 찾기 (docs/04 3절 POST /products/identify)

PHOTO_MAX_BYTES = 3 * 1024 * 1024  # 디코딩한 크기
_PHOTO_MAX_B64 = (PHOTO_MAX_BYTES + 2) // 3 * 4


class ProductIdentifyRequest(ApiModel):
    image_base64: str = Field(min_length=1, max_length=_PHOTO_MAX_B64, repr=False)  # data URL 머리말 없이 base64 만
    mime_type: Literal["image/jpeg", "image/png", "image/webp"]

    @field_validator("image_base64")
    @classmethod
    def _base64(cls, value: str) -> str:
        try:
            raw = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("base64 가 아닙니다") from None
        if not raw or len(raw) > PHOTO_MAX_BYTES:
            raise ValueError("사진이 비었거나 3MB 를 넘습니다")
        return value


class PhotoRead(ApiModel):
    brand: str | None
    name: str | None


class ProductIdentifyOut(ApiModel):
    read: PhotoRead
    candidates: list[ProductBrief]
    ai: AiMeta


class CatalogReview(ApiModel):
    id: str
    rating: int | None
    skin_type: str | None
    submitted_on: str | None
    recommended_by_reviewer: bool | None
    topics: list[str]
    original_text: str | None
    source_url: str
    source_file: str
    record_number: int


class DatasetAttribution(ApiModel):
    """2023년 기록 상품의 자료 출처. 라이선스는 올린 사람이 표기한 값 그대로."""

    name: str
    uploader: str | None = None
    url: str
    license_as_listed: str | None = None
    license_url: str | None = None


class ProductSources(ApiModel):
    total: int
    limit: int
    offset: int
    product_id: str
    source_url: str | None
    product_evidence: dict | None
    dataset: DatasetAttribution | None = None
    items: list[CatalogReview]


class Promotion(ApiModel):
    id: str
    product_id: str
    type: PromotionType
    label: str
    discount_pct: float | None = None
    price_after_usd: float | None = None
    min_order_usd: float | None = None
    gift_text: str | None = None
    sample_options: list[ProductBrief] | None = None
    is_experiment: bool


class ReviewCount(ApiModel):
    und: int
    total: int
    ko: int
    en: int


class ProductDetail(ProductBrief):
    key_ingredients: list[str]
    full_ingredients: str
    usage_note: str | None = None
    set_items: list[ProductBrief] | None = None
    promotions: list[Promotion]
    review_count: ReviewCount
