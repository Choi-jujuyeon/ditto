"""M10 대화 속도. 가짜 클라이언트만 쓴다(실제 모델은 부르지 않는다).

- 도구 요청에 최종 답의 구조를 함께 넘기고, 도구 없이 낸 글이 구조에 맞으면 그 글을 마지막 답으로 쓴다.
  맞지 않을 때만 call_structured 로 한 번 더 부른다. 형식을 400 으로 거절하면 물러선 방식으로 보내고 기억한다.
- 게이트웨이가 한 겹 감싼 400 에서도 받지 않는 인자를 알아보고 Responses API 로 넘어간다.
- 샘플 후기의 번역을 백그라운드에서 미리 채운다(빈 것만, mock 에서는 아무것도 부르지 않는다).
"""

import json
from types import SimpleNamespace

import openai
from ai_fakes import _REQ, FakeClient, llm, status_error  # noqa: F401  llm 은 fixture
from conftest import bearer, user_token
from test_real_model_fixes import REASONING_MSG, _ResponsesFake
from test_reviews_validation_chat import _FakeChat, _tool_steps, model_mode  # noqa: F401  model_mode 는 fixture

import httpx2

FINAL = {"reply": "구조화 답으로 받았어요.", "followUpQuestion": None, "evidenceReviewIds": []}
TEXT_FINAL = {"reply": "같이 쓴 후기를 찾아봤어요. 가격은 $12예요.", "followUpQuestion": "아침에 쓰세요?",
              "evidenceReviewIds": ["rev_not_in_results"]}
FIND = ("tool", "find_reviews", {"product_id": "prd_sun_a", "situation": None})


class _FinalFake(_FakeChat):
    """("text", 글) 단계는 도구 없이 그 글을 낸다. 도구 요청의 response_format 을 적어 둔다."""

    def __init__(self, script, *, default=None, reject=()):
        super().__init__(script, default=default)
        self.formats = []
        self.rejected = []
        self.system_notes = []
        self.reject = set(reject)
        self.chat.completions.create = self._create_with_text

    def _create_with_text(self, *, model, messages, tools=None, timeout=None, **kw):
        if tools:
            fmt = kw.get("response_format")
            self.formats.append(fmt["type"] if fmt else None)
            self.system_notes.append("## JSON 스키마" in messages[0]["content"])
            if fmt and fmt["type"] in self.reject:
                self.rejected.append(fmt["type"])
                raise status_error(400, param="response_format", message="Invalid schema for response_format")
        if self.script and isinstance(self.script[0], tuple) and self.script[0][0] == "text":
            self.calls.append(("create", len(tools or [])))
            text = self.script.pop(0)[1]
            msg = SimpleNamespace(content=text, tool_calls=None, refusal=None)
            return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")])
        return self._create(model=model, messages=messages, tools=tools, timeout=timeout, **kw)


def _chat(client, h, message="수분크림 위에 덧발라도 될까?"):
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": message, "context": {"productId": "prd_sun_a"}})
    assert r.status_code == 200, r.text
    return r.json()


def test_final_answer_from_tool_turn_saves_one_call(fresh_client, model_mode):  # noqa: F811
    fake = _FinalFake([FIND, ("text", json.dumps(TEXT_FINAL, ensure_ascii=False))], default=FINAL)
    model_mode(fake)
    h = bearer(user_token(fresh_client, "consumer_b"))
    data = _chat(fresh_client, h)
    assert data["ai"]["mode"] == "MODEL"
    # 도구 한 번 + 구조에 맞는 글 = 모델 호출 두 번(전에는 마지막 답을 받으려고 세 번)
    assert [kind for kind, _ in fake.calls] == ["create", "create"]
    assert fake.formats == ["json_schema", "json_schema"]
    assert _tool_steps(fresh_client, h, data["ai"]["traceId"]) == ["find_reviews"]
    # 검증 장치는 그대로 건다: 숫자·통화 문장은 버리고, find_reviews 에 없던 후기 ID 는 버린다
    assert data["reply"] == "같이 쓴 후기를 찾아봤어요."
    assert data["evidence"] == []
    assert data["followUpQuestion"] == "아침에 쓰세요?"


