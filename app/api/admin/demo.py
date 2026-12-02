"""데모 관리. 기준: docs/05 9절."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.config import get_settings
from core.deps import require_admin
from core.errors import ApiError
from core.ids import new_id
from db.models import AuditLog, User
from db.seed import reset_demo
from db.session import get_db
from schemas.admin import ResetResult

router = APIRouter(prefix="/demo", tags=["admin-demo"])


@router.post("/reset", response_model=ResetResult)
def reset(admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> ResetResult:
    """DEMO_LOGIN_ENABLED가 켜져 있을 때만. 사용자 활동을 지우고 시드를 다시 넣는다."""
    if not get_settings().demo_login_enabled:
        raise ApiError(404)
    counts = reset_demo(db)
    db.add(AuditLog(id=new_id("aud"), actor_id=admin.id, action="DEMO_RESET", entity="demo",
                    entity_id="seed", detail={"rows": counts}))
    return ResetResult(ok=True)
