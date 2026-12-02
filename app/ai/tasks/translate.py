"""후기와 신호 문장 번역. 기준: docs/06 3절 `translate`.

출력: { translated }
규칙 대체는 원문을 그대로 돌려준다. 번역 안 됨 표시는 `ai.mode == "FALLBACK_RULE"`이다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from ai.guards import wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "translate"

Lang = Literal["ko", "en"]
LANG_NAMES = {"ko": "한국어", "en": "영어"}


class TranslateInput(TaskModel):
    text: str = Field(min_length=1, max_length=4000)
    source_lang: Lang | None = None
    target_lang: Lang


class TranslateOutput(TaskModel):
    translated: str

    @field_validator("translated")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("translated가 비어 있습니다")
        return value.strip()


def build_messages(inp: TranslateInput) -> list[dict[str, str]]:
    source = LANG_NAMES[inp.source_lang] if inp.source_lang else "자동 판별"
    header = f"원문 언어: {source}\n옮길 언어: {LANG_NAMES[inp.target_lang]}"
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": header + "\n\n" + wrap_data("옮길 글", inp.text)},
    ]