def test_strict_schema_sent_with_tools():
    from ai.client import _final_format
    from ai.tasks.twin_chat import TwinChatOutput

    chat = _final_format(TwinChatOutput, {}, api="chat")["response_format"]
    assert chat["type"] == "json_schema" and chat["json_schema"]["strict"] is True
    schema = chat["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"reply", "followUpQuestion", "evidenceReviewIds"}
    resp = _final_format(TwinChatOutput, {}, api="responses")["text"]["format"]
    assert resp["type"] == "json_schema" and resp["strict"] is True and resp["name"] == "TwinChatOutput"
    assert _final_format(TwinChatOutput, {"final_format": "json_object"}, api="responses") == \
        {"text": {"format": {"type": "json_object"}}}
    assert _final_format(TwinChatOutput, {"final_format": "none"}, api="chat") == {}
    assert _final_format(None, {}, api="chat") == {}  # 주지 않으면 지금과 같다


def test_text_not_matching_structure_takes_third_call(fresh_client, model_mode):  # noqa: F811
    fake = _FinalFake([FIND, ("text", "그냥 글로 답했어요.")], default=FINAL)
    model_mode(fake)
    h = bearer(user_token(fresh_client, "consumer_b"))
    data = _chat(fresh_client, h)
    assert data["ai"]["mode"] == "MODEL"
    assert [kind for kind, _ in fake.calls] == ["create", "create", "parse"]
    assert data["reply"] == FINAL["reply"]


def test_tool_limit_still_six_and_then_structured(fresh_client, model_mode):  # noqa: F811
    fake = _FinalFake([("tool", "get_twin", {})] * 8, default=FINAL)
    model_mode(fake)
    h = bearer(user_token(fresh_client))
    data = _chat(fresh_client, h, "이거 괜찮아요?")
    assert data["ai"]["mode"] == "MODEL"
    assert _tool_steps(fresh_client, h, data["ai"]["traceId"]) == ["get_twin"] * 6
    assert [kind for kind, _ in fake.calls] == ["create"] * 6 + ["parse"]


def test_rejected_strict_schema_steps_down_and_is_remembered(fresh_client, model_mode):  # noqa: F811
    text = json.dumps({"reply": "물러선 방식으로 받았어요.", "followUpQuestion": None, "evidenceReviewIds": []},
                      ensure_ascii=False)
    fake = _FinalFake([FIND, ("text", text)], default=FINAL, reject={"json_schema"})
    model_mode(fake)
    h = bearer(user_token(fresh_client, "consumer_b"))
    data = _chat(fresh_client, h)
    assert data["ai"]["mode"] == "MODEL" and data["reply"] == "물러선 방식으로 받았어요."
    assert fake.formats == ["json_schema", "json_object", "json_object"]
    assert fake.system_notes == [False, True, True]  # json_object 는 스키마를 시스템 메시지에 적는다
    # 다음 대화는 처음부터 물러선 방식으로 보낸다
    fake.script = [("text", text)]
    data = _chat(fresh_client, h, "향은 어때?")
    assert data["ai"]["mode"] == "MODEL"
    assert fake.rejected == ["json_schema"]
    assert fake.formats[-1] == "json_object"


def test_rejected_every_format_falls_back_to_plain_tools(fresh_client, model_mode):  # noqa: F811
    fake = _FinalFake([FIND, ("none",)], default=FINAL, reject={"json_schema", "json_object"})
    model_mode(fake)
    h = bearer(user_token(fresh_client, "consumer_b"))
    data = _chat(fresh_client, h)
    assert data["ai"]["mode"] == "MODEL" and data["reply"] == FINAL["reply"]
    assert fake.formats == ["json_schema", "json_object", None, None]
    assert [kind for kind, _ in fake.calls] == ["create", "create", "parse"]


# ---------------------------------------------------------------- 게이트웨이가 감싼 400


def _gateway_error(*, sdk_unwrapped: bool) -> openai.BadRequestError:
    inner = {"message": REASONING_MSG, "param": "reasoning_effort", "type": "invalid_request_error"}
    body = {"message": "[OpenAI 에러] Bad Request", "statusCode": 400, "error": {"error": inner}}
    if sdk_unwrapped:  # SDK 는 body.get("error") 를 exc.body 로 둔다
        body = body["error"]
    return openai.BadRequestError("[OpenAI 에러] Bad Request", response=httpx2.Response(400, request=_REQ),
                                  body=body)


def test_tool_request_fix_reads_wrapped_gateway_error():
    from ai.client import _tool_request_fix

    for unwrapped in (False, True):
        exc = _gateway_error(sdk_unwrapped=unwrapped)
        assert not exc.param  # SDK 의 param 은 비어 있다
        assert _tool_request_fix(exc, {}) == {"api": "responses"}


class _GatewayResponsesFake(_ResponsesFake):
    def __init__(self, script, *, default=None):
        super().__init__(script, default=default)
        self.text_formats = []
        responses_create = self._responses_create

        def create(**kw):
            self.text_formats.append((kw.get("text") or {}).get("format", {}).get("type"))
            return responses_create(**kw)

        self.responses = SimpleNamespace(create=create)

    def _reject_tools(self, **kw):
        if kw.get("tools"):
            self.chat_tool_requests.append(kw.get("reasoning_effort"))
            raise _gateway_error(sdk_unwrapped=True)
        return self._chat_create(**kw)


def test_wrapped_gateway_error_moves_tools_to_responses(fresh_client, model_mode):  # noqa: F811
    fake = _GatewayResponsesFake([FIND, ("none",)], default=FINAL)
    model_mode(fake)
    h = bearer(user_token(fresh_client, "consumer_b"))
    data = _chat(fresh_client, h)
    assert data["ai"]["mode"] == "MODEL"
    assert _tool_steps(fresh_client, h, data["ai"]["traceId"]) == ["find_reviews"]
    assert fake.chat_tool_requests == [None]
    assert fake.text_formats == ["json_schema", "json_schema"]  # Responses 에서도 최종 답 구조를 넘긴다


# ---------------------------------------------------------------- 샘플 후기 번역 미리 채우기


def _seed_reviews():
    from sqlalchemy import select

    from db.models import Review
    from db.session import session_scope

    with session_scope() as db:
        return {r.id: (r.lang, dict(r.text_translated or {}), r.source)
                for r in db.scalars(select(Review).where(Review.text_original.is_not(None)))}


def test_background_translation_fills_only_missing(fresh_client, llm):  # noqa: F811
    from db.models import Review
    from db.session import session_scope
    from services import review_translations as rt

    before = _seed_reviews()
    seed = {rid: lang for rid, (lang, _, source) in before.items() if source == "SEED"}
    en_ids = sorted(rid for rid, lang in seed.items() if lang == "en")
    ko_ids = sorted(rid for rid, lang in seed.items() if lang == "ko")
    assert en_ids and ko_ids and len(seed) == len(en_ids) + len(ko_ids)
    with session_scope() as db:
        db.get(Review, en_ids[0]).text_translated = {"ko": "이미 있던 번역"}

    fake = FakeClient(default='{"translated": "가짜 번역"}')
    llm("model", client=fake, concurrency=4)
    jobs = rt.pending_translations()
    # 대상 언어는 ko 와 en 고정: 영어 원문은 한국어로, 한국어 원문은 영어로. 이미 있는 것은 빠진다
    expected = {(rid, "ko") for rid in en_ids[1:]} | {(rid, "en") for rid in ko_ids}
    assert set(jobs) == expected and len(jobs) == len(seed) - 1

    filled = rt.fill_missing_translations()
    assert filled == len(seed) - 1 == len(fake.calls)
    assert fake.completions.max_active <= 2  # LLM_MAX_CONCURRENCY=4 의 절반씩
    after = _seed_reviews()
    assert after[en_ids[0]][1] == {"ko": "이미 있던 번역"}
    assert all(after[rid][1] == {"ko": "가짜 번역"} for rid in en_ids[1:])
    assert all(after[rid][1] == {"en": "가짜 번역"} for rid in ko_ids)
    assert all(after[rid][1] == before[rid][1] for rid in after if rid not in seed)  # 시드가 아닌 후기는 그대로

    # 다시 시작해도 이미 채운 것은 다시 하지 않는다
    assert rt.pending_translations() == []
    assert rt.fill_missing_translations() == 0
    assert len(fake.calls) == len(seed) - 1
    thread = rt.start_background_translations()
    assert thread is not None
    thread.join(timeout=10)
    assert len(fake.calls) == len(seed) - 1


def test_background_translation_skipped_in_mock_mode(fresh_client, llm):  # noqa: F811
    from services import review_translations as rt

    fake = FakeClient(default='{"translated": "가짜 번역"}')
    llm("mock", client=fake)
    assert rt.fill_missing_translations() == 0
    assert rt.start_background_translations() is None
    assert fake.calls == []


def test_background_translation_stops_when_model_fails(fresh_client, llm):  # noqa: F811
    from services import review_translations as rt

    fake = FakeClient(default=status_error(400, param="messages", message="bad"))
    llm("model", client=fake, concurrency=4)
    assert rt.fill_missing_translations() == 0
    assert len(fake.calls) <= 2  # 첫 묶음이 모두 실패하면 더 보내지 않는다
