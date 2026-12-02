"""품질. 기준: docs/05 8절 `GET /quality`. 평가 값은 app/eval_results/latest.json 에서 읽는다."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.quality import Quality
from services import quality

router = APIRouter(tags=["admin-quality"])


@router.get("/quality", response_model=Quality)
def get_quality(db: Session = Depends(get_db)) -> Quality:
    return quality.build(db)
