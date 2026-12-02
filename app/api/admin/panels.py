"""AI Consumer Panel. 기준: docs/05 4절. 실제 Twin 수와 시연용 페르소나 수를 따로 돌려준다."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.deps import require_admin
from db.models import User
from db.session import get_db
from schemas.mission import CreatePanelRequest, Panel, PanelList
from services import panels

router = APIRouter(prefix="/panels", tags=["admin-panels"])


@router.get("", response_model=PanelList)
def list_panels(db: Session = Depends(get_db)) -> PanelList:
    return PanelList(items=[panels.panel_out(db, p) for p in panels.list_panels(db)])


@router.post("", response_model=Panel, status_code=201)
def create_panel(body: CreatePanelRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Panel:
    """조건에 맞는 재검증 끝난 실제 Twin을 먼저, 모자라면 시연용 페르소나로 채운다."""
    panel = panels.build_panel(db, body.name, body.filters, body.size, admin.id)
    return panels.panel_out(db, panel)


@router.get("/{panel_id}", response_model=Panel)
def get_panel(panel_id: str, db: Session = Depends(get_db)) -> Panel:
    return panels.panel_out(db, panels.get_panel(db, panel_id))
