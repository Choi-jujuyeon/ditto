"""앱 조립. 등록 순서는 docs/02-기술-명세서.md 8절 그대로다. 순서가 바뀌면 API가 HTML로 가려진다.

1. /healthz, /db
2. /api/v1/admin/**, /api/v1/demo/**, /api/v1/**  (없는 /api/ 경로는 JSON 404)
3. /admin/assets/** 정적 파일, 그 밖의 /admin, /admin/** 는 static/admin/index.html
4. /assets/** 정적 파일, 그 밖의 모든 GET은 static/user/index.html

정적 폴더가 없으면(테스트 환경) 3과 4를 건너뛴다.
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from api import demo, demo_admin, demo_ai
from api.admin import router as admin_router
from api.user import router as user_router
from core.config import get_settings
from core.deps import raise_if_other_method, require_admin, token_audience
from core.errors import ApiError, install_error_handlers
from core.isolation import DemoIsolationMiddleware, demo_scope
from core.language import LanguageMiddleware
from core.log import RequestLogMiddleware, setup_logging

setup_logging()
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from ai.mission_runner import get_runner, stop_runner
    from services.ai_records import install_db_sinks, uninstall_db_sinks

    app.state.db_ready = False
    sinks_installed = False
    if get_settings().database_url:
        try:
            from db.schema import init_db

            init_db(catalog_reviews=False)  # 외부 후기 90만 건은 아래 백그라운드에서 넣는다
            if get_settings().demo_login_enabled or get_settings().demo_public_enabled:
                with demo_scope():
                    init_db(catalog_reviews=False)
            install_db_sinks()
            sinks_installed = True
            if get_settings().seed_on_start:
                from services.catalog_import import start_background_import  # /healthz 는 이것을 기다리지 않는다

                start_background_import()
            from services.review_embeddings import start_background_fill  # 빈 후기 임베딩을 채운다(M4)

            start_background_fill()
            from services.review_translations import start_background_translations  # 샘플 후기 번역을 미리(M10)

            start_background_translations()
            get_runner().start_recovery()
            app.state.db_ready = True
        except Exception as exc:  # noqa: BLE001
            logger.error("db init failed", extra={"error": type(exc).__name__})
            if sinks_installed:
                uninstall_db_sinks()
            raise RuntimeError("Database initialization failed") from None
    try:
        yield
    finally:
        app.state.db_ready = False
        if sinks_installed:
            stop_runner()
            uninstall_db_sinks()

DEFAULT_STATIC_DIR = Path(__file__).resolve().parent / "static"
ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
DEV_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]


def _file_or_index(root: Path, rel_path: str) -> FileResponse:
    """root 안에 있는 파일이면 그 파일, 아니면 index.html. root 밖으로 나가는 경로는 막는다."""
    base = root.resolve()
    if rel_path:
        candidate = (base / rel_path).resolve()
        if candidate.is_relative_to(base) and candidate.is_file():
            return FileResponse(candidate)
    return FileResponse(base / "index.html", media_type="text/html")


def _add_spa(app: FastAPI, root: Path, url_prefix: str, name: str) -> None:
    """url_prefix 아래의 assets를 정적 파일로, 그 밖의 GET은 index.html로 보낸다."""
    assets = root / "assets"
    if assets.is_dir():
        app.mount(f"{url_prefix}/assets", StaticFiles(directory=assets), name=f"{name}-assets")

    if url_prefix:
        @app.get(url_prefix, include_in_schema=False)
        def spa_root() -> FileResponse:
            return _file_or_index(root, "")

        @app.get(url_prefix + "/{path:path}", include_in_schema=False)
        def spa_path(path: str) -> FileResponse:
            return _file_or_index(root, path)
    else:
        @app.get("/{path:path}", include_in_schema=False)
        def spa_any(path: str) -> FileResponse:
            # /api/ 는 앞에서 처리하지만, 혹시 내려오더라도 HTML을 돌려주지 않는다
            if path == "api" or path.startswith("api/"):
                raise ApiError(404)
            return _file_or_index(root, path)


def create_app(static_dir: Path | None = None) -> FastAPI:
    settings = get_settings()
    static_root = Path(static_dir) if static_dir is not None else DEFAULT_STATIC_DIR

    app = FastAPI(title="Trend Twin", version="0.1.0", lifespan=lifespan)
    install_error_handlers(app)
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(LanguageMiddleware)
    app.add_middleware(DemoIsolationMiddleware)

    if settings.is_dev:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=DEV_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # 1. /healthz, /db
    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    def readyz():
        from sqlalchemy import text
        from db.session import get_engine

        if getattr(app.state, "db_ready", False):
            try:
                with get_engine().connect() as conn:
                    conn.execute(text("SELECT 1 FROM users LIMIT 0"))
                return {"status": "ready"}
            except Exception:
                pass
        return JSONResponse({"status": "unavailable"}, status_code=503)

    @app.get("/db")
    def db():
        """RDS 연결과 pgvector 확인"""
        database_url = get_settings().database_url
        if not database_url:
            raise ApiError(500, "INTERNAL", "DATABASE_URL이 설정되지 않았습니다.")
        with psycopg.connect(database_url, connect_timeout=5) as conn:
            version = conn.execute("select version()").fetchone()[0]
            vector = conn.execute(
                "select extversion from pg_extension where extname = 'vector'"
            ).fetchone()
        return {"postgres": version.split(",")[0], "pgvector": vector[0] if vector else None}

    # 2. API: admin → demo → user. 없는 경로는 JSON 404 (관리자 경로는 토큰 확인이 먼저)
    app.include_router(admin_router, prefix="/api/v1/admin")
    if settings.demo_public_enabled:
        app.include_router(demo.router, prefix="/api/v1/demo")
        app.include_router(demo_ai.router, prefix="/api/v1/demo")
        app.include_router(demo_admin.router, prefix="/api/v1/demo")
    app.include_router(user_router, prefix="/api/v1")

    # 있는 경로를 다른 메서드로 부르면 405. 없는 관리자 경로는 토큰 확인(401/403) 뒤 404
    @app.api_route("/api/v1/admin/{rest:path}", methods=ALL_METHODS, include_in_schema=False)
    def admin_not_found(rest: str, request: Request):
        raise_if_other_method(request)
        require_admin(request)
        raise ApiError(404)

    @app.api_route("/api/{rest:path}", methods=ALL_METHODS, include_in_schema=False)
    def api_not_found(rest: str, request: Request):
        raise_if_other_method(request)
        # 소비자 경로(/api/v1/**)는 aud=user. 관리자 토큰이면 403 (docs/02 6절, T-01)
        user_path = rest.startswith("v1/") and not rest.startswith(("v1/demo/", "v1/admin"))
        if user_path and token_audience(request) == "admin":
            raise ApiError(403, "FORBIDDEN")
        raise ApiError(404)

    @app.api_route("/api", methods=ALL_METHODS, include_in_schema=False)
    def api_root_not_found():
        raise ApiError(404)

    # 3. 관리자 앱
    admin_root = static_root / "admin"
    if (admin_root / "index.html").is_file():
        _add_spa(app, admin_root, "/admin", "admin")

    # 4. 소비자 앱
    user_root = static_root / "user"
    if (user_root / "index.html").is_file():
        _add_spa(app, user_root, "", "user")

    return app


app = create_app()
