"""Read current consent before using a shopper's saved profile."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import Consent


def allows_personalization(db: Session, user_id: str) -> bool:
    return db.scalar(select(Consent.personalization).where(Consent.user_id == user_id)) is True
