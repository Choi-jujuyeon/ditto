from contextlib import ExitStack

from fastapi.testclient import TestClient
from sqlalchemy import select

from ai import recorder
from core.isolation import demo_scope
from db.models import LlmCall
from db.session import get_engine, session_scope
from main import create_app


def test_readiness_requires_initialized_database(client, monkeypatch):
    assert client.get("/readyz").status_code == 200
    def unavailable(*args, **kwargs):
        raise ConnectionError()
    monkeypatch.setattr("db.session.get_engine", unavailable)
    assert client.get("/readyz").status_code == 503
    assert client.get("/healthz").status_code == 200


def test_readiness_before_initialization():
    assert TestClient(create_app()).get("/readyz").status_code == 503


def test_model_log_works_with_all_foreground_connections_in_use(client):
    from services.ai_records import write_llm_call

    engine = get_engine()
    assert get_engine(telemetry=True) is not engine
    row_id = recorder.new_id("call")
    with ExitStack() as occupied:
        for _ in range(10):
            occupied.enter_context(engine.connect())
        write_llm_call(dict(id=row_id, task="translate", mode="FALLBACK_RULE", latency_ms=1, ok=True))
    with session_scope() as db:
        assert db.scalar(select(LlmCall.id).where(LlmCall.id == row_id)) == row_id


def test_in_memory_records_do_not_cross_demo_boundary(monkeypatch):
    monkeypatch.setattr(recorder, "_trace_sink", recorder._memory_trace_sink)
    with demo_scope():
        recorder.record_trace({"id": "demo-memory-only"})
        assert any(row["id"] == "demo-memory-only" for row in recorder.memory_traces())
    assert all(row["id"] != "demo-memory-only" for row in recorder.memory_traces())
