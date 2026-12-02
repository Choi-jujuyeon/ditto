"""My Routine. 기준: docs/04 6절."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from core.deps import require_user
from db.models import User
from db.session import get_db
from schemas.twin import RoutineItem, RoutineItemCreate, RoutineItemPatch, RoutineList
from services import routine as routine_service

router = APIRouter(prefix="/routine", tags=["user-routine"])


@router.get("", response_model=RoutineList)
def list_routine(user: User = Depends(require_user), db: Session = Depends(get_db)) -> RoutineList:
    return routine_service.list_routine(db, user)


@router.post("/items", response_model=RoutineItem, status_code=201)
def add_item(body: RoutineItemCreate, user: User = Depends(require_user), db: Session = Depends(get_db)) -> RoutineItem:
    """productId 와 customName 중 하나는 있어야 한다. 등록하면 Twin에 owned_category 가 USER_STATED 로 들어간다."""
    return routine_service.add_item(db, user, body)


@router.patch("/items/{item_id}", response_model=RoutineItem)
def patch_item(item_id: str, body: RoutineItemPatch, user: User = Depends(require_user),
               db: Session = Depends(get_db)) -> RoutineItem:
    return routine_service.patch_item(db, user, item_id, body)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)) -> Response:
    routine_service.delete_item(db, user, item_id)
    return Response(status_code=204)
