"""소비자 신호 저장. 기준: docs/03 3-5절 `signals`, docs/04 9절, docs/06 3절 `classify_signal`.

사유 문장을 `classify_signal`로 분류해 한 줄 저장한다. 분류가 모델인지 규칙인지 `classified_by`에 남긴다.
marketing 동의가 꺼져 있어도 저장한다. 집계(services/insights.py)가 매번 동의를 보고 뺀다.
추천 피드백(RECOMMENDATION_FEEDBACK)이 쓰고, 실험 응답(OFFER_RESPONSE)과 대화(CHAT)도 같은 함수를 쓸 수 있다.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.guards import normalize_text
from ai.tasks import detect_lang
from ai.tasks.classify_signal import ClassifySignalInput, ClassifySignalOutput
from ai.trace import Trace
from core.ids import new_id
from db.models import Competitor, Signal, User
from schemas.common import AiMeta


def record_signal(
    db: Session,
    user: User,
    *,
    kind: str,
    text: str,
    source: str,
    product_id: str | None = None,
    recommendation_id: str | None = None,
    exposure_id: str | None = None,
    trace: Trace | None = None,
) -> tuple[Signal, AiMeta]:
    competitors = list(db.scalars(select(Competitor).where(Competitor.is_own.is_not(True))))
    names = [c.name for c in competitors if c.name]
    lang = detect_lang(text)
    out, meta = run_task(
        "classify_signal",
        ClassifySignalInput(text=text, lang=lang, competitor_names=names),
        ClassifySignalOutput,
        trace=trace,
    )
    competitor_id = None
    if out.competitor_name:
        key = normalize_text(out.competitor_name)
        competitor_id = next((c.id for c in competitors if normalize_text(c.name or "") == key), None)
    row = Signal(
        id=new_id("sig"),
        user_id=user.id,
        product_id=product_id,
        kind=kind,
        text_original=text,
        lang=lang,
        category=out.category,
        classified_by="MODEL" if meta.mode == "MODEL" else "RULE",
        classifier_confidence=Decimal(str(out.confidence)),
        competitor_id=competitor_id,
        compare_basis=out.compare_basis if competitor_id else None,
        source=source,
        recommendation_id=recommendation_id,
        exposure_id=exposure_id,
        data_label="SAMPLE" if user.is_demo else "REAL",
    )
    db.add(row)
    db.flush()
    return row, meta
