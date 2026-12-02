"""구매 보류·반려 사유 분류. 기준: docs/06 3절 `classify_signal`, 9절 예시.

출력: { category, confidence, competitorName?, compareBasis? }
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from ai.guards import normalize_text, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "classify_signal"

SignalCategory = Literal[
    "FIT_ANXIETY", "COMBO_CONCERN", "ALREADY_OWNED", "PRICE", "MIN_ORDER_SHIPPING", "SIZE", "OTHER"
]
# 시드(signal_users.json)에 쓰인 비교 기준 값
CompareBasis = Literal[
    "price",
    "min_order",
    "free_shipping",
    "mini_size",
    "coupon",
    "points",
    "reviews",
    "store_pickup",
    "subscription_price",
    "tester",
    "welcome_discount",
    "in_store",
    "multi_pack",
]


class ClassifySignalInput(TaskModel):
    text: str = Field(min_length=1, max_length=2000)
    lang: Literal["ko", "en"] | None = None
    # 비교 대상으로 알아볼 경쟁사 이름. 비어 있으면 모델이 읽은 이름을 그대로 둔다
    competitor_names: list[str] = Field(default_factory=list)


class ClassifySignalOutput(TaskModel):
    category: SignalCategory
    confidence: float
    competitor_name: str | None = None
    compare_basis: CompareBasis | None = None

    @field_validator("confidence")
    @classmethod
    def _clamp(cls, value: float) -> float:
        # signals.classifier_confidence는 NUMERIC(3,2)
        return round(min(max(float(value), 0.0), 1.0), 2)

    @field_validator("competitor_name")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value.strip()


def build_messages(inp: ClassifySignalInput) -> list[dict[str, str]]:
    parts = [wrap_data("소비자 문장", inp.text)]
    if inp.competitor_names:
        parts.append("알아볼 경쟁사 이름: " + ", ".join(inp.competitor_names))
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def check_output(inp: ClassifySignalInput, out: ClassifySignalOutput, trace=None) -> ClassifySignalOutput:
    """ID 확인과 같은 뜻: 경쟁사 목록이 주어졌으면 목록에 있는 이름만 남긴다."""
    if not inp.competitor_names or out.competitor_name is None:
        return out
    by_key = {normalize_text(name): name for name in inp.competitor_names}
    matched = by_key.get(normalize_text(out.competitor_name))
    if trace is not None:
        trace.guard("competitor_name_check", dropped=0 if matched else 1, total=1)
    if matched:
        return out.model_copy(update={"competitor_name": matched})
    return out.model_copy(update={"competitor_name": None, "compare_basis": None})
