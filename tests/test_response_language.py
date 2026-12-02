"""Per-request language must not change facts or leak between shoppers."""

import asyncio

from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai.rules.launch import plan_launch_test
from ai.tasks import load_prompt
from ai.tasks.plan_launch_test import PlanLaunchTestInput, TrendOption
from core.errors import error_response
from core.language import LanguageMiddleware, copy_text, preferred_language, request_language


def test_accept_language_priority_and_fallback():
    assert preferred_language("de, ko;q=0.5, en-US;q=0.9") == "en"
    assert preferred_language("ko-KR,en;q=0.9") == "ko"
    assert preferred_language("en;q=0, ko;q=no, es") is None


def test_response_language_and_model_prompt_are_isolated_across_requests():
    app = FastAPI()
    app.add_middleware(LanguageMiddleware)

    @app.get("/api/messages")
    async def messages():
        await asyncio.sleep(0)
        return {"copy": copy_text("승인", "Approve"), "prompt": load_prompt("twin_chat"),
                "source_task": load_prompt("translate")}

    @app.get("/api/error")
    def error():
        return error_response(401)

    with TestClient(app) as client:
        default = client.get("/api/messages").json()
        en = client.get("/api/messages", headers={"Accept-Language": "en-US"})
        ko = client.get("/api/messages", headers={"Accept-Language": "ko"}).json()
        assert en.json()["copy"] == "Approve"
        assert "natural American English" in en.json()["prompt"]
        assert "natural Korean" in ko["prompt"] and ko["copy"] == "승인"
        assert "Accept-Language" in en.headers["vary"]
        assert en.json()["source_task"] == ko["source_task"] == default["source_task"]
        assert client.get("/api/messages").json() == default
        assert client.get("/api/error", headers={"Accept-Language": "en"}).json()["error"] == {
            "code": "UNAUTHENTICATED", "message": "Sign in to continue.", "details": {}}


def test_launch_plan_preserves_evidence_when_language_changes():
    option = TrendOption(trend_key="avoid_ingredient:Fragrance", key="avoid_ingredient", value="Fragrance", count=4)
    inp = PlanLaunchTestInput(concept_text="크림", has_ingredients=True, options=[option])
    ko = plan_launch_test(inp)
    token = request_language.set("en")
    try:
        en = plan_launch_test(inp)
    finally:
        request_language.reset(token)
    assert en.trend_keys == ko.trend_keys == [option.trend_key]
    assert en.note.startswith("Selected") and en.note != ko.note


def test_korean_message_can_request_an_english_reply(fresh_client):
    from conftest import bearer, user_token

    auth = bearer(user_token(fresh_client))
    body = {"message": "어떤 상품인지 알려 줘"}
    def ask(language):
        r = fresh_client.post("/api/v1/twin/chat", headers={**auth, "Accept-Language": language}, json=body)
        assert r.status_code == 200, r.text
        return r.json()
    assert ask("en")["followUpQuestion"] == "Which product are you curious about?"
    assert ask("ko")["followUpQuestion"] == "어떤 상품이 궁금해요?"


def test_twin_test_language_follows_header_before_account_locale(fresh_client, monkeypatch):
    """질문 없는 POST /twin/tests: Accept-Language 가 users.locale 보다 먼저다. 머리말이 없으면 locale 을 따른다."""
    from conftest import bearer, user_token
    from db.models import User
    from db.session import session_scope
    import services.twin_test as twin_test

    seen: list[str] = []
    original = twin_test.run_task

    def spy(task, inp, *args, **kwargs):
        if task == "twin_test":
            seen.append(inp.lang)
        return original(task, inp, *args, **kwargs)

    monkeypatch.setattr(twin_test, "run_task", spy)
    auth = bearer(user_token(fresh_client))
    body = {"kind": "PRODUCT", "productId": "prd_sun_a"}

    def lang_for(locale: str, header: str | None) -> str:
        with session_scope() as db:
            db.get(User, "usr_consumer_a").locale = locale
        headers = {**auth, **({"Accept-Language": header} if header else {})}
        r = fresh_client.post("/api/v1/twin/tests", headers=headers, json=body)
        assert r.status_code in (200, 201), r.text
        return seen[-1]

    assert lang_for("en", "ko") == "ko"
    assert lang_for("ko", "en") == "en"
    assert lang_for("en", None) == "en"
    assert lang_for("ko", None) == "ko"
