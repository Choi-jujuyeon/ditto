"""소비자가 현재 입점 브랜드의 신제품 설문에 Twin으로 참여할지 관리한다."""

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.config import get_settings
from core.errors import ApiError
from db.models import BrandResearchConsent
from schemas.user import BrandResearchPreference


def preference(db: Session, user_id: str) -> BrandResearchPreference:
    brand = get_settings().own_brand
    row = db.get(BrandResearchConsent, (user_id, brand))
    return BrandResearchPreference(brand=brand, granted=bool(row and row.granted))


def set_preference(db: Session, user_id: str, choice: BrandResearchPreference) -> BrandResearchPreference:
    brand = get_settings().own_brand
    if choice.brand != brand:
        raise ApiError(409, "CONFLICT", "조사 브랜드가 달라졌습니다. 현재 브랜드를 확인해 주세요.")
    stmt = insert(BrandResearchConsent).values(user_id=user_id, brand=brand, granted=choice.granted)
    db.execute(stmt.on_conflict_do_update(
        index_elements=[BrandResearchConsent.user_id, BrandResearchConsent.brand],
        set_={"granted": choice.granted, "updated_at": func.now()},
        where=BrandResearchConsent.granted != choice.granted,
    ))
    return choice
