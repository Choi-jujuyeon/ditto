"""경쟁사 소개 글에서 포지셔닝 뽑기. 기준: docs/05 3절 `POST /competitors/{competitorId}/positioning/extract`, docs/06 6절.

출력: { items: {aspect, text, quote}[] }   aspect: TARGET(타깃) | PRICE_RANGE(가격대) | CURATION(큐레이션) | MESSAGE(메시지)

- 붙여 넣은 소개 글은 `wrap_data`로 감싼 자료로만 넘긴다. 그 안의 지시는 따르지 않는다고 프롬프트에 적는다.
- 측면마다 근거 인용이 있어야 한다. 인용이 없는 항목은 내보내지 않는다(services/market.py).
- 인용이 원문에 그대로 있는지, 지시처럼 보이는 문장이 아닌지, 요약 문장의 숫자가 인용 안에 있는지는
  `verify_positioning`이 코드로 확인한다. 모델 결과든 규칙 결과든 같은 확인을 거친다. 확인되지 않은 항목은
  지우지 않고 `quoteVerified=false`로 두어 사람이 고치거나 지우게 한다. 저장할 때 서버가 다시 확인한다.
- 지시 문장 판별과 숫자 대조는 조건 뽑기(`extract_competitor_offer`)와 같은 함수를 쓴다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ai.guards import has_forbidden_expression, quote_in_source, wrap_data
from ai.tasks import TaskModel, load_prompt
from ai.tasks.extract_competitor_offer import looks_like_instruction, number_in_quote, numbers_in

TASK = "extract_positioning"

Aspect = Literal["TARGET", "PRICE_RANGE", "CURATION", "MESSAGE"]
ASPECTS: tuple[str, ...] = Aspect.__args__  # type: ignore[attr-defined]


class ExtractPositioningInput(TaskModel):
    competitor_name: str
    raw_text: str = Field(min_length=1, max_length=20000)


class PositioningDraft(TaskModel):
    aspect: Aspect
    text: str = ""                 # 한 문장 요약(한국어)
    quote: str | None = None       # 그 요약의 근거인 소개 글 문장. 없으면 그 항목은 내보내지 않는다


class ExtractPositioningOutput(TaskModel):
    items: list[PositioningDraft]


def build_messages(inp: ExtractPositioningInput) -> list[dict[str, str]]:
    body = wrap_data(f"{inp.competitor_name} 소개 글", inp.raw_text)
    return [{"role": "system", "content": load_prompt(TASK)}, {"role": "user", "content": body}]


def check_output(inp: ExtractPositioningInput, out: ExtractPositioningOutput, trace=None) -> ExtractPositioningOutput:
    """모델 출력의 인용을 원문과 대조한 건수를 남긴다. 항목마다의 판정은 verify_positioning 이 한다."""
    if trace is not None:
        total = len(out.items)
        dropped = sum(1 for d in out.items if not verify_positioning(d.text, d.quote, inp.raw_text))
        trace.guard("quote_check", dropped=dropped, total=total)
    return out


# ---------------------------------------------------------------- 코드 확인


def verify_positioning(text: str | None, quote: str | None, raw_text: str) -> bool:
    """요약과 인용이 있고, 인용이 원문에 그대로 있으며 지시 문장이 아니고, 요약의 숫자가 모두 인용 안에 있으면 참.

    요약에 피부 반응·효능을 단정하는 표현이 있으면 거짓이다(docs/06 6절 금지 표현).
    """
    text, quote = (text or "").strip(), (quote or "").strip()
    if not text or not quote:
        return False
    if not quote_in_source(quote, raw_text) or looks_like_instruction(quote):
        return False
    if has_forbidden_expression(text):
        return False
    return all(number_in_quote(n, quote) for n in numbers_in(text))
