"""경쟁사 조건표에 관찰 문장 붙이기. 기준: docs/06 3절 `analyze_market`, 4-3절 3단계.

출력: { observations: {text, refOfferIds[]}[] }
금액 차이는 코드가 계산해 넣는다. 모델 문장에 숫자가 있으면 버린다.
저장된 경쟁사 포지셔닝(근거 인용이 있는 것)이 있으면 `positioning`으로 함께 넘겨 관찰 문장의 근거로 쓰게 한다.
"""

from __future__ import annotations

import json

from pydantic import Field

from ai.guards import filter_sentences, keep_known_ids, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "analyze_market"


class MarketOfferFact(TaskModel):
    id: str
    competitor_name: str
    is_own: bool
    offer_type: str
    benefit_text: str | None = None
    min_order_usd: float | None = None
    free_shipping_threshold_usd: float | None = None
    short_of_min_order_usd: float | None = None


class MarketPositioningFact(TaskModel):
    """저장된 경쟁사 포지셔닝(근거 인용이 있는 것만). 관찰 문장의 근거로 쓸 수 있다."""

    competitor_name: str
    aspect: str
    text: str
    quote: str
    is_hypothetical: bool = False


class AnalyzeMarketInput(TaskModel):
    item_name: str
    item_price_usd: float
    offers: list[MarketOfferFact]
    unverified_competitors: list[str]
    positioning: list[MarketPositioningFact] = Field(default_factory=list)


class Observation(TaskModel):
    text: str
    ref_offer_ids: list[str]


class AnalyzeMarketOutput(TaskModel):
    observations: list[Observation]


def build_messages(inp: AnalyzeMarketInput) -> list[dict[str, str]]:
    offers = json.dumps([o.model_dump(by_alias=True) for o in inp.offers], ensure_ascii=False)
    body = (
        f"비교 상품: {inp.item_name} (단품 가격 {inp.item_price_usd})\n조건표: {offers}\n"
        f"값을 확인하지 못한 경쟁사: {', '.join(inp.unverified_competitors) or '없음'}"
    )
    if inp.positioning:
        body += "\n포지셔닝: " + json.dumps([p.model_dump(by_alias=True) for p in inp.positioning], ensure_ascii=False)
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": wrap_data("조건표", body)}]


def check_output(inp: AnalyzeMarketInput, out: AnalyzeMarketOutput, trace=None) -> AnalyzeMarketOutput:
    ids = [o.id for o in inp.offers]
    kept, dropped_text, dropped_ids = [], 0, 0
    for item in out.observations:
        text, n = filter_sentences(item.text)
        dropped_text += n
        refs, d = keep_known_ids(item.ref_offer_ids, lambda x: x, ids)
        dropped_ids += d
        if text:
            kept.append(Observation(text=text, ref_offer_ids=refs))
    if trace is not None:
        trace.guard("number_and_claim_filter", dropped=dropped_text, total=len(out.observations))
        trace.guard("id_check", dropped=dropped_ids, total=sum(len(o.ref_offer_ids) for o in out.observations))
    return AnalyzeMarketOutput(observations=kept)
