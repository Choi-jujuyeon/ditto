"""샘플 후기 번역 미리 채우기. 기준: docs/06 7절, services/matched_reviews.py 5번.

맞춤 후기는 번역이 저장되지 않은 후기를 볼 때마다 `translate`를 부른다. 앱이 뜬 뒤 백그라운드에서 미리 채운다.
- 대상: source=SEED 이고 원문이 있는 샘플 후기. 대상 언어는 ko 와 en 으로 고정한다(한국어 원문은 영어로,
  영어 원문은 한국어로). 새로 가입하는 사용자의 기본 언어가 en 이라 지금 사용자의 언어만 보면 모자란다.
  원문이 없는 외부 후기는 건드리지 않는다.
- 번역과 저장은 matched_reviews._translate 를 그대로 쓴다(모델 번역만 reviews.text_translated 에 저장).
  그래서 다시 시작해도 이미 채운 것은 다시 하지 않는다.
- 모델을 쓸 수 없으면(LLM_MODE=mock, 키나 모델 이름이 없음) 아무것도 하지 않는다. 실패해도 앱은 뜬다.
- 한 번에 두세 건씩(LLM_MAX_CONCURRENCY 의 절반, 최대 3) 보낸다. 대화와 추천 요청이 쓸 자리를 남긴다.
- 로그에는 건수와 걸린 시간만 남긴다. 후기 원문과 번역문은 남기지 않는다.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from ai.client import model_ready
from core.config import get_settings
from db.models import Review
from db.session import session_scope
from schemas.common import AiMeta
from services.matched_reviews import _translate

logger = logging.getLogger("app.translations")

MAX_WORKERS = 3
TARGET_LOCALES = ("ko", "en")  # 맞춤 후기가 옮길 수 있는 언어(matched_reviews._locale)

_thread_lock = threading.Lock()
_thread: threading.Thread | None = None


def _available() -> bool:
    _, code = model_ready()
    return code is None


def _workers() -> int:
    return max(1, min(MAX_WORKERS, get_settings().llm_max_concurrency // 2))


def pending_translations() -> list[tuple[str, str]]:
    """(후기 ID, 옮길 locale) 목록. 번역이 아직 없는 것만."""
    with session_scope() as db:
        rows = db.scalars(select(Review).where(Review.source == "SEED", Review.text_original.is_not(None),
                                               Review.lang.in_(("en", "ko"))).order_by(Review.id))
        out = []
        for r in rows:
            cache = r.text_translated if isinstance(r.text_translated, dict) else {}
            out += [(r.id, loc) for loc in TARGET_LOCALES if loc != r.lang and not cache.get(loc)]
        return out


def _translate_one(review_id: str, locale: str) -> str:
    """FILLED(모델 번역을 저장), SKIPPED(그 사이 채워졌거나 대상이 아님), FAILED(규칙으로 내려감)."""
    metas: list[AiMeta] = []
    with session_scope() as db:
        review = db.get(Review, review_id)
        if review is None:
            return "SKIPPED"
        _translate(db, review, locale, None, metas)  # type: ignore[arg-type]  기록(trace) 없이
    if not metas:
        return "SKIPPED"
    return "FILLED" if metas[0].mode == "MODEL" else "FAILED"


def fill_missing_translations(*, workers: int | None = None) -> int:
    """번역이 빈 샘플 후기를 채우고 채운 건수를 돌려준다. 쓸 수 없으면 0, 한 묶음이 모두 실패하면 멈춘다."""
    if not _available():
        return 0
    jobs = pending_translations()
    size = workers or _workers()
    filled = 0
    with ThreadPoolExecutor(max_workers=size, thread_name_prefix="review-translate") as pool:
        for start in range(0, len(jobs), size):
            chunk = jobs[start:start + size]
            results = list(pool.map(lambda job: _translate_one(*job), chunk))
            filled += results.count("FILLED")
            if results.count("FAILED") == len(results):  # 한 묶음이 모두 실패하면 더 보내지 않는다
                break
    return filled


def _run() -> None:
    started = time.perf_counter()
    try:
        filled = fill_missing_translations()
        if filled:
            logger.info("review translations filled",
                        extra={"rows": filled, "ms": int((time.perf_counter() - started) * 1000)})
    except Exception as exc:  # noqa: BLE001  채우기가 실패해도 앱은 계속 돈다
        logger.warning("review translation fill failed", extra={"error": type(exc).__name__})


def start_background_translations() -> threading.Thread | None:
    """백그라운드 번역을 한 번 시작한다. 모델을 쓸 수 없으면 시작하지 않는다."""
    global _thread
    try:
        if not _available():
            return None
    except Exception:  # noqa: BLE001
        return None
    with _thread_lock:
        if _thread is not None and _thread.is_alive():
            return _thread
        _thread = threading.Thread(target=_run, name="review-translations", daemon=True)
        _thread.start()
        return _thread
