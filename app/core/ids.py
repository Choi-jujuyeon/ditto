"""ID 생성. 형식은 `<접두어>_<12자리 16진수>` (docs/03-데이터-명세서.md 1절).

시드는 읽을 수 있는 고정 ID(`prd_sun_a`)를 쓰고, 실행 중에 만드는 행만 이 함수를 쓴다.
"""

import re
import secrets

_PREFIX = re.compile(r"^[a-z][a-z0-9]*$")


def new_id(prefix: str) -> str:
    if not _PREFIX.match(prefix):
        raise ValueError("접두어는 영어 소문자와 숫자로만 쓴다")
    return f"{prefix}_{secrets.token_hex(6)}"
