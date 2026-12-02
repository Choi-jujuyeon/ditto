"""사진 읽기의 규칙 대체. 기준: docs/06 3절 표의 "규칙 대체" 칸.

- read_product_photo: 사진은 규칙으로 읽을 수 없다. 브랜드와 이름은 null, 낱말은 빈 목록.
  API 는 후보 없이 200 을 돌려주고, 화면은 이름으로 검색하라고 안내한다. 예외를 던지지 않는다.
"""

from __future__ import annotations

from ai.fallback import rule
from ai.tasks.read_product_photo import ReadProductPhotoInput, ReadProductPhotoOutput


@rule
def read_product_photo(inp: ReadProductPhotoInput) -> ReadProductPhotoOutput:
    return ReadProductPhotoOutput(brand=None, name=None, words=[])
