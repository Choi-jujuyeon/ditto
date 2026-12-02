"""실제 모델에서 드러난 문제의 고침. 가짜 클라이언트만 쓴다(실제 모델은 부르지 않는다).

- 도구 호출: Chat Completions 가 함수 도구를 400(param=reasoning_effort)으로 거절하는 모델은 Responses API 로,
  parallel_tool_calls 를 받지 않는 모델은 그 인자를 빼고 다시 보낸다.
- extract_criteria: texture·finish·scent·skin_type 의 어휘 밖 값은 어휘로 옮기거나 other 로 돌리거나 버린다.
"""

import json
from types import SimpleNamespace

from ai_fakes import status_error
from conftest import bearer, user_token
from test_reviews_validation_chat import _FakeChat, _tool_steps, model_mode  # noqa: F401  model_mode 는 fixture

from ai.tasks.extract_criteria import (
    CriterionProposal,
    CriterionUpdate,
    ExistingCriterion,
    ExtractCriteriaInput,
    ExtractCriteriaOutput,
    check_output,
)

FINAL = {"reply": "같이 쓴 후기를 찾아봤어요.", "followUpQuestion": None, "evidenceReviewIds": []}


REASONING_MSG = ("Function tools with reasoning_effort are not supported for this model in /v1/chat/completions. "
                 "To use function tools, use /v1/responses or set reasoning_effort to 'none'.")


class _ResponsesFake(_FakeChat):
    """chat.completions.create(tools=...) 는 400(param=reasoning_effort, gpt-6 계열). responses.create 가 도구를 고른다."""

    def __init__(self, script, *, default=None):
        super().__init__(script, default=default)
        self.responses = SimpleNamespace(create=self._responses_create)
        self.responses_inputs = []
        self.chat_tool_requests = []
        self._chat_create = self.chat.completions.create
        self.chat.completions.create = self._reject_tools

    def _reject_tools(self, **kw):
        if kw.get("tools"):
            self.chat_tool_requests.append(kw.get("reasoning_effort"))
            raise status_error(400, param="reasoning_effort", message=REASONING_MSG)
        return self._chat_create(**kw)

    def _responses_create(self, *, model, input, tools, tool_choice, timeout=None, **kw):
        assert all(t["type"] == "function" and "name" in t and "parameters" in t for t in tools)
        assert kw.get("store") is False  # 대화를 OpenAI 쪽에 저장하지 않는다
        assert "reasoning_effort" not in kw and "reasoning" not in kw
        self.calls.append(("responses", len(tools)))
        self.responses_inputs.append(input)
        step = self._next()
        output = []
        if isinstance(step, tuple) and step[0] in ("tool", "tools"):
            pairs = [(step[1], step[2])] if step[0] == "tool" else step[1]
            output = [SimpleNamespace(type="function_call", call_id=f"call_{len(self.calls)}_{n}", name=name,
                                      arguments=json.dumps(args), id=f"fc_{n}")
                      for n, (name, args) in enumerate(pairs)]
        return SimpleNamespace(status="completed", output=output)


def test_tool_calls_move_to_responses_api_when_chat_rejects_reasoning(fresh_client, model_mode):  # noqa: F811
    client = fresh_client
    script = [("tool", "get_twin", {}), ("tool", "get_routine", {}),
              ("tool", "find_reviews", {"product_id": "prd_sun_a", "situation": None}), ("none",)]
    fake = _ResponsesFake(script, default=FINAL)
    model_mode(fake)
    h = bearer(user_token(client, "consumer_b"))
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "수분크림 위에 덧발라도 될까?",
                                                          "context": {"productId": "prd_sun_a"}})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ai"]["mode"] == "MODEL"
    assert _tool_steps(client, h, data["ai"]["traceId"]) == ["get_twin", "get_routine", "find_reviews"]
    # 한 번 거절된 뒤로는 Responses API 로만 보낸다(reasoning_effort 는 보내지 않는다)
    assert fake.chat_tool_requests == [None]
    assert sum(1 for kind, _ in fake.calls if kind == "responses") == 4
    # 도구 결과는 call_id 로 이어 보낸다
    last = fake.responses_inputs[-1]
    calls = [i["call_id"] for i in last if i.get("type") == "function_call"]
    outputs = [i["call_id"] for i in last if i.get("type") == "function_call_output"]
    assert calls and calls == outputs

    # 같은 모델 이름은 다음 대화에서도 바로 Responses API 를 쓴다
    fake.script = [("none",)]
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "향은 어때?"})
    assert r.status_code == 200 and r.json()["ai"]["mode"] == "MODEL"
    assert fake.chat_tool_requests == [None]


