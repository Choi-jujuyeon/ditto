"""외부 후기 메타데이터를 시작을 막지 않고 백그라운드에서 넣는다(docs/02 7절).

후기 임베딩 채우기(services/review_embeddings.py)와 같은 방식이다. /healthz 는 이 적재를 기다리지 않는다.
- 기다리지 않는 잠금(pg_try_advisory_xact_lock)을 쓴다. 다른 세션이 쥐고 있으면 로그를 남기고 잠시 뒤 다시 본다.
- 적재 세션에 TCP keepalive 를 짧게 걸어, 프로세스가 죽어도 DB 쪽 세션과 잠금이 오래 남지 않게 한다.
- 실패해도 앱은 그대로 돈다. 다음 시작 때 다시 시도한다.
"""

from __future__ import annotations

import logging
import threading
import time

from core.config import get_settings
from core.isolation import demo_scope
from db import catalog as catalog_files
from db.seed import kaggle_reviews_pending, load_kaggle_reviews
from db.session import session_scope

logger = logging.getLogger("app.db")

RETRY_SECONDS = 30
MAX_ATTEMPTS = 20

_thread: threading.Thread | None = None
_thread_lock = threading.Lock()


def _scopes() -> list[bool]:
    """후기를 채울 스키마. 데모를 켜면 데모 스키마(ttdemo_)에도 같은 외부 후기를 넣는다."""
    settings = get_settings()
    return [False, True] if settings.demo_login_enabled or settings.demo_public_enabled else [False]


def import_once(demo: bool = False) -> int | None:
    """한 번 시도한다. 넣었거나 이미 최신이면 행 수, 다른 세션이 적재 중이면 None."""
    with demo_scope(demo), session_scope() as db:
        catalog_files.guard_import_session(db)
        return load_kaggle_reviews(db)


def _run_one(demo: bool) -> None:
    started = time.monotonic()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            rows = import_once(demo)
        except Exception as exc:  # noqa: BLE001  앱은 계속 돈다
            logger.error("catalog review import failed", extra={"error": type(exc).__name__, "demo": demo})
            return
        if rows is not None:
            logger.info("catalog reviews ready",
                        extra={"rows": rows, "seconds": round(time.monotonic() - started, 1), "demo": demo})
            return
        logger.info("catalog review import waiting", extra={"attempt": attempt, "retryInSeconds": RETRY_SECONDS})
        time.sleep(RETRY_SECONDS)
    logger.error("catalog review import gave up", extra={"attempts": MAX_ATTEMPTS, "demo": demo})


def _run() -> None:
    for demo in _scopes():
        if _pending(demo):
            _run_one(demo)


def _pending(demo: bool) -> bool:
    try:
        with demo_scope(demo), session_scope() as db:
            return kaggle_reviews_pending(db)
    except Exception as exc:  # noqa: BLE001
        logger.error("catalog review check failed", extra={"error": type(exc).__name__, "demo": demo})
        return False


def pending() -> bool:
    return any(_pending(demo) for demo in _scopes())


def start_background_import() -> threading.Thread | None:
    """넣을 후기가 있으면 백그라운드 적재를 한 번 시작한다. 없으면 시작하지 않는다."""
    global _thread
    if not pending():
        return None
    with _thread_lock:
        if _thread is not None and _thread.is_alive():
            return _thread
        _thread = threading.Thread(target=_run, name="catalog-reviews", daemon=True)
        _thread.start()
        return _thread
