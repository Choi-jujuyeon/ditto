"""공통 Pydantic 모델과 열거형. 기준: docs/03-데이터-명세서.md 2절, docs/04-API-명세서-USER.md 1절.

API의 JSON은 camelCase. 파이썬 쪽 필드는 snake_case로 쓰고 별칭으로 camelCase를 낸다.
"""

import warnings
from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

try:  # FastAPI 0.115 + Pydantic 2.14: camelCase 별칭이 있는 요청 본문 모델마다 경고가 난다. 별칭은 그대로 동작한다
    from pydantic.warnings import UnsupportedFieldAttributeWarning

    warnings.filterwarnings(
        "ignore",
        message=r"The '(?:validation_|serialization_)?alias' attribute",
        category=UnsupportedFieldAttributeWarning,
    )
except ImportError:  # pragma: no cover
    pass

DataLabel = Literal["REAL", "SAMPLE", "HYPOTHETICAL"]
Role = Literal["USER", "ADMIN"]
TwinStatus = Literal["DRAFT", "VALIDATING", "CONFIRMED"]
ProductCategory = Literal["SUNSCREEN", "MOISTURIZER", "TREATMENT", "EYE_CARE", "MASK", "SERUM", "TONER", "CLEANSER", "SET"]
PromotionType = Literal["DISCOUNT", "BUNDLE_DISCOUNT", "ONE_PLUS_ONE", "GIFT", "COLLAB_GIFT", "SAMPLE_CHOICE"]
SignalKind = Literal["HOLD", "REJECT", "ACCEPT", "COMPARE_MENTION"]
SignalCategory = Literal["FIT_ANXIETY", "COMBO_CONCERN", "ALREADY_OWNED", "PRICE", "MIN_ORDER_SHIPPING", "SIZE", "OTHER"]
ClassifiedBy = Literal["MODEL", "RULE", "ADMIN"]

PRODUCT_CATEGORIES: tuple[str, ...] = ProductCategory.__args__  # type: ignore[attr-defined]
SIGNAL_CATEGORIES: tuple[str, ...] = SignalCategory.__args__  # type: ignore[attr-defined]


class ApiModel(BaseModel):
    """camelCase 별칭으로 주고받는다. 요청은 snake_case 이름도 받는다."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class PlainModel(BaseModel):
    """필드 이름이 한 낱말이라 별칭이 필요 없는 요청 본문.

    FastAPI 0.115 와 Pydantic 2.14 를 함께 쓰면 별칭이 있는 본문 모델에서 경고가 나와서 따로 둔다.
    """

    model_config = ConfigDict(from_attributes=True)


AiMode = Literal["MODEL", "FALLBACK_RULE"]


class AiMeta(ApiModel):
    """모델을 쓰는 응답에 붙는 `ai` 필드. docs/04 1절. `ai.client.run_task`가 만든다."""

    task: str
    mode: AiMode
    model: str | None = None
    latency_ms: int
    trace_id: str | None = None
