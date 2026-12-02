"""모델 호출 기록과 실행 기록을 내보내는 곳.

이 모듈은 DB를 모른다. 기록 함수(sink)를 주입받아 한 줄씩 넘긴다.
기본값은 메모리에 쌓는 구현이다. DB가 붙으면 앱 시작 때 아래처럼 바꾼다.

    from ai import recorder
    recorder.set_llm_call_sink(lambda row: session.add(LlmCall(**row)))
    recorder.set_trace_sink(lambda row: session.add(AgentTrace(**row)))

넘기는 dict의 키는 docs/03-데이터-명세서.md 3-8절의 열 이름과 같다.

- llm_calls: id, task, mode, model, latency_ms, ok, error_code, created_at
- agent_traces: id, agent, owner_id, steps, started_at, finished_at

프롬프트, 응답 원문, 키는 여기로 오지 않는다. 기록 함수가 실패해도 호출한 쪽은 멈추지 않는다.
"""

from __future__ import annotations

import logging
import secrets
import threading
from collections import deque
from typing import Any, Callable

from core.isolation import in_demo_scope

logger = logging.getLogger("ai.recorder")

Row = dict[str, Any]
Sink = Callable[[Row], None]

LLM_CALL_KEYS = ("id", "task", "mode", "model", "latency_ms", "ok", "error_code", "created_at")
TRACE_KEYS = ("id", "agent", "owner_id", "steps", "started_at", "finished_at")

_MEMORY_LIMIT = 1000
_lock = threading.Lock()
_memory_llm_calls = {scope: deque(maxlen=_MEMORY_LIMIT) for scope in (False, True)}
_memory_traces = {scope: deque(maxlen=_MEMORY_LIMIT) for scope in (False, True)}


def new_id(prefix: str) -> str:
    """`<접두어>_<12자리 16진수>`. core/ids.py가 생기면 그것으로 바꿔도 형식은 같다."""
    return f"{prefix}_{secrets.token_hex(6)}"


def _memory_llm_call_sink(row: Row) -> None:
    with _lock:
        _memory_llm_calls[in_demo_scope()].append(row)


def _memory_trace_sink(row: Row) -> None:
    with _lock:
        _memory_traces[in_demo_scope()].append(row)


_llm_call_sink: Sink = _memory_llm_call_sink
_trace_sink: Sink = _memory_trace_sink


def set_llm_call_sink(fn: Sink | None) -> None:
    """llm_calls 한 줄을 받을 함수를 정한다. None이면 메모리 기본값으로 돌아간다."""
    global _llm_call_sink
    _llm_call_sink = fn or _memory_llm_call_sink


def set_trace_sink(fn: Sink | None) -> None:
    """agent_traces 한 줄을 받을 함수를 정한다. None이면 메모리 기본값으로 돌아간다."""
    global _trace_sink
    _trace_sink = fn or _memory_trace_sink


def record_llm_call(row: Row) -> None:
    try:
        _llm_call_sink({key: row.get(key) for key in LLM_CALL_KEYS})
    except Exception as exc:  # 기록 실패로 응답을 막지 않는다
        logger.warning("llm_call sink failed: %s", type(exc).__name__)


def record_trace(row: Row) -> None:
    try:
        _trace_sink({key: row.get(key) for key in TRACE_KEYS})
    except Exception as exc:
        logger.warning("trace sink failed: %s", type(exc).__name__)


def memory_llm_calls() -> list[Row]:
    with _lock:
        return list(_memory_llm_calls[in_demo_scope()])


def memory_traces() -> list[Row]:
    with _lock:
        return list(_memory_traces[in_demo_scope()])


def clear_memory() -> None:
    with _lock:
        _memory_llm_calls[in_demo_scope()].clear()
        _memory_traces[in_demo_scope()].clear()
