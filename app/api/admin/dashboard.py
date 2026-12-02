"""Dashboard. 기준: docs/05 2절 `GET /dashboard`. 응답에는 사람을 가리키는 값이 없다."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.quality import Dashboard
from services import dashboard

router = APIRouter(tags=["admin-dashboard"])


@router.get("/dashboard", response_model=Dashboard)
def get_dashboard(db: Session = Depends(get_db)) -> Dashboard:
    return dashboard.build(db)
