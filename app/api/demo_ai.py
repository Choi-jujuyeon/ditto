"""점검용 공개 API 중 모델 작업. `/api/v1/demo`에 붙는다. 기준: docs/04-API-명세서-USER.md 11절.

`DEMO_PUBLIC_ENABLED=true`일 때만 열린다. 인증 없음. 결과를 저장하지 않는다.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from ai.client import AiMeta, run_task
from ai.tasks import detect_lang
from ai.tasks.classify_signal import ClassifySignalInput, ClassifySignalOutput, CompareBasis, SignalCategory

router = APIRouter(tags=["demo"])

# 시드(competitors.json)의 경쟁사 이름. 자사는 비교 대상이 아니므로 뺀다
DEMO_COMPETITOR_NAMES = ["Soko Glam", "Ulta Beauty", "Amazon", "Target"]


class _Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# 필드가 text 하나라 별칭을 두지 않는다. FastAPI 0.115.12와 pydantic 2.14에서 요청 본문 모델에
# alias_generator를 두면 UnsupportedFieldAttributeWarning이 난다.
class DemoClassifyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class DemoClassifyResponse(_Camel):
    category: SignalCategory
    confidence: float
    competitor_name: str | None = None
    compare_basis: CompareBasis | None = None
    ai: AiMeta


@router.post("/signals/classify", response_model=DemoClassifyResponse)
def classify_signal(body: DemoClassifyRequest) -> DemoClassifyResponse:
    """구매 보류 사유 분류만 한다. 저장하지 않는다. 모델이 실패해도 규칙 결과로 200."""
    text = body.text.strip() or body.text
    inp = ClassifySignalInput(text=text, lang=detect_lang(text), competitor_names=DEMO_COMPETITOR_NAMES)
    out, ai = run_task("classify_signal", inp, ClassifySignalOutput, public_preview=True)
    return DemoClassifyResponse(
        category=out.category,
        confidence=out.confidence,
        competitor_name=out.competitor_name,
        compare_basis=out.compare_basis,
        ai=ai,
    )
