"""모델 호출 계층 `run_task` (docs/06 2절, M1 지시서 갈래 B). 가짜 클라이언트만 쓴다."""

import threading

import pytest

from ai import recorder
from ai.client import run_task
from ai.fallback import classify_signal as classify_rule
from ai.tasks.classify_signal import ClassifySignalInput, ClassifySignalOutput
from ai.tasks.translate import TranslateInput, TranslateOutput
from ai.trace import Trace
from ai_fakes import FAKE_MODEL, FakeClient, Raises, Sleep, llm, status_error, timeout_error  # noqa: F401

TEXT = "가격은 괜찮은데 안 맞을까 봐요"
GOOD = '{"category": "FIT_ANXIETY", "confidence": 0.86, "competitorName": null, "compareBasis": null}'
BAD = '{"category": "NOT_A_CATEGORY", "confidence": "high"}'


def _inp(text: str = TEXT, **kw) -> ClassifySignalInput:
    return ClassifySignalInput(text=text, lang="ko", **kw)


def _last_call() -> dict:
    rows = recorder.memory_llm_calls()
    assert rows, "llm_calls 기록이 없습니다"
    return rows[-1]


def test_mock_mode_returns_rule_result_without_calling_model(llm):
    fake = Raises(AssertionError("mock에서는 모델을 부르면 안 된다"))
    llm("mock", client=fake)
    out, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert out == classify_rule(_inp())
    assert out.category == "PRICE"  # 낱말 규칙의 기준선: "가격"이 있으면 PRICE
    assert ai.mode == "FALLBACK_RULE"
    assert ai.model is None
    row = _last_call()
    assert row["mode"] == "FALLBACK_RULE" and row["ok"] is False and row["error_code"] == "MOCK_MODE"
    assert row["model"] is None


def test_timeout_falls_back_without_exception(llm):
    fake = FakeClient([timeout_error()])
    llm("model", client=fake, timeout=7)
    out, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE"
    assert out == classify_rule(_inp())
    assert len(fake.calls) == 1  # 시간 초과는 다시 보내지 않는다
    assert fake.calls[0]["timeout"] == 7.0  # LLM_TIMEOUT_SECONDS
    assert _last_call()["error_code"] == "TIMEOUT"


def test_builtin_timeout_error_also_falls_back(llm):
    llm("model", client=FakeClient([TimeoutError()]))
    out, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE"
    assert _last_call()["error_code"] == "TIMEOUT"


def test_wrong_structure_then_right_is_model(llm):
    fake = FakeClient([BAD, GOOD])
    llm("model", client=fake)
    out, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "MODEL"
    assert ai.model == FAKE_MODEL
    assert out.category == "FIT_ANXIETY"
    assert out.confidence == 0.86
    assert len(fake.calls) == 2
    # 두 번째 요청에는 오류 내용이 붙는다
    retry_note = fake.calls[1]["messages"][-1]
    assert retry_note["role"] == "user" and "category" in retry_note["content"]
    row = _last_call()
    assert row["ok"] is True and row["error_code"] is None and row["model"] == FAKE_MODEL


def test_wrong_structure_twice_falls_back(llm):
    fake = FakeClient([BAD, BAD, GOOD])
    llm("model", client=fake)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE"
    assert len(fake.calls) == 2  # 다시 요청은 한 번뿐
    assert _last_call()["error_code"] == "INVALID_OUTPUT"


@pytest.mark.parametrize("status,code", [(429, "RATE_LIMITED"), (500, "SERVER_ERROR"), (503, "SERVER_ERROR")])
def test_429_and_5xx_retry_once(llm, status, code):
    fake = FakeClient([status_error(status), GOOD])
    llm("model", client=fake)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "MODEL" and len(fake.calls) == 2

    fake = FakeClient([status_error(status), status_error(status), GOOD])
    llm("model", client=fake)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE" and len(fake.calls) == 2
    assert _last_call()["error_code"] == code


def test_other_4xx_is_not_retried(llm):
    fake = FakeClient([status_error(400, param="messages"), GOOD])
    llm("model", client=fake)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE" and len(fake.calls) == 1
    assert _last_call()["error_code"] == "BAD_REQUEST"