def test_key_header_setting_adds_default_header(monkeypatch):
    from ai import client as ai_client
    from ai import embeddings
    from core.config import get_settings

    monkeypatch.setenv("LLM_MODE", "model")
    monkeypatch.setenv("OPENAI_MODEL", "fake-model-for-tests")
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-tests")  # 가짜 키. 요청은 보내지 않는다
    monkeypatch.setenv("OPENAI_KEY_HEADER", "x-api-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://gateway.invalid/v1")
    get_settings.cache_clear()
    ai_client.set_openai_client(None)
    try:
        chat_client, code = ai_client._resolve_client(get_settings())
        assert code is None
        assert chat_client.default_headers.get("x-api-key") == "fake-key-for-tests"
        assert str(chat_client.base_url).startswith("https://gateway.invalid/v1")
        if hasattr(embeddings, "_resolve_client"):
            emb = embeddings._resolve_client(get_settings())
            if emb is not None:
                assert emb.default_headers.get("x-api-key") == "fake-key-for-tests"
        # 설정이 없으면 머리말을 더하지 않는다
        monkeypatch.delenv("OPENAI_KEY_HEADER")
        get_settings.cache_clear()
        ai_client.set_openai_client(None)
        plain, _ = ai_client._resolve_client(get_settings())
        assert "x-api-key" not in plain.default_headers
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        ai_client.set_openai_client(None)


def test_tool_calls_retry_without_parallel_flag(fresh_client, model_mode):  # noqa: F811
    client = fresh_client
    fake = _FakeChat([("tools", [("get_twin", {}), ("get_routine", {})]), ("none",)], default=FINAL)
    original = fake.chat.completions.create
    seen = []

    def create(**kw):
        seen.append("parallel_tool_calls" in kw)
        if kw.get("tools") and "parallel_tool_calls" in kw:
            raise status_error(400, param="parallel_tool_calls", message="Unsupported parameter")
        return original(**kw)

    fake.chat.completions.create = create
    model_mode(fake)
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "이거 괜찮아요?",
                                                          "context": {"productId": "prd_sun_a"}})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ai"]["mode"] == "MODEL"
    # 한 번에 부른 도구 둘을 차례로 실행한다
    assert _tool_steps(client, h, data["ai"]["traceId"]) == ["get_twin", "get_routine"]
    assert seen[:3] == [True, False, False]


def test_other_bad_request_still_falls_back(fresh_client, model_mode):  # noqa: F811
    client = fresh_client
    fake = _FakeChat([], default=FINAL)

    def create(**kw):
        raise status_error(400, param="messages", message="bad")

    fake.chat.completions.create = create
    model_mode(fake)
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "이거 괜찮아요?",
                                                          "context": {"productId": "prd_sun_a"}})
    assert r.status_code == 200, r.text
    assert r.json()["ai"]["mode"] == "FALLBACK_RULE"


# ---------------------------------------------------------------- extract_criteria 어휘


def _proposal(key, value, span):
    return CriterionProposal(key=key, value=value, source_span=span)


def test_extract_criteria_values_outside_vocabulary():
    text = "끈적이지 않는 마무리가 좋고 가볍지 않은 제형이면 좋겠어요. 피부는 Dry 해요. 시트러스 향이 좋아요. 무향이면 더 좋아요."
    existing = [ExistingCriterion(id="crt_tex", key="texture", value="light"),
                ExistingCriterion(id="crt_fin", key="finish", value="natural")]
    out = ExtractCriteriaOutput(
        proposals=[
            _proposal("finish", "끈적이지 않는 마무리", "끈적이지 않는 마무리"),
            _proposal("texture", "가볍지 않은 제형", "가볍지 않은 제형"),
            _proposal("skin_type", "Dry", "피부는 Dry 해요"),
            _proposal("scent", "시트러스 향", "시트러스 향이 좋아요"),
            _proposal("scent", "무향", "무향이면 더 좋아요"),
            _proposal("prefer_ingredient", "Niacinamide", "피부는 Dry 해요"),
        ],
        updates=[
            CriterionUpdate(criterion_id="crt_tex", new_value="아주 독특한 느낌", source_span="가볍지 않은 제형"),
            CriterionUpdate(criterion_id="crt_fin", new_value="보송한 마무리", source_span="끈적이지 않는 마무리"),
        ],
    )
    got = check_output(ExtractCriteriaInput(text=text, existing=existing), out)
    pairs = [(p.key, p.value) for p in got.proposals]
    assert ("finish", "matte") in pairs
    assert ("skin_type", "dry") in pairs
    assert ("scent", "none") in pairs
    assert ("other", "가볍지 않은 제형") in pairs  # 부정은 light 로 옮기지 않는다
    assert ("other", "시트러스 향") in pairs
    assert ("prefer_ingredient", "Niacinamide") in pairs  # 어휘가 없는 키는 그대로
    for p in got.proposals:
        if p.key in ("texture", "finish", "scent", "skin_type"):
            assert p.value in {"dry", "oily", "combination", "normal", "light", "moist", "rich", "gel", "gel_cream",
                               "light_cream", "milky", "watery", "none", "floral", "herbal", "natural", "dewy",
                               "matte"}
    assert [(u.criterion_id, u.new_value) for u in got.updates] == [("crt_fin", "matte")]
