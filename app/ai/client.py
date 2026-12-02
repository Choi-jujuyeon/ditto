"""모델 호출 계층. 기준: docs/06-AI-에이전트-명세서.md 2절, docs/02 5절과 10절.

    out, ai = run_task("classify_signal", ClassifySignalInput(text=...), ClassifySignalOutput)

- LLM_MODE: mock이면 처음부터 규칙 함수. auto는 키(또는 주입한 클라이언트)가 있으면 모델.
  model은 모델을 쓰되, 키도 클라이언트도 없으면 규칙으로 내려간다.
- 모델 이름은 OPENAI_MODEL에서만 읽는다. 비어 있으면 규칙으로 내려간다.
- 호출 한 번의 시간 제한은 LLM_TIMEOUT_SECONDS. 429와 5xx는 한 번만 다시 보낸다.
- 출력 구조가 맞지 않으면 오류 내용을 붙여 한 번 다시 요청한다.
- 그래도 실패하면 같은 이름의 규칙 함수 결과와 mode=FALLBACK_RULE. 예외를 올리지 않는다.
- 동시 호출은 LLM_MAX_CONCURRENCY까지(세마포어).
- 호출마다 recorder로 llm_calls 한 줄. 프롬프트와 응답 원문은 남기지 않는다.

구조화 출력: Chat Completions의 `client.chat.completions.parse(response_format=<Pydantic 모델>)`.
SDK가 모델을 strict JSON 스키마로 바꿔 보내고, 받은 글을 같은 모델로 검증한다.
모델이 그 기능을 받지 않으면(400, response_format) `chat.completions.create(response_format={"type": "json_object"})`로
JSON을 받아 Pydantic으로 검증하는 경로로 내려가고, 그 모델 이름은 이후에도 그 경로를 쓴다.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import typing
from datetime import datetime, timezone
from typing import Any, Literal, Protocol, TypeVar

import openai
from openai.lib._pydantic import to_strict_json_schema  # parse()·pydantic_function_tool 이 쓰는 엄격한 스키마 변환
from pydantic import BaseModel, ValidationError

from ai import fallback, recorder
from ai.tasks import get_task_module
from ai.trace import Trace, summarize
from core.config import Settings, get_settings, openai_client_options
from core.isolation import in_demo_scope
from schemas.common import AiMeta  # noqa: F401  응답의 ai 필드. 예전처럼 ai.client 에서도 import 할 수 있다

logger = logging.getLogger("ai.client")

T = TypeVar("T", bound=BaseModel)
AiModeValue = Literal["MODEL", "FALLBACK_RULE"]


class ChatClient(Protocol):
    """주입할 클라이언트가 갖출 것. openai.OpenAI가 그대로 맞는다. 테스트는 가짜를 넣는다."""

    chat: Any
    responses: Any


# ---------------------------------------------------------------- 오류 코드 (llm_calls.error_code)

MOCK_MODE = "MOCK_MODE"
NO_API_KEY = "NO_API_KEY"
NO_MODEL = "NO_MODEL"
TIMEOUT = "TIMEOUT"
CONNECTION = "CONNECTION"
RATE_LIMITED = "RATE_LIMITED"
SERVER_ERROR = "SERVER_ERROR"
BAD_REQUEST = "BAD_REQUEST"
AUTH = "AUTH"
API_ERROR = "API_ERROR"
INVALID_OUTPUT = "INVALID_OUTPUT"
INCOMPLETE = "INCOMPLETE"
REFUSAL = "REFUSAL"
UNEXPECTED = "UNEXPECTED"


class _ModelFailure(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _InvalidOutput(Exception):
    """구조가 맞지 않음. 모델에게 다시 보낼 짧은 설명을 담는다(원문은 담지 않는다)."""

    def __init__(self, hint: str) -> None:
        super().__init__(hint)
        self.hint = hint


# ---------------------------------------------------------------- 클라이언트와 세마포어

_client_lock = threading.Lock()
_injected_client: ChatClient | None = None
_default_clients: dict[bool, ChatClient] = {}
_json_mode_models: set[str] = set()  # 구조화 출력을 받지 않는 모델 이름
# 도구 호출 요청을 모델마다 고친 내용(400 의 param 을 보고 한 번 고친다). 그 모델 이름은 이후에도 고친 요청을 쓴다.
_tool_request_fixes: dict[str, dict[str, Any]] = {}

_sem_lock = threading.Lock()
_semaphore: tuple[int, threading.BoundedSemaphore] | None = None


def set_openai_client(client: ChatClient | None) -> None:
    """모델 클라이언트를 바꾼다. None이면 환경 변수로 만드는 기본 클라이언트로 돌아간다."""
    global _injected_client
    with _client_lock:
        _injected_client = client
        _default_clients.clear()
        _json_mode_models.clear()
        _tool_request_fixes.clear()


def _resolve_client(settings: Settings, *, public_preview: bool = False) -> tuple[ChatClient | None, str | None]:
    """(클라이언트, 못 쓸 때의 오류 코드)."""
    if (in_demo_scope() and not public_preview) or settings.llm_mode == "mock":
        return None, MOCK_MODE
    with _client_lock:
        if _injected_client is not None:
            return _injected_client, None
        if not settings.openai_api_key:  # 값이 비었는지만 본다
            return None, NO_API_KEY
        if public_preview not in _default_clients:
            # 재시도는 여기서 직접 센다(429·5xx 한 번). SDK의 자체 재시도는 끈다.
            options = openai_client_options(settings)
            if public_preview:
                # A redirect would send an extra request outside the reservation.
                options["http_client"] = openai.DefaultHttpxClient(follow_redirects=False)
            _default_clients[public_preview] = openai.OpenAI(
                api_key=settings.openai_api_key,
                **options,
                max_retries=0,
                timeout=float(settings.llm_timeout_seconds),
            )
        return _default_clients[public_preview], None


def _get_semaphore(limit: int) -> threading.BoundedSemaphore:
    global _semaphore
    limit = max(1, int(limit))
    with _sem_lock:
        if _semaphore is None or _semaphore[0] != limit:
            _semaphore = (limit, threading.BoundedSemaphore(limit))
        return _semaphore[1]


# ---------------------------------------------------------------- 요청 한 번


def _validation_hint(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors(include_url=False, include_input=False)[:5]:
        loc = ".".join(str(p) for p in err.get("loc", ())) or "(전체)"
        parts.append(f"{loc}: {err.get('msg', '')}")
    return "; ".join(parts) or "구조가 맞지 않습니다"


def _json_mode_messages(messages: list[dict[str, str]], output_model: type[BaseModel]) -> list[dict[str, str]]:
    schema = json.dumps(output_model.model_json_schema(by_alias=True), ensure_ascii=False)
    note = (
        "\n\n## JSON 스키마\n출력은 아래 JSON 스키마를 따르는 JSON 객체 하나로만 답한다. 다른 글을 붙이지 않는다.\n"
        + schema
    )
    out = [dict(m) for m in messages]
    if out and out[0].get("role") == "system":
        out[0]["content"] = out[0]["content"] + note
    else:
        out.insert(0, {"role": "system", "content": note.strip()})
    return out


def _request_structured(client: ChatClient, model: str, messages, output_model: type[T], timeout: float) -> T:
    try:
        completion = client.chat.completions.parse(
            model=model,
            messages=messages,
            response_format=output_model,
            timeout=timeout,
        )
    except ValidationError as exc:  # SDK가 받은 글을 output_model로 검증하다 실패
        raise _InvalidOutput(_validation_hint(exc)) from None
    message = completion.choices[0].message
    if getattr(message, "refusal", None):
        raise _ModelFailure(REFUSAL)
    parsed = getattr(message, "parsed", None)
    if parsed is None:
        raise _InvalidOutput("응답이 비어 있습니다")
    if not isinstance(parsed, output_model):
        try:
            parsed = output_model.model_validate(parsed)
        except ValidationError as exc:
            raise _InvalidOutput(_validation_hint(exc)) from None
    return parsed


def _request_json(client: ChatClient, model: str, messages, output_model: type[T], timeout: float) -> T:
    completion = client.chat.completions.create(
        model=model,
        messages=_json_mode_messages(messages, output_model),
        response_format={"type": "json_object"},
        timeout=timeout,
    )
    choice = completion.choices[0]
    if getattr(choice, "finish_reason", None) == "length":
        raise _ModelFailure(INCOMPLETE)
    message = choice.message
    if getattr(message, "refusal", None):
        raise _ModelFailure(REFUSAL)
    content = getattr(message, "content", None)
    if not content:
        raise _InvalidOutput("응답이 비어 있습니다")
    try:
        return output_model.model_validate_json(content)
    except ValidationError as exc:
        raise _InvalidOutput(_validation_hint(exc)) from None


def _error_fields(exc: openai.APIStatusError) -> tuple[dict[str, str | None], str]:
    """400 의 (param·code·type, 판정용 메시지 글(소문자)).

    OpenAI 호환 게이트웨이는 오류를 한 겹 더 감싸 돌려준다
    (`{"message": "[OpenAI 에러] ...", "statusCode": 400, "error": {"error": {"message": ..., "param": ...}}}`).
    그러면 SDK 의 exc.param 이 비므로 exc.body 의 안쪽(`error`, `error.error`)도 본다.
    메시지 글은 판정에만 쓰고 기록하지 않는다.
    """
    fields: dict[str, str | None] = {k: getattr(exc, k, None) for k in ("param", "code", "type")}
    messages = [str(getattr(exc, "message", "") or "")]
    layer = getattr(exc, "body", None)
    for _ in range(3):  # body, body.error, body.error.error
        if not isinstance(layer, dict):
            break
        for key in fields:
            value = layer.get(key)
            if not fields[key] and isinstance(value, (str, int)) and not isinstance(value, bool):
                fields[key] = str(value)
        if isinstance(layer.get("message"), str):
            messages.append(layer["message"])
        layer = layer.get("error")
    return fields, " ".join(messages).lower()


def _log_bad_request(where: str, exc: openai.BadRequestError) -> None:
    """400 의 param, code, type, HTTP 상태만 남긴다. 메시지 글은 요청 내용을 되풀이할 수 있어 남기지 않는다."""
    fields, _ = _error_fields(exc)
    logger.warning(
        "llm bad request",
        extra={"where": where, "status": getattr(exc, "status_code", None), **fields},
    )


def _format_rejected(param: str, message: str) -> bool:
    if param.startswith("response_format") or param.startswith("text.format") or param == "text":
        return True
    return any(word in message for word in ("response_format", "json_schema", "json_object", "structured output",
                                             "text.format"))


def _is_unsupported_format(exc: openai.BadRequestError) -> bool:
    """400 중에서 구조화 출력(response_format)을 받지 않는다는 오류인지. 메시지는 기록하지 않는다."""
    fields, message = _error_fields(exc)
    return _format_rejected((fields["param"] or "").lower(), message)


def _call_model(
    client: ChatClient,
    model: str,
    messages: list[dict[str, str]],
    output_model: type[T],
    timeout: float,
) -> T:
    messages = list(messages)
    transport_retry_left = 1  # 429, 5xx
    structure_retry_left = 1  # 구조가 틀린 응답
    while True:
        json_mode = model in _json_mode_models
        try:
            if json_mode:
                return _request_json(client, model, messages, output_model, timeout)
            return _request_structured(client, model, messages, output_model, timeout)
        except _InvalidOutput as exc:
            if structure_retry_left <= 0:
                raise _ModelFailure(INVALID_OUTPUT) from None
            structure_retry_left -= 1
            messages = messages + [
                {
                    "role": "user",
                    "content": (
                        "직전 응답이 출력 구조와 맞지 않았습니다. 고칠 점: "
                        f"{exc.hint}. 같은 자료로 구조에 맞는 JSON 객체 하나만 다시 답해 주세요."
                    ),
                }
            ]
        except openai.APITimeoutError:
            raise _ModelFailure(TIMEOUT) from None
        except openai.APIConnectionError:
            raise _ModelFailure(CONNECTION) from None
        except openai.RateLimitError:
            if transport_retry_left <= 0:
                raise _ModelFailure(RATE_LIMITED) from None
            transport_retry_left -= 1
        except openai.BadRequestError as exc:
            _log_bad_request("structured", exc)
            if not json_mode and _is_unsupported_format(exc):
                with _client_lock:
                    _json_mode_models.add(model)
                continue
            raise _ModelFailure(BAD_REQUEST) from None
        except (openai.AuthenticationError, openai.PermissionDeniedError):
            raise _ModelFailure(AUTH) from None
        except openai.APIStatusError as exc:
            if getattr(exc, "status_code", 0) >= 500:
                if transport_retry_left <= 0:
                    raise _ModelFailure(SERVER_ERROR) from None
                transport_retry_left -= 1
                continue
            raise _ModelFailure(API_ERROR) from None
        except (openai.LengthFinishReasonError, openai.ContentFilterFinishReasonError):
            raise _ModelFailure(INCOMPLETE) from None
        except TimeoutError:
            raise _ModelFailure(TIMEOUT) from None


# ---------------------------------------------------------------- run_task

_PUBLIC_TOKEN_CAP = {"classify_signal": 4096, "plan_mission": 8192}


def _call_public_preview(client: ChatClient, task: str, model: str, messages,
                         output_model: type[T], settings: Settings) -> T:
    from ai.public_budget import reserve

    # Commit before any network traffic. Failures, timeouts and restarts retain the
    # reservation. The SDK client disables retries; this path makes no format retry.
    reserved = reserve(settings, _PUBLIC_TOKEN_CAP[task])
    if not reserved:
        raise _ModelFailure("PUBLIC_BUDGET")
    request = {"model": model, "input": messages, "timeout": float(settings.llm_timeout_seconds),
               **_final_format(output_model, {}, api="responses")}
    input_tokens = client.responses.input_tokens.count(**request).input_tokens
    if type(input_tokens) is not int or input_tokens < 1 or reserved - input_tokens < 16:
        raise _ModelFailure("PUBLIC_BUDGET")
    response = client.responses.create(**request, max_output_tokens=reserved - input_tokens, store=False)
    if response.status != "completed":
        raise _ModelFailure(INCOMPLETE)
    return output_model.model_validate_json(response.output_text)


def run_task(
    task: str,
    input: BaseModel,
    output_model: type[T],
    *,
    trace: Trace | None = None,
    public_preview: bool = False,
) -> tuple[T, AiMeta]:
    """작업 하나를 모델로 돌리고, 안 되면 같은 이름의 규칙 함수로 돌린다. 예외를 올리지 않는다."""
    settings = get_settings()
    started = time.perf_counter()
    module = get_task_module(task)
    rule_fn = fallback.get_rule(task)  # 규칙 함수가 없는 작업은 프로그램 오류다

    result: T | None = None
    mode: AiModeValue = "FALLBACK_RULE"
    error_code: str | None = None
    model_name = settings.openai_model
    # 작업 모듈이 MODEL_SETTING(설정 이름)을 두고 그 값이 있으면 이 작업만 그 모델을 쓴다(read_product_photo)
    override = getattr(module, "MODEL_SETTING", None)
    if override and getattr(settings, override, None):
        model_name = getattr(settings, override)

    if public_preview and (task not in _PUBLIC_TOKEN_CAP or not settings.demo_public_enabled
                           or settings.demo_ai_daily_calls <= 0 or settings.demo_ai_daily_tokens <= 0):
        client, error_code = None, "PUBLIC_BUDGET"
    else:
        client, error_code = _resolve_client(settings, public_preview=public_preview)
    if client is not None and not model_name:
        error_code = NO_MODEL
        client = None

    if client is not None:
        try:
            messages = module.build_messages(input)
            with _get_semaphore(settings.llm_max_concurrency):
                if public_preview:
                    out = _call_public_preview(client, task, model_name, messages, output_model, settings)
                else:
                    out = _call_model(client, model_name, messages, output_model, float(settings.llm_timeout_seconds))
            check = getattr(module, "check_output", None)
            result = check(input, out, trace) if check else out
            mode = "MODEL"
        except _ModelFailure as exc:
            error_code = exc.code
        except Exception as exc:  # 어떤 실패든 화면까지 올리지 않는다
            logger.warning("llm_call unexpected error: task=%s error=%s", task, type(exc).__name__)
            error_code = UNEXPECTED

    if result is None:
        result = rule_fn(input)  # type: ignore[assignment]

    latency_ms = int((time.perf_counter() - started) * 1000)
    ok = mode == "MODEL"
    recorder.record_llm_call(
        {
            "id": recorder.new_id("llm"),
            "task": task,
            "mode": mode,
            "model": model_name if error_code not in (MOCK_MODE, NO_API_KEY, NO_MODEL) else None,
            "latency_ms": latency_ms,
            "ok": ok,
            "error_code": None if ok else error_code,
            "created_at": datetime.now(timezone.utc),
        }
    )
    # 표준 출력에는 작업 이름, 걸린 시간, 성공 여부만(docs/02 10절)
    logger.info("llm_call", extra={"task": task, "latency_ms": latency_ms, "ok": ok})

    if trace is not None:
        out_summary = f"mode={mode}"
        if not ok and error_code:
            out_summary += f", error={error_code}"
        detail = summarize(result, show=_enum_fields(output_model))
        if detail:
            out_summary += f"; {detail}"
        trace.add_step(
            "model",
            task,
            input_summary=summarize(input, show=_enum_fields(type(input))),
            output_summary=out_summary,
            ms=latency_ms,
            ok=ok,
        )

    meta = AiMeta(
        task=task,
        mode=mode,
        model=model_name if ok else None,
        latency_ms=latency_ms,
        trace_id=trace.id if trace is not None else None,
    )
    return result, meta  # type: ignore[return-value]


def _enum_fields(model: type[BaseModel]) -> tuple[str, ...]:
    """값을 그대로 보여도 되는 필드(Literal, bool, 수). 글은 글자 수로만 요약한다."""

    names = []
    for name, field in model.model_fields.items():
        annotation = field.annotation
        args = typing.get_args(annotation)
        if typing.get_origin(annotation) is Literal or any(typing.get_origin(a) is Literal for a in args):
            names.append(name)
    return tuple(names)


# ---------------------------------------------------------------- 도구 호출 (Twin 에이전트, docs/06 5절)
#
# Chat Completions 의 함수 호출: `chat.completions.create(tools=[{"type": "function", "function": {...}}],
# tool_choice="auto", parallel_tool_calls=False)`. 응답 message.tool_calls[i] 는 {id, function: {name, arguments}}.
# 도구 결과는 {"role": "tool", "tool_call_id": id, "content": "<JSON>"} 로 이어 보낸다.
# Chat Completions 가 함수 도구를 400(param=reasoning_effort)으로 거절하는 모델은 같은 대화와 도구를
# Responses API(`responses.create(input=..., tools=..., store=False)`)로 보낸다. parallel_tool_calls 를 받지 않으면
# 빼고 다시 보낸다. 고친 방식은 모델 이름마다 기억한다(_tool_request_fixes).
# call_with_tools(final_schema=...) 는 최종 답의 구조를 함께 넘긴다. 도구 없이 낸 글이 그 구조에 맞으면 그것이 마지막 답이다.
# 맞지 않을 때만 `call_structured`(위의 _call_model: 구조화 출력, 안 되면 JSON 응답)로 한 번 더 받는다.
# 실패하면 ModelUnavailable(code). 부른 쪽이 규칙 대체로 내려간다. run_task 의 동작은 바꾸지 않는다.


class ModelUnavailable(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: str


class ToolTurn(BaseModel):
    content: str | None = None
    tool_calls: list[ToolCall] = []

    def assistant_message(self) -> dict[str, Any]:
        """다음 요청에 이어 붙일 assistant 메시지."""
        msg: dict[str, Any] = {"role": "assistant", "content": self.content or ""}
        if self.tool_calls:
            msg["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in self.tool_calls
            ]
        return msg


def model_ready() -> tuple[str | None, str | None]:
    """(모델 이름, 못 쓸 때의 오류 코드). 오류 코드가 None 이면 모델을 쓸 수 있다."""
    settings = get_settings()
    client, code = _resolve_client(settings)
    if client is not None and not settings.openai_model:
        return None, NO_MODEL
    return (settings.openai_model if client is not None else None), code


def _settings_client() -> tuple[Settings, ChatClient]:
    settings = get_settings()
    client, code = _resolve_client(settings)
    if client is None:
        raise ModelUnavailable(code or UNEXPECTED)
    if not settings.openai_model:
        raise ModelUnavailable(NO_MODEL)
    return settings, client


def _tool_request_fix(exc: openai.BadRequestError, current: dict[str, Any], *,
                      with_final: bool = False) -> dict[str, Any] | None:
    """400 이 받지 않는 인자 때문이면 고친 요청 방식(현재 것과 합친 것)을, 아니면 None.

    - reasoning_effort: 6 계열 추론 모델은 Chat Completions 에서 함수 도구를 받지 않는다
      ("Function tools with reasoning_effort are not supported ... use /v1/responses or set reasoning_effort
      to 'none'"). 'none' 도 받지 않으므로(code=unsupported_value, low·medium·high·xhigh 만 받음) 같은 대화와
      도구를 Responses API 로 보낸다. reasoning_effort 는 보내지 않는다(gpt-4.1 등은 이 인자를 거절한다).
    - parallel_tool_calls: 이 인자를 받지 않는 모델이 있다. 빼고 다시 보낸다(여러 도구를 한 번에 부르면
      twin_agent 가 차례로 실행하고 모두 6번 제한에 센다).
    - 최종 답 구조(final_format, `final_schema` 를 준 요청만): 엄격한 JSON 스키마를 받지 않으면 json_object 로,
      그것도 받지 않으면 형식 없이(지금까지의 방식) 보낸다.
    같은 고침은 한 번만 한다. 메시지 글은 판정에만 쓰고 기록하지 않는다. 게이트웨이가 감싼 오류는 안쪽도 본다.
    """
    fields, message = _error_fields(exc)
    param = (fields["param"] or "").lower()
    if current.get("api") != "responses" and (
            param.startswith("reasoning") or "/v1/responses" in message):
        return {**current, "api": "responses"}
    if current.get("parallel_flag", True) and (
            param == "parallel_tool_calls" or (not param and "parallel_tool_calls" in message)):
        return {**current, "parallel_flag": False}
    if with_final and _format_rejected(param, message):
        level = current.get("final_format", FINAL_FORMATS[0])
        if level in FINAL_FORMATS[:-1]:
            return {**current, "final_format": FINAL_FORMATS[FINAL_FORMATS.index(level) + 1]}
    return None


# 도구 요청에 함께 넘기는 최종 답 형식. 앞에서부터 쓰고, 받지 않으면 다음 것으로 물러선다(모델마다 기억).
FINAL_FORMATS = ("json_schema", "json_object", "none")


def _final_format(final_schema: type[BaseModel] | None, fix: dict[str, Any], *, api: str) -> dict[str, Any]:
    """도구 요청에 붙일 인자. Chat: response_format, Responses: text.format. 형식이 없으면 빈 dict."""
    if final_schema is None:
        return {}
    level = fix.get("final_format", FINAL_FORMATS[0])
    if level == "json_schema":
        name, schema = final_schema.__name__, to_strict_json_schema(final_schema)
        if api == "responses":
            return {"text": {"format": {"type": "json_schema", "name": name, "schema": schema, "strict": True}}}
        return {"response_format": {"type": "json_schema",
                                    "json_schema": {"name": name, "schema": schema, "strict": True}}}
    if level == "json_object":
        return {"text": {"format": {"type": "json_object"}}} if api == "responses" \
            else {"response_format": {"type": "json_object"}}
    return {}


def _responses_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chat Completions 의 도구 정의({type, function: {...}})를 Responses API 형식({type, name, ...})으로."""
    out = []
    for t in tools:
        fn = t.get("function", t)
        item: dict[str, Any] = {"type": "function", "name": fn["name"], "parameters": fn.get("parameters", {}),
                                "strict": bool(fn.get("strict", False))}
        if fn.get("description"):
            item["description"] = fn["description"]
        out.append(item)
    return out


def _responses_input(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chat 형식 메시지를 Responses API 입력 항목으로. 도구 호출과 결과는 call_id 로 잇는다."""
    items: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "tool":
            items.append({"type": "function_call_output", "call_id": m["tool_call_id"], "output": m.get("content") or ""})
            continue
        if m.get("content"):
            items.append({"role": role, "content": m["content"]})
        for c in m.get("tool_calls") or []:
            fn = c.get("function", {})
            items.append({"type": "function_call", "call_id": c["id"], "name": fn.get("name", ""),
                          "arguments": fn.get("arguments") or "{}"})
    return items


def _tools_via_responses(client: ChatClient, model: str, messages, tools, timeout: float,
                         parallel_flag: bool, extra: dict[str, Any] | None = None) -> ToolTurn:
    kwargs: dict[str, Any] = {"parallel_tool_calls": False} if parallel_flag else {}
    kwargs.update(extra or {})
    response = client.responses.create(  # type: ignore[attr-defined]
        model=model, input=_responses_input(messages), tools=_responses_tools(tools), tool_choice="auto",
        store=False, timeout=timeout, **kwargs,
    )
    if getattr(response, "status", None) == "incomplete":
        raise ModelUnavailable(INCOMPLETE)
    calls: list[ToolCall] = []
    texts: list[str] = []
    for item in getattr(response, "output", None) or []:
        kind = getattr(item, "type", None)
        if kind == "function_call":
            calls.append(ToolCall(id=str(item.call_id), name=str(item.name), arguments=str(item.arguments or "{}")))
        elif kind == "message":
            for part in getattr(item, "content", None) or []:
                if getattr(part, "type", None) == "refusal":
                    raise ModelUnavailable(REFUSAL)
                if getattr(part, "type", None) == "output_text":
                    texts.append(str(part.text or ""))
    return ToolTurn(content="".join(texts) or None, tool_calls=calls)


def _tools_via_chat(client: ChatClient, model: str, messages, tools, timeout: float,
                    parallel_flag: bool, extra: dict[str, Any] | None = None) -> ToolTurn:
    kwargs: dict[str, Any] = {"parallel_tool_calls": False} if parallel_flag else {}
    kwargs.update(extra or {})
    completion = client.chat.completions.create(
        model=model, messages=messages, tools=tools, tool_choice="auto", timeout=timeout, **kwargs,
    )
    choice = completion.choices[0]
    if getattr(choice, "finish_reason", None) == "length":
        raise ModelUnavailable(INCOMPLETE)
    message = choice.message
    if getattr(message, "refusal", None):
        raise ModelUnavailable(REFUSAL)
    calls = []
    for c in getattr(message, "tool_calls", None) or []:
        fn = getattr(c, "function", None)
        if fn is None:
            continue
        calls.append(ToolCall(id=str(c.id), name=str(fn.name), arguments=str(fn.arguments or "{}")))
    return ToolTurn(content=getattr(message, "content", None), tool_calls=calls)


def call_with_tools(messages: list[dict[str, Any]], tools: list[dict[str, Any]], *,
                    final_schema: type[BaseModel] | None = None) -> ToolTurn:
    """도구를 고를 수 있는 요청 한 번. 429·5xx 는 한 번 다시 보낸다. 받지 않는 인자의 400 은 고쳐서 다시 보낸다.

    final_schema(Pydantic 모델)를 주면 최종 답의 구조를 함께 넘긴다(Chat: response_format 의 엄격한 JSON 스키마,
    Responses: text.format). 모델이 도구를 더 부르지 않고 글을 내면 그 글이 이 구조의 JSON 이다(검증은 부른 쪽).
    엄격한 스키마를 400 으로 거절하면 json_object(스키마는 시스템 메시지에 적는다), 그것도 거절하면 형식 없이 보낸다.
    주지 않으면 지금까지와 똑같이 보낸다.
    """
    settings, client = _settings_client()
    model = settings.openai_model
    timeout = float(settings.llm_timeout_seconds)
    retry_left = 1
    # 받지 않는 인자의 400: Responses API 로 바꾸기, parallel_tool_calls 빼기(각 한 번), 최종 답 형식 물러서기(두 번)
    resend_left = 2 + (len(FINAL_FORMATS) - 1 if final_schema is not None else 0)
    while True:
        with _client_lock:
            fix = dict(_tool_request_fixes.get(model, {}))
        parallel_flag = bool(fix.get("parallel_flag", True))
        api = "responses" if fix.get("api") == "responses" else "chat"
        extra = _final_format(final_schema, fix, api=api)
        sent = messages
        if final_schema is not None and fix.get("final_format") == "json_object":
            sent = _json_mode_messages(messages, final_schema)  # json_object 는 필드를 모르므로 스키마를 적는다
        try:
            with _get_semaphore(settings.llm_max_concurrency):
                if api == "responses":
                    return _tools_via_responses(client, model, sent, tools, timeout, parallel_flag, extra)
                return _tools_via_chat(client, model, sent, tools, timeout, parallel_flag, extra)
        except ModelUnavailable:
            raise
        except openai.APITimeoutError:
            raise ModelUnavailable(TIMEOUT) from None
        except openai.APIConnectionError:
            raise ModelUnavailable(CONNECTION) from None
        except openai.RateLimitError:
            if retry_left <= 0:
                raise ModelUnavailable(RATE_LIMITED) from None
            retry_left -= 1
        except openai.BadRequestError as exc:
            _log_bad_request("tools", exc)
            fixed = _tool_request_fix(exc, fix, with_final=final_schema is not None)
            if fixed is None or resend_left <= 0:
                raise ModelUnavailable(BAD_REQUEST) from None
            resend_left -= 1
            with _client_lock:
                _tool_request_fixes[model] = fixed
        except (openai.AuthenticationError, openai.PermissionDeniedError):
            raise ModelUnavailable(AUTH) from None
        except openai.APIStatusError as exc:
            status = getattr(exc, "status_code", 0) or 0
            if status >= 500 and retry_left > 0:
                retry_left -= 1
                continue
            raise ModelUnavailable(SERVER_ERROR if status >= 500 else API_ERROR) from None
        except TimeoutError:
            raise ModelUnavailable(TIMEOUT) from None
        except Exception as exc:  # noqa: BLE001
            logger.warning("tool call unexpected error: %s", type(exc).__name__)
            raise ModelUnavailable(UNEXPECTED) from None


def call_structured(messages: list[dict[str, Any]], output_model: type[T]) -> T:
    """마지막 답을 구조로 받는다(구조화 출력 → JSON 응답). 실패하면 ModelUnavailable."""
    settings, client = _settings_client()
    try:
        with _get_semaphore(settings.llm_max_concurrency):
            return _call_model(client, settings.openai_model, messages, output_model,
                               float(settings.llm_timeout_seconds))
    except _ModelFailure as exc:
        raise ModelUnavailable(exc.code) from None
    except Exception as exc:  # noqa: BLE001
        logger.warning("structured call unexpected error: %s", type(exc).__name__)
        raise ModelUnavailable(UNEXPECTED) from None


def record_agent_call(task: str, *, mode: AiModeValue, latency_ms: int, error_code: str | None,
                      model: str | None) -> None:
    """에이전트 한 번에 llm_calls 한 줄(run_task 와 같은 열). 원문은 남기지 않는다."""
    ok = mode == "MODEL"
    recorder.record_llm_call({
        "id": recorder.new_id("llm"), "task": task, "mode": mode,
        "model": model if ok else None,
        "latency_ms": latency_ms, "ok": ok, "error_code": None if ok else error_code,
        "created_at": datetime.now(timezone.utc),
    })
    logger.info("llm_call", extra={"task": task, "latency_ms": latency_ms, "ok": ok})
