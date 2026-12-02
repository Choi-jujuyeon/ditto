"""후기 임베딩 채우기. 기준: docs/06 7절 1번, docs/작업지시/M4-후기와-검증.md.

앱이 시작한 뒤 백그라운드에서 `reviews.embedding`이 빈 후기만 채운다. 입력은 `text_original`.
- 임베딩을 쓸 수 없으면(LLM_MODE=mock, 모델 이름이나 키가 없음) 아무것도 하지 않는다.
- 여러 건을 묶어 보낸다(ai.embeddings.MAX_BATCH). 다시 시작해도 이미 채운 것은 다시 만들지 않는다.
- 실패해도 앱은 뜬다. 채우지 못한 후기는 낱말 점수 검색으로 찾는다(services/reviews.search_reviews).
"""

from __future__ import annotations

import logging
import threading

from sqlalchemy import select

from ai.embeddings import MAX_BATCH, embed_texts, embedding_available
from db.models import Review
from db.session import session_scope

logger = logging.getLogger("app.embeddings")

_thread_lock = threading.Lock()
_thread: threading.Thread | None = None


def fill_missing_embeddings(*, batch_size: int = MAX_BATCH, max_batches: int | None = None) -> int:
    """임베딩이 빈 후기를 채우고 채운 건수를 돌려준다. 쓸 수 없거나 실패하면 그때까지의 건수."""
    if not embedding_available():
        return 0
    filled = 0
    batches = 0
    while max_batches is None or batches < max_batches:
        with session_scope() as db:
            rows = list(db.scalars(
                select(Review).where(Review.embedding.is_(None), Review.text_original.is_not(None),
                                     Review.source.is_distinct_from("KAGGLE"),
                                     Review.source.is_distinct_from("KAGGLE_ARCHIVE"))
                .order_by(Review.id).limit(batch_size)
            ))
            if not rows:
                break
            vectors = embed_texts([r.text_original or "" for r in rows])
            if vectors is None:
                break
            for row, vector in zip(rows, vectors):
                row.embedding = vector
            filled += len(rows)
        batches += 1
    return filled


def _run() -> None:
    try:
        filled = fill_missing_embeddings()
        if filled:
            logger.info("review embeddings filled", extra={"rows": filled})
    except Exception as exc:  # noqa: BLE001  채우기가 실패해도 앱은 계속 돈다
        logger.warning("review embedding fill failed", extra={"error": type(exc).__name__})


def start_background_fill() -> threading.Thread | None:
    """백그라운드 채우기를 한 번 시작한다. 쓸 수 없으면 시작하지 않는다."""
    global _thread
    try:
        if not embedding_available():
            return None
    except Exception:  # noqa: BLE001
        return None
    with _thread_lock:
        if _thread is not None and _thread.is_alive():
            return _thread
        _thread = threading.Thread(target=_run, name="review-embeddings", daemon=True)
        _thread.start()
        return _thread
