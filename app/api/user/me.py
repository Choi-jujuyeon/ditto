"""내 정보와 동의. 기준: docs/04 2절."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.user import BrandResearchPreference, Consents, Me
from services import accounts, brand_research

router = APIRouter(tags=["user-me"])


@router.get("/me", response_model=Me)
def get_me(user: User = Depends(require_user), db: Session = Depends(get_db)) -> Me:
    return accounts.build_me(db, user)


@router.put("/me/consents", response_model=Consents)
def put_consents(body: Consents, user: User = Depends(require_user), db: Session = Depends(get_db)) -> Consents:
    """marketing 을 끄면 그 뒤로 이 사용자의 기록은 집계에서 빠진다."""
    return accounts.update_consents(db, user, body)


@router.get("/me/brand-research-consent", response_model=BrandResearchPreference)
def get_brand_research_consent(user: User = Depends(require_user),
                               db: Session = Depends(get_db)) -> BrandResearchPreference:
    """현재 브랜드와 내 Twin의 신제품 조사 참여 동의를 조회한다."""
    return brand_research.preference(db, user.id)


@router.put("/me/brand-research-consent", response_model=BrandResearchPreference)
def put_brand_research_consent(body: BrandResearchPreference, user: User = Depends(require_user),
                               db: Session = Depends(get_db)) -> BrandResearchPreference:
    """조회한 브랜드에 명시적으로 동의하거나 동의를 철회한다."""
    return brand_research.set_preference(db, user.id, body)
