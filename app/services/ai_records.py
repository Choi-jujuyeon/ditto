"""모델 호출 기록(llm_calls)과 실행 기록(agent_traces)을 DB에 쓴다. 기준: docs/06 2절, docs/03 3-8절.

앱이 시작할 때 `install_db_sinks()`로 recorder 의 기록 함수를 바꾸고, 끝날 때 `uninstall_db_sinks()`로
메모리 기본값으로 되돌린다. 한 줄마다 따로 커밋한다(요청의 트랜잭션과 섞지 않는다).
넘어온 값 중 None 인 키는 빼고 넣는다(created_at 이 None 이면 기본값이 깨진다).
"""

from __future__ import annotations

import threading
from typing import Any

from ai import recorder
from db.models import AgentTrace, LlmCall
from db.session import session_scope


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if v is not None}


def write_llm_call(row: dict[str, Any]) -> None:
    with session_scope(telemetry=True) as db:
        db.add(LlmCall(**_clean(row)))


def write_trace(row: dict[str, Any]) -> None:
    with session_scope(telemetry=True) as db:
        db.add(AgentTrace(**_clean(row)))


_lock = threading.Lock()
_installed = 0  # 앱이 여럿 떠 있으면(테스트) 마지막 앱이 끝날 때 되돌린다


def install_db_sinks() -> None:
    global _installed
    with _lock:
        _installed += 1
        recorder.set_llm_call_sink(write_llm_call)
        recorder.set_trace_sink(write_trace)


def uninstall_db_sinks() -> None:
    global _installed
    with _lock:
        if _installed == 0:
            return
        _installed -= 1
        if _installed == 0:
            recorder.set_llm_call_sink(None)
            recorder.set_trace_sink(None)
