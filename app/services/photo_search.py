"""사진으로 찾기. 기준: docs/04 3절 `POST /products/identify`, docs/06 3절 `read_product_photo`.

1. 모델이 포장에 보이는 브랜드와 이름을 읽는다(규칙 대체는 둘 다 null).
2. 서버가 그 글자로 `GET /products?q=`와 같은 검색 함수를 부른다.
   질의 순서: "브랜드 이름" → 이름 → 브랜드 → 낱말을 이은 것. 앞 질의의 결과부터 중복 없이 5개까지.
3. 상품 ID 는 검색 결과에서만 나온다. 고르는 것은 사용자다(자동으로 추가하지 않는다).
사진과 base64 는 저장하지 않는다. 로그와 llm_calls 에도 남지 않는다(run_task 는 메타만 적는다).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ai.client import run_task
from ai.tasks.read_product_photo import ReadProductPhotoInput, ReadProductPhotoOutput
from schemas.user import PhotoRead, ProductBrief, ProductIdentifyOut, ProductIdentifyRequest
from services import products

MAX_CANDIDATES = 5
QUERY_MAX = 100  # GET /products 의 q 길이 제한과 같다


def _queries(out: ReadProductPhotoOutput) -> list[str]:
    raw = [
        f"{out.brand} {out.name}" if out.brand and out.name else None,
        out.name,
        out.brand,
        " ".join(out.words) if out.words else None,
    ]
    seen: list[str] = []
    for q in raw:
        q = (q or "").strip()[:QUERY_MAX].strip()
        if q and q not in seen:
            seen.append(q)
    return seen


def identify(db: Session, body: ProductIdentifyRequest) -> ProductIdentifyOut:
    inp = ReadProductPhotoInput(image_base64=body.image_base64, mime_type=body.mime_type)
    out, ai = run_task("read_product_photo", inp, ReadProductPhotoOutput)  # trace 를 넘기지 않는다(입력 요약도 남기지 않게)
    del inp

    candidates: list[ProductBrief] = []
    seen_ids: set[str] = set()
    for q in _queries(out):
        if len(candidates) >= MAX_CANDIDATES:
            break
        found = products.list_products(db, None, q, limit=MAX_CANDIDATES, offset=0)
        for item in found.items:
            if item.id not in seen_ids and len(candidates) < MAX_CANDIDATES:
                seen_ids.add(item.id)
                candidates.append(item)
    return ProductIdentifyOut(read=PhotoRead(brand=out.brand, name=out.name), candidates=candidates, ai=ai)
