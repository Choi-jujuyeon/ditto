"""DB 연결. 테이블은 PostgreSQL 스키마 `tt_<SCHEMA_VERSION>` 안에 둔다(docs/02-기술-명세서.md 7절).

연결마다 `search_path`를 `<스키마>, public`으로 맞춘다. pgvector 형식은 public에 있다.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from core.config import get_settings
from core.errors import ApiError

_engines: dict[tuple[str, str, bool], Engine] = {}
_lock = Lock()


def _sqlalchemy_url(url: str) -> str:
    # postgres:// 와 postgresql:// 를 psycopg 3 드라이버로 연다
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def get_engine(*, telemetry: bool = False) -> Engine:
    settings = get_settings()
    if not settings.database_url:
        raise ApiError(500, "INTERNAL", "DATABASE_URL이 설정되지 않았습니다.")
    key = (settings.database_url, settings.db_schema, telemetry)
    with _lock:
        engine = _engines.get(key)
        if engine is None:
            options = f"-csearch_path={settings.db_schema},public"
            if telemetry:
                options += " -cstatement_timeout=750 -clock_timeout=250"
            engine = create_engine(
                _sqlalchemy_url(settings.database_url),
                pool_pre_ping=True,
                pool_size=1 if telemetry else 5,
                max_overflow=0 if telemetry else 5,
                pool_timeout=0.15 if telemetry else 30,
                connect_args={"options": options, "connect_timeout": 2 if telemetry else 5},
            )
            _engines[key] = engine
    return engine


def dispose_engines() -> None:
    with _lock:
        for engine in _engines.values():
            engine.dispose()
        _engines.clear()


@contextmanager
def session_scope(*, telemetry: bool = False) -> Iterator[Session]:
    """끝나면 커밋, 예외면 되돌린다."""
    session = Session(bind=get_engine(telemetry=telemetry), expire_on_commit=False, autoflush=False)
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Iterator[Session]:
    """FastAPI 의존성. 요청이 끝나면 커밋한다."""
    with session_scope() as session:
        yield session
