from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier
from types import SimpleNamespace

from sqlalchemy import select, text

from ai import client as ai_client
from ai import public_budget
from ai.rules.mission import plan_mission
from ai.tasks.classify_signal import ClassifySignalInput, ClassifySignalOutput
from ai.tasks.plan_mission import PlanMissionInput
from ai.tasks.translate import TranslateInput, TranslateOutput
from ai_fakes import FakeClient, llm  # noqa: F401
from core.config import get_settings
from core.isolation import demo_scope
from db.models import AuditLog
from db.session import dispose_engines, session_scope


SIGNAL = "/api/v1/demo/signals/classify"
PLAN = "/api/v1/demo/admin/missions/plan"
PRIVATE_TEXT = "private-budget-fixture"
SIGNAL_RESULT = '{"category":"PRICE","confidence":0.9,"competitorName":null,"compareBasis":null}'


class PreviewClient(FakeClient):
    def __init__(self):
        super().__init__(default=SIGNAL_RESULT)
        self.counted = []
        self.generated = []
        self.input_tokens = 100
        self.fail = False
        self.responses = SimpleNamespace(input_tokens=SimpleNamespace(count=self.count), create=self.generate)

    def count(self, **kwargs):
        self.counted.append(kwargs)
        return SimpleNamespace(input_tokens=self.input_tokens)

    def generate(self, **kwargs):
        self.generated.append(kwargs)
        if self.fail:
            raise TimeoutError()
        output = SIGNAL_RESULT
        if kwargs["text"]["format"]["name"] == "PlanMissionOutput":
            output = plan_mission(PlanMissionInput(goal_text="new", competitors=[])).model_dump_json(by_alias=True)
        return SimpleNamespace(output_text=output, status="completed")


def enable(monkeypatch, llm, calls, tokens):
    monkeypatch.setenv("DEMO_AI_DAILY_CALLS", str(calls))
    monkeypatch.setenv("DEMO_AI_DAILY_TOKENS", str(tokens))
    fake = PreviewClient()
    llm("model", client=fake)
    return fake


def classify(client):
    response = client.post(SIGNAL, json={"text": PRIVATE_TEXT})
    assert response.status_code == 200
    return response.json()["ai"]["mode"]


def test_public_previews_share_one_persistent_call_allowance(fresh_client, monkeypatch, llm):
    fake = enable(monkeypatch, llm, 4, 100_000)
    assert fresh_client.post(PLAN, json={"goalText": PRIVATE_TEXT}).json()["ai"]["mode"] == "MODEL"
    with ThreadPoolExecutor(max_workers=3) as workers:
        assert sorted(workers.map(classify, [fresh_client] * 3)) == ["FALLBACK_RULE", "FALLBACK_RULE", "MODEL"]
    assert len(fake.counted) == len(fake.generated) == 2
    for counted, sent in zip(fake.counted, fake.generated):
        assert counted["input"] == sent["input"] and counted["text"] == sent["text"]
        assert sent["store"] is False and sent["max_output_tokens"] > 0
    with session_scope() as db:
        row = db.scalar(select(AuditLog).where(AuditLog.action == "PUBLIC_AI_BUDGET"))
        assert row.detail == {"calls": 4, "reservedTokens": 8192 + 4096}
        assert PRIVATE_TEXT not in str(row.detail)
    with demo_scope(), session_scope() as db:
        from db.seed import reset_demo
        reset_demo(db)
    dispose_engines()
    get_settings.cache_clear()
    ai_client.set_openai_client(fake)
    assert classify(fresh_client) == "FALLBACK_RULE" and len(fake.counted) == 2
    inp = ClassifySignalInput(text="price", lang="en", competitor_names=[])
    assert ai_client.run_task("classify_signal", inp, ClassifySignalOutput)[1].mode == "MODEL"
    with demo_scope():
        assert ai_client.run_task("classify_signal", inp, ClassifySignalOutput)[1].mode == "FALLBACK_RULE"


def test_other_demo_tasks_stay_off_even_with_opt_in(monkeypatch, llm):
    fake = enable(monkeypatch, llm, 10, 100_000)
    with demo_scope():
        task_input = TranslateInput(text=PRIVATE_TEXT, target_lang="ko")
        _, ai = ai_client.run_task("translate", task_input, TranslateOutput, public_preview=True)
        assert ai.mode == "FALLBACK_RULE"
        assert ai_client.model_ready() == (None, ai_client.MOCK_MODE)
    assert not fake.counted and not fake.generated and not fake.calls


def test_excessive_input_and_failed_calls_never_retry_public_generation(fresh_client, monkeypatch, llm):
    fake = enable(monkeypatch, llm, 4, 100_000)
    fake.input_tokens = 200_000
    assert classify(fresh_client) == "FALLBACK_RULE" and len(fake.counted) == 1 and not fake.generated
    fake.input_tokens, fake.fail = 100, True
    assert classify(fresh_client) == "FALLBACK_RULE" and len(fake.generated) == 1
    assert classify(fresh_client) == "FALLBACK_RULE" and len(fake.counted) == 2
    assert not fake.calls


def test_daily_tokens_gate_requests_before_transmitting_another_prompt(fresh_client, monkeypatch, llm):
    fake = enable(monkeypatch, llm, 8, 800)
    assert classify(fresh_client) == "MODEL"
    assert fake.generated[0]["max_output_tokens"] + fake.input_tokens <= 800
    assert classify(fresh_client) == "FALLBACK_RULE" and len(fake.counted) == len(fake.generated) == 1


def test_public_request_needs_budget_and_supported_count_endpoint(fresh_client, monkeypatch, llm):
    fake = enable(monkeypatch, llm, 1, 100_000)
    assert classify(fresh_client) == "FALLBACK_RULE" and not fake.counted
    fake = enable(monkeypatch, llm, 2, 100_000)
    del fake.responses.input_tokens
    assert classify(fresh_client) == "FALLBACK_RULE" and not fake.generated and not fake.calls

    def unavailable(*_):
        raise TimeoutError()

    fake = enable(monkeypatch, llm, 8, 100_000)
    monkeypatch.setattr("ai.public_budget.reserve", unavailable)
    assert classify(fresh_client) == "FALLBACK_RULE"
    assert not fake.counted and not fake.generated and not fake.calls


def test_independent_db_connections_share_first_and_last_reservation(fresh_client, monkeypatch, llm):
    enable(monkeypatch, llm, 6, 500)
    barrier = Barrier(3)

    @contextmanager
    def independent_connection(*, telemetry):
        with session_scope() as db:
            db.execute(text("SELECT 1"))
            barrier.wait(timeout=10)
            yield db

    monkeypatch.setattr(public_budget, "session_scope", independent_connection)
    settings = get_settings()
    with ThreadPoolExecutor(max_workers=3) as workers:
        reservations = list(workers.map(lambda _: public_budget.reserve(settings, 300), range(3)))
    assert sorted(reservations) == [0, 200, 300]
