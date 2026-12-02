"""Market Radar 요청과 응답. 기준: docs/05-API-명세서-ADMIN.md 3절, 6절의 recheck.

- `sourceQuotes`, `quotesVerified`의 키는 DB 열 이름(snake_case)이다. 시드와 같다.
- `dataLabel`이 null 이면 화면은 "확인 필요"로 보인다. 가상 변경안은 항상 `HYPOTHETICAL`.
- 금액 차이(`singleItemGap`)와 10mL당 가격은 코드가 계산한다.
"""

from datetime import date
from typing import Literal

from pydantic import Field

from schemas.common import AiMeta, ApiModel, DataLabel, PlainModel

OfferType = Literal["NEW_CUSTOMER", "GIFT", "SHIPPING", "PRODUCT_PRICE"]
OfferStatus = Literal["ACTIVE", "SUPERSEDED"]
# 타깃, 가격대, 큐레이션, 메시지 (docs/05 3절 PositioningItem)
PositioningAspect = Literal["TARGET", "PRICE_RANGE", "CURATION", "MESSAGE"]


class PositioningQuote(ApiModel):
    """저장된 포지셔닝 한 줄(`competitors.positioning_quotes`의 항목). text 는 한 문장 요약, quote 는 그 근거 인용.

    dataLabel 이 HYPOTHETICAL 이면 가상 소개 글에서 뽑은 것이다.
    """

    text: str
    source_url: str = ""
    aspect: PositioningAspect | None = None
    quote: str | None = None
    data_label: DataLabel | None = None


class CompetitorOut(ApiModel):
    id: str
    name: str
    site_url: str | None = None
    is_own: bool = False
    positioning_note: str | None = None
    positioning_quotes: list[PositioningQuote] = Field(default_factory=list)
    data_label: DataLabel | None = None


class CompetitorList(ApiModel):
    items: list[CompetitorOut]


class SingleItemGap(ApiModel):
    item_price_usd: float
    short_of_min_order_usd: float


class OfferDraft(ApiModel):
    """CompetitorOffer 에서 id, status, checkedAt 을 뺀 것(뽑기 결과)."""

    competitor_id: str
    competitor_name: str
    offer_type: OfferType
    product_ref: str | None = None
    price_usd: float | None = None
    volume_ml: int | None = None
    price_per10ml_usd: float | None = Field(default=None, alias="pricePer10mlUsd")
    benefit_text: str | None = None
    discount_usd: float | None = None
    discount_pct: float | None = None
    min_order_usd: float | None = None
    free_shipping_threshold_usd: float | None = None
    condition_text: str | None = None
    source_url: str
    source_quotes: dict[str, str] = Field(default_factory=dict)
    quotes_verified: dict[str, bool] = Field(default_factory=dict)
    data_label: DataLabel | None = None
    single_item_gap: SingleItemGap | None = None


class CompetitorOffer(OfferDraft):
    id: str
    checked_at: str | None = None
    status: OfferStatus


class OfferTable(ApiModel):
    items: list[CompetitorOffer]
    own: list[CompetitorOffer]
    # 확인한 값이 하나도 없어 "확인 필요"로 보일 경쟁사 이름. 미션 3단계 출력과 같은 계산
    unverified_competitors: list[str] = Field(default_factory=list)


class ExtractRequest(ApiModel):
    competitor_id: str = Field(min_length=1, max_length=64)
    source_url: str | None = Field(default=None, max_length=2000)
    raw_text: str = Field(min_length=1, max_length=20000)
    is_hypothetical: bool = False


class ExtractResponse(ApiModel):
    drafts: list[OfferDraft]
    # "<offerType>.<열 이름>" 예: "NEW_CUSTOMER.min_order_usd". 사람이 고쳐야 저장된다
    unverified_fields: list[str]
    ai: AiMeta


class SaveOfferRequest(ApiModel):
    """확인한 초안 하나와 checkedAt. 서버가 rawText 로 인용을 다시 대조한다(확인되지 않은 칸이 있으면 422)."""

    competitor_id: str = Field(min_length=1, max_length=64)
    offer_type: OfferType
    product_ref: str | None = None
    price_usd: float | None = Field(default=None, ge=0, lt=1000000)
    volume_ml: int | None = Field(default=None, ge=1, lt=100000)
    benefit_text: str | None = Field(default=None, max_length=200)
    discount_usd: float | None = Field(default=None, ge=0, lt=1000000)
    discount_pct: float | None = Field(default=None, ge=0, le=100)
    min_order_usd: float | None = Field(default=None, ge=0, lt=1000000)
    free_shipping_threshold_usd: float | None = Field(default=None, ge=0, lt=1000000)
    condition_text: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=2000)
    source_quotes: dict[str, str] = Field(default_factory=dict)
    data_label: DataLabel
    checked_at: date
    raw_text: str = Field(min_length=1, max_length=20000)


class PositioningItem(ApiModel):
    """뽑힌(또는 저장할) 포지셔닝 한 측면. quoteVerified 는 서버가 원문과 대조한 결과다(저장할 때 다시 대조한다)."""

    aspect: PositioningAspect
    text: str = Field(default="", max_length=300)        # 한 문장 요약
    quote: str = Field(default="", max_length=2000)      # 소개 글의 문장 그대로
    quote_verified: bool = False
    source_url: str | None = Field(default=None, max_length=2000)


class PositioningExtractRequest(ApiModel):
    source_url: str | None = Field(default=None, max_length=2000)
    raw_text: str = Field(min_length=1, max_length=20000)
    is_hypothetical: bool = False


class PositioningExtractResponse(ApiModel):
    items: list[PositioningItem]
    # 원문에서 확인되지 않은 항목의 aspect (items 순서). 사람이 고치거나 지워야 저장된다
    unverified: list[str]
    ai: AiMeta


class SavePositioningRequest(ApiModel):
    """확인한 포지셔닝 전체. 저장된 포지셔닝을 이것으로 바꾼다. 서버가 rawText 로 인용을 다시 대조한다(422)."""

    items: list[PositioningItem] = Field(default_factory=list, max_length=20)
    raw_text: str = Field(min_length=1, max_length=20000)
    is_hypothetical: bool = False


class ChangeImpact(ApiModel):
    affected_signal_count: int
    note: str
    experiment_ids: list[str] = Field(default_factory=list)


class CompetitorChange(ApiModel):
    id: str
    competitor_name: str
    before: CompetitorOffer
    after: CompetitorOffer
    summary: str
    impact: ChangeImpact | None = None
    detected_at: str
    data_label: DataLabel | None = None


class ChangeList(ApiModel):
    items: list[CompetitorChange]


class SaveOfferResponse(ApiModel):
    offer: CompetitorOffer
    change: CompetitorChange | None = None
    rechecked_experiment_ids: list[str]


class ExperimentRecheck(ApiModel):
    """실험 상세의 재검토 정보(docs/05 6절). change 에 바뀐 조건의 전과 후가 들어 있다."""

    reason: str
    change: CompetitorChange | None = None


class RecheckRequest(PlainModel):
    action: Literal["KEEP", "REOPEN"]
    note: str | None = Field(default=None, max_length=500)