def test_unsupported_structured_output_uses_json_mode(llm):
    fake = FakeClient([status_error(400, param="response_format"), GOOD, GOOD])
    llm("model", client=fake)
    out, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "MODEL" and out.category == "FIT_ANXIETY"
    assert [c["kind"] for c in fake.calls] == ["parse", "create"]
    json_call = fake.calls[1]
    assert json_call["response_format"] == {"type": "json_object"}
    assert "JSON 스키마" in json_call["messages"][0]["content"]
    # 같은 모델은 다음부터 바로 JSON 경로
    run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert [c["kind"] for c in fake.calls] == ["parse", "create", "create"]


def test_unexpected_exception_falls_back(llm):
    llm("model", client=Raises(RuntimeError("boom")))
    out, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE" and out == classify_rule(_inp())
    assert _last_call()["error_code"] == "UNEXPECTED"


def test_auto_without_key_uses_rule(llm):
    llm("auto", client=None)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE"
    assert _last_call()["error_code"] == "NO_API_KEY"


def test_missing_model_name_uses_rule(llm):
    fake = FakeClient([GOOD])
    llm("model", client=fake, model=None)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE" and fake.calls == []
    assert _last_call()["error_code"] == "NO_MODEL"


def test_model_name_comes_from_env(llm):
    fake = FakeClient([GOOD])
    llm("model", client=fake, model="name-from-env")
    run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert fake.calls[0]["model"] == "name-from-env"


def test_concurrency_never_exceeds_limit(llm):
    fake = FakeClient(default=Sleep(0.05, GOOD))
    llm("model", client=fake, concurrency=2)
    results = []

    def worker():
        results.append(run_task("classify_signal", _inp(), ClassifySignalOutput)[1].mode)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == ["MODEL"] * 8
    assert fake.completions.max_active <= 2
    assert fake.completions.max_active == 2  # 제한까지는 동시에 보낸다


def test_llm_call_row_has_columns_only_and_no_text(llm):
    rows = []
    llm("model", client=FakeClient([GOOD]))
    recorder.set_llm_call_sink(rows.append)
    run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert len(rows) == 1
    assert set(rows[0]) == set(recorder.LLM_CALL_KEYS)
    assert rows[0]["id"].startswith("llm_") and len(rows[0]["id"]) == 4 + 12
    assert isinstance(rows[0]["latency_ms"], int)
    assert TEXT not in repr(rows[0]) and "FIT_ANXIETY" not in repr(rows[0])


def test_sink_failure_does_not_break_call(llm):
    def broken(_row):
        raise RuntimeError("db down")

    llm("mock")
    recorder.set_llm_call_sink(broken)
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE"


def test_trace_step_and_trace_id(llm):
    traces = []
    llm("model", client=FakeClient([GOOD]))
    recorder.set_trace_sink(traces.append)
    trace = Trace(agent="test_agent", owner_id="usr_000000000001")
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput, trace=trace)
    assert ai.trace_id == trace.id and trace.id.startswith("trc_")
    trace.guard("quote_check", dropped=1, total=3)
    trace.finish()
    trace.finish()  # 두 번 불러도 한 번만 넘긴다
    assert len(traces) == 1
    row = traces[0]
    assert set(row) == set(recorder.TRACE_KEYS)
    model_step, guard_step = row["steps"]
    assert set(model_step) == {"seq", "type", "name", "inputSummary", "outputSummary", "ms", "ok"}
    assert model_step["type"] == "model" and model_step["name"] == "classify_signal" and model_step["ok"] is True
    assert "mode=MODEL" in model_step["outputSummary"] and "category=FIT_ANXIETY" in model_step["outputSummary"]
    assert TEXT not in model_step["inputSummary"]  # 원문 대신 글자 수
    assert guard_step["type"] == "guard" and guard_step["seq"] == 2 and guard_step["ok"] is False


