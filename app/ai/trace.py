"""실행 기록. 기준: docs/03-데이터-명세서.md 3-8절 `agent_traces`, docs/06 5절과 6절.

steps 한 칸: {seq, type: 'tool'|'model'|'guard', name, inputSummary, outputSummary, ms, ok}

요약에는 원문을 넣지 않는다. `summarize`는 글을 글자 수로, 목록을 건수로 바꾼다.

    trace = Trace(agent="twin_agent", owner_id=user_id)
    out, ai = run_task("classify_signal", inp, ClassifySignalOutput, trace=trace)
    trace.guard("quote_check", dropped=1, total=3)
    trace.finish()          # recorder의 trace sink로 한 줄 넘긴다. ai.trace_id == trace.id
"""

from __future__ import annotations

import enum
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Literal

from pydantic import BaseModel

from ai import recorder

StepType = Literal["tool", "model", "guard"]
_SUMMARY_LIMIT = 200


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _summarize_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, enum.Enum):
        return str(value.value)
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if isinstance(value, str):
        return f"{len(value)}자"
    if isinstance(value, (list, tuple, set, dict)):
        return f"{len(value)}건"
    if isinstance(value, BaseModel):
        return "{…}"
    return type(value).__name__


def summarize(model: BaseModel | None, *, show: tuple[str, ...] = ()) -> str:
    """원문 없이 필드 요약을 만든다. `show`에 적은 필드는 값을 그대로 쓴다(열거형 값 등)."""
    if model is None:
        return ""
    parts = []
    for name in type(model).model_fields:
        value = getattr(model, name)
        if name in show and value is not None and not isinstance(value, (list, dict, BaseModel)):
            text = str(value.value if isinstance(value, enum.Enum) else value)
        else:
            text = _summarize_value(value)
        if text is not None:
            parts.append(f"{name}={text}")
    return ", ".join(parts)[:_SUMMARY_LIMIT]


class Trace:
    def __init__(self, agent: str, owner_id: str | None = None, *, trace_id: str | None = None) -> None:
        self.id = trace_id or recorder.new_id("trc")
        self.agent = agent
        self.owner_id = owner_id
        self.started_at = _now()
        self.finished_at: datetime | None = None
        self.steps: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def add_step(
        self,
        type: StepType,
        name: str,
        *,
        input_summary: str = "",
        output_summary: str = "",
        ms: int = 0,
        ok: bool = True,
    ) -> dict[str, Any]:
        with self._lock:
            step = {
                "seq": len(self.steps) + 1,
                "type": type,
                "name": name,
                "inputSummary": input_summary[:_SUMMARY_LIMIT],
                "outputSummary": output_summary[:_SUMMARY_LIMIT],
                "ms": int(ms),
                "ok": bool(ok),
            }
            self.steps.append(step)
            return step

    @contextmanager
    def step(self, type: StepType, name: str, *, input_summary: str = "") -> Iterator[dict[str, Any]]:
        """걸린 시간을 재는 단계. 블록 안에서 받은 dict의 outputSummary와 ok를 채운다."""
        holder: dict[str, Any] = {"outputSummary": "", "ok": True}
        start = time.perf_counter()
        try:
            yield holder
        except Exception:
            holder["ok"] = False
            raise
        finally:
            self.add_step(
                type,
                name,
                input_summary=input_summary,
                output_summary=str(holder.get("outputSummary", "")),
                ms=int((time.perf_counter() - start) * 1000),
                ok=bool(holder.get("ok", True)),
            )

    def guard(self, name: str, *, dropped: int, total: int) -> None:
        """검증 장치가 걸러 낸 건수. docs/06 6절: type=guard."""
        self.add_step(
            "guard",
            name,
            input_summary=f"{total}건",
            output_summary=f"{dropped}건 걸러 냄",
            ok=dropped == 0,
        )

    def to_row(self) -> dict[str, Any]:
        with self._lock:
            return {
                "id": self.id,
                "agent": self.agent,
                "owner_id": self.owner_id,
                "steps": [dict(step) for step in self.steps],
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }

    def finish(self) -> dict[str, Any]:
        """끝난 시각을 적고 recorder로 넘긴다. 두 번 불러도 한 번만 넘긴다."""
        if self.finished_at is None:
            self.finished_at = _now()
            row = self.to_row()
            recorder.record_trace(row)
            return row
        return self.to_row()

    def __enter__(self) -> "Trace":
        return self

    def __exit__(self, *exc: object) -> None:
        self.finish()
