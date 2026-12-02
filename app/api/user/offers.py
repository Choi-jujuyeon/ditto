"""실험 선택지. 기준: docs/04 10절. experiment 동의가 켜져 있고 대상 조건에 맞는 실험만 보인다."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from core.deps import require_user
from core.errors import error_response
from core.language import copy_text
from db.models import User
from db.session import get_db
from schemas.offer import OfferList, OfferRespondRequest, OfferRespondResponse
from services import experiments

router = APIRouter(prefix="/offers", tags=["user-offers"])


@router.get("", response_model=OfferList)
def list_offers(user: User = Depends(require_user), db: Session = Depends(get_db)) -> OfferList:
    return experiments.list_offers(db, user)


@router.post("/{exposure_id}/respond", response_model=OfferRespondResponse)
def respond(exposure_id: str, body: OfferRespondRequest, user: User = Depends(require_user),
            db: Session = Depends(get_db)) -> OfferRespondResponse | JSONResponse:
    """HELD 에 사유가 있으면 분류해 signals 에 source=OFFER_RESPONSE 로 저장한다."""
    result = experiments.respond(db, user, exposure_id, body)
    if result is None:
        return error_response(409, "CONFLICT", copy_text("현재 Twin의 필수 기준에 맞지 않는 선택지입니다.",
                                                         "This offer no longer meets your Twin’s required criteria."))
    return result
