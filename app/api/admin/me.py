"""관리자 내 정보. 기준: docs/05 1절. brand 는 OWN_BRAND."""

from fastapi import APIRouter, Depends

from core.config import get_settings
from core.deps import require_admin
from db.models import User
from schemas.launch import AdminMe
from services import accounts

router = APIRouter(tags=["admin-me"])


@router.get("/me", response_model=AdminMe)
def get_me(admin: User = Depends(require_admin)) -> AdminMe:
    brief = accounts.admin_me(admin)
    return AdminMe(id=brief.id, display_name=brief.display_name, brand=get_settings().own_brand)
