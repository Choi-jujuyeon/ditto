import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cmo_api import EvaluationWorker, configure
from cmo_store import Store


def create_app(store=None):
    # The local file is a sibling of the backend checkout, outside its build context.
    repo_root = Path(__file__).resolve().parent.parent
    load_dotenv(repo_root.parent / ".ditto-cmo" / ".env", override=False,
                interpolate=False, encoding="utf-8-sig")
    store = store if store is not None else Store()

    @asynccontextmanager
    async def lifespan(app):
        worker = EvaluationWorker(store)
        app.state.worker = worker
        worker.start()
        try:
            yield
        finally:
            worker.stop()

    app = FastAPI(title="Ditto · team22", lifespan=lifespan)
    app.state.store = store
    origins = [origin.strip() for origin in os.getenv("CMO_FRONTEND_ORIGINS", "").split(",") if origin.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PUT"],
                           allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
                           expose_headers=["Location"])

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/")
    def root():
        return {"team": "psh-22", "message": "hello from hack2026-team22.pre-skala.com"}

    @app.get("/db")
    def db():
        """RDS 연결과 pgvector 확인"""
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as conn:
            version = conn.execute("select version()").fetchone()[0]
            vector = conn.execute("select extversion from pg_extension where extname = 'vector'").fetchone()
        return {"postgres": version.split(",")[0], "pgvector": vector[0] if vector else None}

    configure(app)
    return app


app = create_app()
