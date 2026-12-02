"""모델 작업 모음. 기준: docs/06-AI-에이전트-명세서.md 3절과 9절.

작업 하나 = `ai/tasks/<이름>.py` + `ai/prompts/<이름>.md` + `ai/fallback.py`의 같은 이름 규칙 함수.

`ai/tasks/<이름>.py`가 갖출 것:
- 입력 모델과 출력 모델 (Pydantic, 필드는 camelCase 별칭)
- `build_messages(inp) -> list[dict]`: system은 프롬프트 본문, user는 `wrap_data`로 감싼 자료
- (선택) `check_output(inp, out, trace) -> out`: 모델 출력에 검증 장치를 건다. 규칙 결과에는 걸지 않는다
"""

from __future__ import annotations

import importlib
import re
from functools import lru_cache
from pathlib import Path
from types import ModuleType

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from core.language import request_language

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_TASK_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_HANGUL_RE = re.compile(r"[가-힣]")


class TaskModel(BaseModel):
    """작업 입력·출력의 바탕. JSON 필드는 camelCase, 파이썬에서는 snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    def to_json(self) -> str:
        return self.model_dump_json(by_alias=True)


@lru_cache
def _prompt_template(task: str) -> str:
    if not _TASK_NAME_RE.match(task):
        raise ValueError("잘못된 작업 이름")
    return (PROMPTS_DIR / f"{task}.md").read_text(encoding="utf-8")


_DISPLAY_TASKS = frozenset({
    "twin_chat", "write_twin_report", "twin_test", "next_question", "write_pick_reasons",
    "plan_launch_test", "explain_launch_result", "explain_launch_change",
    "plan_mission", "analyze_market", "write_insights", "generate_strategies",
    "recommend_strategy", "revise_strategy", "predict_choice",
})


def load_prompt(task: str) -> str:
    prompt = _prompt_template(task)
    language = request_language.get()
    if language and task in _DISPLAY_TASKS:
        target = "natural American English" if language == "en" else "natural Korean"
        prompt += (f"\n\nWrite all user-facing explanations and follow-up questions in {target}, "
                   "including when the input or previous conversation is in a different language. "
                   "Keep source quotations verbatim, and preserve names, IDs, enum values and numbers.")
    return prompt


def get_task_module(task: str) -> ModuleType:
    if not _TASK_NAME_RE.match(task):
        raise ValueError("잘못된 작업 이름")
    return importlib.import_module(f"ai.tasks.{task}")


def detect_lang(text: str) -> str:
    """한글이 있으면 ko, 아니면 en. signals.lang 값에 쓴다."""
    return "ko" if _HANGUL_RE.search(text or "") else "en"
