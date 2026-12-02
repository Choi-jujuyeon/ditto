"""모델 호출 계층 테스트용 가짜 OpenAI 클라이언트와 설정 도우미. 실제 모델은 부르지 않는다.

가짜 클라이언트는 SDK처럼 `chat.completions.parse(response_format=모델)`이 받은 글을
그 모델로 검증한다. 그래서 구조가 틀린 글을 주면 SDK와 같이 ValidationError가 난다.
"""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace
from typing import Any

import httpx2
import openai
import pytest

from ai import client as ai_client
from ai import recorder
from core.config import get_settings

FAKE_MODEL = "fake-model-for-tests"
_REQ = httpx2.Request("POST", "https://api.invalid/v1/chat/completions")


def timeout_error() -> openai.APITimeoutError:
    return openai.APITimeoutError(request=_REQ)


def status_error(status: int, *, param: str | None = None, message: str = "error") -> openai.APIStatusError:
    response = httpx2.Response(status, request=_REQ)
    body = {"message": message, "param": param, "type": "invalid_request_error", "code": None}
    cls = {400: openai.BadRequestError, 429: openai.RateLimitError}.get(status)
    if cls is None:
        cls = openai.InternalServerError if status >= 500 else openai.APIStatusError
    return cls(message, response=response, body=body)


class Sleep:
    """이 단계에서 잠시 멈췄다가 답한다(동시 호출 수 확인용)."""

    def __init__(self, seconds: float, then: str) -> None:
        self.seconds = seconds
        self.then = then


class FakeCompletions:
    def __init__(self, script: list[Any] | None = None, *, default: Any = None) -> None:
        self.script = list(script or [])
        self.default = default
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self.active = 0
        self.max_active = 0

    def _next(self) -> Any:
        with self._lock:
            return self.script.pop(0) if self.script else self.default

    def _run(self, kind: str, kwargs: dict[str, Any]) -> str:
        with self._lock:
            self.calls.append({"kind": kind, **kwargs})
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            step = self._next()
            if isinstance(step, Sleep):
                time.sleep(step.seconds)
                step = step.then
            if isinstance(step, BaseException):
                raise step
            if step is None:
                raise AssertionError("가짜 클라이언트에 준비된 응답이 없습니다")
            return step
        finally:
            with self._lock:
                self.active -= 1

    def parse(self, *, model, messages, response_format, timeout=None, **kwargs):
        raw = self._run("parse", {"model": model, "messages": messages, "timeout": timeout, **kwargs})
        parsed = response_format.model_validate_json(raw)  # SDK와 같이 여기서 검증한다
        message = SimpleNamespace(content=raw, parsed=parsed, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])

    def create(self, *, model, messages, response_format=None, timeout=None, **kwargs):
        raw = self._run(
            "create",
            {"model": model, "messages": messages, "timeout": timeout, "response_format": response_format, **kwargs},
        )
        message = SimpleNamespace(content=raw, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])


class FakeClient:
    def __init__(self, script: list[Any] | None = None, *, default: Any = None) -> None:
        self.completions = FakeCompletions(script, default=default)
        self.chat = SimpleNamespace(completions=self.completions)

    @property
    def calls(self) -> list[dict[str, Any]]:
        return self.completions.calls


class Raises:
    """어떤 메서드를 불러도 예외를 던지는 클라이언트(T-29)."""

    def __init__(self, exc: BaseException) -> None:
        def boom(**_: Any):
            raise exc

        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=boom, create=boom))


@pytest.fixture
def llm(monkeypatch):
    """LLM 설정을 바꾸고 테스트가 끝나면 되돌린다. 키는 항상 비운다(실제 호출 방지)."""

    def configure(
        mode: str = "model",
        *,
        client: Any = None,
        model: str | None = FAKE_MODEL,
        concurrency: int | None = None,
        timeout: int | None = None,
    ) -> None:
        monkeypatch.setenv("LLM_MODE", mode)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        if model:
            monkeypatch.setenv("OPENAI_MODEL", model)
        else:
            monkeypatch.delenv("OPENAI_MODEL", raising=False)
        if concurrency is not None:
            monkeypatch.setenv("LLM_MAX_CONCURRENCY", str(concurrency))
        if timeout is not None:
            monkeypatch.setenv("LLM_TIMEOUT_SECONDS", str(timeout))
        get_settings.cache_clear()
        ai_client.set_openai_client(client)

    recorder.clear_memory()
    yield configure
    ai_client.set_openai_client(None)
    recorder.set_llm_call_sink(None)
    recorder.set_trace_sink(None)
    recorder.clear_memory()
    monkeypatch.undo()
    get_settings.cache_clear()
