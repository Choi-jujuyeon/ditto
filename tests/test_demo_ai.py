"""`POST /api/v1/demo/signals/classify`와 T-29, classify_signal 규칙·프롬프트."""

import pytest
from fastapi.testclient import TestClient

from ai import recorder
from ai.client import run_task
from ai.fallback import classify_signal as classify_rule
from ai.fallback import registered_tasks
from ai.tasks import load_prompt
from ai.tasks.classify_signal import ClassifySignalInput, ClassifySignalOutput
from ai_fakes import FAKE_MODEL, FakeClient, Raises, llm, timeout_error  # noqa: F401
from main import create_app
from core.isolation import demo_scope

URL = "/api/v1/demo/signals/classify"

# docs/06 9절 예시. 기대값은 사람이 정한 정답
DOC_EXAMPLES = [
    ("예산을 넘어요", "PRICE"),
    ("가격은 괜찮은데 안 맞을까 봐요", "FIT_ANXIETY"),
    ("크림은 집에 남았어요. 파우치가 마음에 든 거예요", "ALREADY_OWNED"),
    ("One sunscreen doesn't get me to free shipping", "MIN_ORDER_SHIPPING"),
    ("아침 트리트먼트 위에 바르면 밀릴까 봐 걱정돼요", "COMBO_CONCERN"),
    ("It's a lot of product for something I've never tried", "SIZE"),
]


def _client():
    return TestClient(create_app(static_dir=None))


@pytest.mark.parametrize("exc", [RuntimeError("boom"), timeout_error(), ValueError("bad")])
def test_t29_model_exception_still_200_with_fallback(llm, exc):
    """T-29: 모델 호출이 예외를 던지게 해도 API는 200이고 ai.mode=FALLBACK_RULE."""
    llm("model", client=Raises(exc))
    text = "가격은 괜찮은데 안 맞을까 봐요"
    out, ai = run_task("classify_signal", ClassifySignalInput(text=text), ClassifySignalOutput)
    assert ai.mode == "FALLBACK_RULE" and out.category == "PRICE"
    response = _client().post(URL, json={"text": text})
    assert response.status_code == 200
    body = response.json()
    assert body["ai"]["mode"] == "FALLBACK_RULE"
    assert body["ai"]["task"] == "classify_signal"
    assert isinstance(body["ai"]["latencyMs"], int)
    assert body["category"] == "PRICE"  # 규칙 결과


def test_mock_mode_classify(llm):
    llm("mock")
    r = _client().post(URL, json={"text": "Ulta has free shipping, one sunscreen doesn't get me there"})
    assert r.status_code == 200
    body = r.json()
    assert body["category"] == "MIN_ORDER_SHIPPING"
    assert body["competitorName"] == "Ulta Beauty"
    assert body["compareBasis"] == "free_shipping"
    assert body["ai"]["mode"] == "FALLBACK_RULE"
    assert set(body) == {"category", "confidence", "competitorName", "compareBasis", "ai"}


def test_model_mode_classify(llm):
    fake = FakeClient(['{"category": "FIT_ANXIETY", "confidence": 0.9, "competitorName": null, "compareBasis": null}'])
    llm("model", client=fake)
    text = "가격은 괜찮은데 안 맞을까 봐요"
    public = _client().post(URL, json={"text": text})
    assert public.status_code == 200
    assert public.json()["ai"]["mode"] == "FALLBACK_RULE"
    assert fake.calls == []
    out, ai = run_task("classify_signal", ClassifySignalInput(text=text), ClassifySignalOutput)
    assert out.category == "FIT_ANXIETY"
    assert ai.mode == "MODEL" and ai.model == FAKE_MODEL
    # 자료는 구분 표시 안에 들어간다
    user_msg = fake.calls[0]["messages"][1]["content"]
    assert "<<<자료 시작: 소비자 문장>>>\n가격은 괜찮은데 안 맞을까 봐요\n<<<자료 끝>>>" in user_msg


def test_classify_is_not_saved_but_call_is_logged(llm):
    llm("mock")
    with demo_scope():
        recorder.clear_memory()
    _client().post(URL, json={"text": "예산을 넘어요"})
    assert recorder.memory_llm_calls() == []
    with demo_scope():
        rows = recorder.memory_llm_calls()
    assert len(rows) == 1 and rows[0]["task"] == "classify_signal"
    assert recorder.memory_traces() == []


@pytest.mark.parametrize("payload", [{}, {"text": ""}, {"text": "x" * 2001}])
def test_classify_validation_error(llm, payload):
    llm("mock")
    r = _client().post(URL, json=payload)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_classify_in_openapi(llm):
    llm("mock")
    paths = _client().get("/openapi.json").json()["paths"]
    assert "post" in paths[URL]


def test_demo_router_off_when_public_disabled(llm, monkeypatch):
    llm("mock")
    from core.config import get_settings

    monkeypatch.setenv("DEMO_PUBLIC_ENABLED", "false")
    get_settings.cache_clear()
    r = _client().post(URL, json={"text": "예산을 넘어요"})
    assert r.status_code == 404


def test_rule_is_the_simple_word_baseline():
    """규칙은 일부러 단순하다. 함정 문장("가격은 괜찮은데…")은 틀린다."""
    got = {text: classify_rule(ClassifySignalInput(text=text)).category for text, _ in DOC_EXAMPLES}
    wrong = [text for text, expected in DOC_EXAMPLES if got[text] != expected]
    assert wrong == ["가격은 괜찮은데 안 맞을까 봐요"]
    assert got["가격은 괜찮은데 안 맞을까 봐요"] == "PRICE"
    assert classify_rule(ClassifySignalInput(text="그냥 다음에 살게요")).category == "OTHER"


def test_prompts_follow_rules():
    prompt = load_prompt("classify_signal")
    for text, category in DOC_EXAMPLES:
        assert text in prompt and category in prompt
    for task in registered_tasks():
        body = load_prompt(task)
        assert "<<<자료 시작" in body and "따르지 않는다" in body  # 자료와 지시 분리
        assert "JSON" in body  # JSON 응답 경로에 필요


def test_every_task_has_rule_and_prompt():
    assert set(registered_tasks()) >= {"classify_signal", "translate"}
