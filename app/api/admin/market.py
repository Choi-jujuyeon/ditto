"""Market Radar. 기준: docs/05 3절. 사람이 붙여 넣은 안내문만 다룬다(페이지를 서버가 받아 오지 않는다)."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.deps import require_admin
from db.models import User
from db.session import get_db
from schemas.market import (
    ChangeList,
    CompetitorList,
    CompetitorOut,
    ExtractRequest,
    ExtractResponse,
    OfferTable,
    PositioningExtractRequest,
    PositioningExtractResponse,
    SaveOfferRequest,
    SaveOfferResponse,
    SavePositioningRequest,
)
from services import market

router = APIRouter(tags=["admin-market"])


@router.get("/competitors", response_model=CompetitorList)
def competitors(db: Session = Depends(get_db)) -> CompetitorList:
    return market.list_competitors(db)


@router.post("/competitors/{competitor_id}/positioning/extract", response_model=PositioningExtractResponse)
def extract_positioning(competitor_id: str, body: PositioningExtractRequest,
                        db: Session = Depends(get_db)) -> PositioningExtractResponse:
    """붙여 넣은 소개 글에서 포지셔닝(타깃, 가격대, 큐레이션, 메시지)을 뽑는다. 저장하지 않는다."""
    return market.extract_positioning(db, competitor_id, body)


@router.put("/competitors/{competitor_id}/positioning", response_model=CompetitorOut)
def save_positioning(competitor_id: str, body: SavePositioningRequest, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)) -> CompetitorOut:
    """확인한 포지셔닝을 저장한다. 인용을 다시 대조하고 확인되지 않은 항목이 있으면 422."""
    return market.save_positioning(db, competitor_id, body, admin.id)


@router.get("/competitor-offers", response_model=OfferTable)
def competitor_offers(
    competitor_id: str | None = Query(default=None, alias="competitorId", max_length=64),
    status: Literal["ACTIVE", "SUPERSEDED"] = "ACTIVE",
    db: Session = Depends(get_db),
) -> OfferTable:
    """조건표. 자사 줄(own)과 선크림 한 개만 살 때 모자란 금액(singleItemGap)이 함께 온다."""
    return market.offer_table(db, competitor_id, status)


@router.post("/competitor-offers/extract", response_model=ExtractResponse)
def extract(body: ExtractRequest, db: Session = Depends(get_db)) -> ExtractResponse:
    """붙여 넣은 안내문에서 조건을 뽑는다. 저장하지 않는다."""
    return market.extract(db, body)


@router.post("/competitor-offers", response_model=SaveOfferResponse, status_code=201)
def save_offer(body: SaveOfferRequest, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)) -> SaveOfferResponse:
    """확인한 초안을 저장한다. 같은 종류의 이전 조건은 SUPERSEDED, 영향 있는 실험은 NEEDS_RECHECK."""
    return market.save_offer(db, body, admin.id)


@router.get("/competitor-changes", response_model=ChangeList)
def competitor_changes(db: Session = Depends(get_db)) -> ChangeList:
    return market.list_changes(db)