def test_competitor_name_must_be_in_input_list(llm):
    out_json = '{"category": "PRICE", "confidence": 0.7, "competitorName": "Sephora", "compareBasis": "price"}'
    llm("model", client=FakeClient([out_json]))
    inp = _inp("Sephora가 더 싸요", competitor_names=["Ulta Beauty", "Amazon"])
    out, ai = run_task("classify_signal", inp, ClassifySignalOutput)
    assert ai.mode == "MODEL"
    assert out.competitor_name is None and out.compare_basis is None

    out_json = '{"category": "PRICE", "confidence": 0.7, "competitorName": "ulta beauty", "compareBasis": "price"}'
    llm("model", client=FakeClient([out_json]))
    out, _ = run_task("classify_signal", _inp("Ulta Beauty가 더 싸요", competitor_names=["Ulta Beauty"]), ClassifySignalOutput)
    assert out.competitor_name == "Ulta Beauty"


def test_confidence_is_clamped(llm):
    llm("model", client=FakeClient(['{"category": "SIZE", "confidence": 1.7, "competitorName": null, "compareBasis": null}']))
    out, _ = run_task("classify_signal", _inp(), ClassifySignalOutput)
    assert out.confidence == 1.0


def test_translate_model_and_rule(llm):
    inp = TranslateInput(text="Price is fine.", source_lang="en", target_lang="ko")
    llm("mock")
    out, ai = run_task("translate", inp, TranslateOutput)
    assert out.translated == "Price is fine." and ai.mode == "FALLBACK_RULE"

    fake = FakeClient(['{"translated": "   "}', '{"translated": "가격은 괜찮아요."}'])
    llm("model", client=fake)
    out, ai = run_task("translate", inp, TranslateOutput)
    assert ai.mode == "MODEL" and out.translated == "가격은 괜찮아요."
    assert len(fake.calls) == 2  # 빈 번역은 구조 오류로 보고 한 번 다시 요청


def test_ai_meta_serializes_camel_case(llm):
    llm("mock")
    _, ai = run_task("classify_signal", _inp(), ClassifySignalOutput)
    body = ai.model_dump(by_alias=True)
    assert set(body) == {"task", "mode", "model", "latencyMs", "traceId"}
    assert body["task"] == "classify_signal"


def test_default_client_matches_installed_sdk(llm, monkeypatch):
    """실제 호출 없이, 기본 클라이언트와 SDK의 구조화 출력 호출 모양만 확인한다."""
    import inspect

    import openai
    from openai.lib._parsing._completions import type_to_response_format_param

    from ai import client as ai_client
    from core.config import get_settings

    llm("auto", client=None)
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")  # 값이 비었는지만 본다. 요청은 보내지 않는다
    get_settings.cache_clear()
    sdk_client, error = ai_client._resolve_client(get_settings())
    assert error is None and isinstance(sdk_client, openai.OpenAI)
    assert sdk_client.max_retries == 0  # 재시도는 run_task가 센다
    params = inspect.signature(sdk_client.chat.completions.parse).parameters
    assert {"model", "messages", "response_format", "timeout"} <= set(params)
    params = inspect.signature(sdk_client.chat.completions.create).parameters
    assert {"model", "messages", "response_format", "timeout"} <= set(params)
    preview_client, error = ai_client._resolve_client(get_settings(), public_preview=True)
    assert error is None and preview_client.max_retries == 0
    assert preview_client._client.follow_redirects is False
    count_params = inspect.signature(preview_client.responses.input_tokens.count).parameters
    create_params = inspect.signature(preview_client.responses.create).parameters
    assert {"model", "input", "text", "timeout"} <= count_params.keys()
    assert {"model", "input", "text", "timeout", "max_output_tokens", "store"} <= create_params.keys()

    for output_model in (ClassifySignalOutput, TranslateOutput):
        fmt = type_to_response_format_param(output_model)
        assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    schema = type_to_response_format_param(ClassifySignalOutput)["json_schema"]["schema"]
    assert set(schema["properties"]) == {"category", "confidence", "competitorName", "compareBasis"}
    assert set(schema["required"]) == set(schema["properties"])
