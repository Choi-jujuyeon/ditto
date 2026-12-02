"""실험 선택지 (소비자). 기준: docs/04-API-명세서-USER.md 10절."""

from typing import Literal

from pydantic import Field

from schemas.common import ApiModel, ClassifiedBy, SignalCategory, SignalKind
from schemas.user import ProductBrief, Promotion

ExposureOutcome = Literal["SHOWN", "CHOSEN", "HELD", "DISMISSED", "SUPPRESSED"]


class TwinConflict(ApiModel):
    criterion_id: str
    label: str


class TwinCheck(ApiModel):
    ok: bool
    conflicts: list[TwinConflict]


class SampleOption(ProductBrief):
    twin_ok: bool
    twin_note: str | None = None


class Offer(ApiModel):
    exposure_id: str
    experiment_id: str
    title: str
    description: str
    product: ProductBrief
    promotion: Promotion
    outcome: ExposureOutcome
    twin_check: TwinCheck
    sample_options: list[SampleOption] | None = None


class OfferList(ApiModel):
    items: list[Offer]


class OfferRespondRequest(ApiModel):
    outcome: Literal["CHOSEN", "HELD", "DISMISSED"]
    sample_product_id: str | None = Field(default=None, max_length=100)
    reason_text: str | None = Field(default=None, max_length=2000)


class OfferSignal(ApiModel):
    id: str
    kind: SignalKind
    category: SignalCategory
    classified_by: ClassifiedBy


class OfferRespondResponse(ApiModel):
    exposure: Offer
    signal: OfferSignal | None = None
