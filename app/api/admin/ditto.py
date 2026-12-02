"""디자인(Ditto) 관리자 화면이 쓰는 집계. 기준: docs/14-디자인-화면-연결.md 3절.

`GET /admin/ditto/overview` 하나가 트렌드 화면과 신제품 아이디어 화면에 필요한 수를 준다.
모든 수는 `services.trends` 의 Twin 집합(마케팅 동의, 확인된 기준)에서 코드가 센다. 사람을 가리키는 값은 없다.
아이디어는 모델이 아니라 규칙으로 만든다: 많이 선호하는 성분과 많이 피하는 성분을 묶을 뿐이다.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db.models import Product
from db.session import get_db
from schemas.admin import SegmentFilter
from schemas.common import ApiModel, ProductCategory
from schemas.launch import TwinCounts
from services import trends

router = APIRouter(tags=["admin-ditto"])

SKIN_TYPES = ["dry", "combination", "oily", "normal"]
TOP = 5


class Share(ApiModel):
    name: str
    count: int
    share: int  # 대상 Twin 가운데 비율(%), 반올림


class SkinRow(ApiModel):
    skin_type: str
    twins: int
    prefer: list[Share]  # overview.prefer 와 같은 순서


class Idea(ApiModel):
    key: str  # a, b, c
    prefer: list[str]  # 넣을 성분
    exclude: list[str]  # 뺄 성분
    skin_type: str | None  # 이 성분을 가장 많이 선호하는 피부 타입
    skin_share: int | None
    prefer_share: int
    exclude_share: int | None


class Overview(ApiModel):
    category: ProductCategory | None
    twins: TwinCounts
    criteria: int  # 확인된 기준 수
    products: int
    ingredients: int  # 선호나 기피 기준에 나온 성분 종류
    prefer: list[Share]
    avoid: list[Share]
    by_skin_type: list[SkinRow]
    ideas: list[Idea]


def _pct(n: int, total: int) -> int:
    return round(n * 100 / total) if total else 0


@router.get("/ditto/overview", response_model=Overview)
def overview(category: ProductCategory | None = None, db: Session = Depends(get_db)) -> Overview:
    people = trends.twin_people(db, SegmentFilter(category=category))
    total = len(people)
    prefer_all = trends.value_counts(people, "prefer_ingredient")
    avoid_all = trends.value_counts(people, "avoid_ingredient")
    prefer = [Share(name=n, count=c, share=_pct(c, total)) for n, c in prefer_all[:TOP]]
    avoid = [Share(name=n, count=c, share=_pct(c, total)) for n, c in avoid_all[:TOP]]

    rows: list[SkinRow] = []
    for skin in SKIN_TYPES:
        group = [p for p in people if p.value("skin_type") == skin]
        counts = dict(trends.value_counts(group, "prefer_ingredient"))
        rows.append(SkinRow(skin_type=skin, twins=len(group),
                            prefer=[Share(name=s.name, count=counts.get(s.name, 0), share=_pct(counts.get(s.name, 0), len(group)))
                                    for s in prefer]))

    ideas: list[Idea] = []
    for k, s in enumerate(prefer[:3]):
        best = max((r for r in rows if r.twins), key=lambda r: r.prefer[k].share, default=None)
        second = prefer[(k + 1) % len(prefer)].name if len(prefer) > 1 else None
        ideas.append(Idea(key="abc"[k], prefer=[s.name] + ([second] if second else []),
                          exclude=[avoid[0].name] if avoid else [],
                          skin_type=best.skin_type if best else None, skin_share=best.prefer[k].share if best else None,
                          prefer_share=s.share, exclude_share=avoid[0].share if avoid else None))

    q = select(func.count()).select_from(Product)
    if category:
        q = q.where(Product.category == category)
    return Overview(category=category, twins=trends.twin_counts(people),
                    criteria=sum(len(p.criteria) for p in people), products=db.execute(q).scalar_one(),
                    ingredients=len(prefer_all) + len(avoid_all), prefer=prefer, avoid=avoid, by_skin_type=rows, ideas=ideas)
