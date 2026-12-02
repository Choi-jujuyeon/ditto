"""제품 사진에서 포장 글자 읽기. 기준: docs/06 3절 `read_product_photo`, docs/04 3절 `POST /products/identify`.

입력: 사진(base64)과 형식. 출력: { brand, name, words[] } — 포장에 보이는 글자만.
상품 ID 는 모델이 내지 않는다. 서버가 이 글자로 카탈로그를 검색한다(services/photo_search.py).
사진과 base64 는 메시지로만 보내고 DB, 로그, llm_calls, agent_traces 에 남기지 않는다.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from ai.tasks import TaskModel, load_prompt

TASK = "read_product_photo"
MODEL_SETTING = "openai_vision_model"  # OPENAI_VISION_MODEL 이 있으면 이 작업만 그 모델(run_task 가 읽는다)
MAX_WORDS = 8
BRAND_MAX = 80
NAME_MAX = 120
WORD_MAX = 40

PhotoMime = Literal["image/jpeg", "image/png", "image/webp"]


class ReadProductPhotoInput(TaskModel):
    image_base64: str = Field(repr=False)  # 요약과 repr 에 나오지 않게 한다
    mime_type: PhotoMime


def _clean(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text[:limit] or None


class ReadProductPhotoOutput(TaskModel):
    brand: str | None = None
    name: str | None = None
    words: list[str] = Field(default_factory=list)

    @field_validator("brand")
    @classmethod
    def _brand(cls, value: str | None) -> str | None:
        return _clean(value, BRAND_MAX)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return _clean(value, NAME_MAX)

    @field_validator("words")
    @classmethod
    def _words(cls, value: list[str]) -> list[str]:
        out: list[str] = []
        for w in value or []:
            text = _clean(w, WORD_MAX)
            if text and text not in out:
                out.append(text)
        return out[:MAX_WORDS]


def build_messages(inp: ReadProductPhotoInput) -> list[dict[str, Any]]:
    """user 메시지의 content 는 글과 사진 두 부분(Chat Completions 의 부분 목록)."""
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "첨부한 사진의 포장에 보이는 브랜드와 제품 이름을 읽어 주세요."},
                {"type": "image_url",
                 "image_url": {"url": f"data:{inp.mime_type};base64,{inp.image_base64}"}},
            ],
        },
    ]
