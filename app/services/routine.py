"""My Routine. 기준: docs/04 6절.

등록하면 Twin에 owned_category 기준이 USER_STATED 로 들어간다(이미 있으면 그 목록에 카테고리를 더한다).
Twin이 아직 없으면 기준은 나중에 Twin을 만들 때 루틴에서 채운다(services/twin.bootstrap).
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.errors import ApiError
from core.ids import new_id
from db.models import Product, RoutineItem, TwinCriterion, User
from schemas.common import PRODUCT_CATEGORIES
from schemas.twin import RoutineItem as RoutineItemOut
from schemas.twin import RoutineItemCreate, RoutineItemPatch, RoutineList
from services import twin as twin_service
from services.products import brief, catalog_product, catalog_scope

_SLOT_ORDER = {"AM": 0, "BOTH": 1, "PM": 2}


def routine_rows(db: Session, user_id: str, *, in_use_only: bool = False) -> list[RoutineItem]:
    stmt = select(RoutineItem).where(RoutineItem.user_id == user_id, RoutineItem.category.in_(PRODUCT_CATEGORIES),
        RoutineItem.product_id.is_(None) | RoutineItem.product_id.in_(select(Product.id).where(catalog_scope())))
    rows = list(db.scalars(stmt))
    if in_use_only:
        rows = [r for r in rows if (r.status or "IN_USE") == "IN_USE"]
    rows.sort(key=lambda r: (_SLOT_ORDER.get(r.slot or "", 9), r.step_order or 0, r.id))
    return rows


def item_out(db: Session, row: RoutineItem) -> RoutineItemOut:
    product = db.get(Product, row.product_id) if row.product_id else None
    return RoutineItemOut(
        id=row.id,
        product=brief(product) if product else None,
        custom_name=row.custom_name,
        category=row.category,
        slot=row.slot or "AM",
        step_order=row.step_order or 0,
        status=row.status or "IN_USE",
        note=row.note,
    )


def list_routine(db: Session, user: User) -> RoutineList:
    return RoutineList(items=[item_out(db, r) for r in routine_rows(db, user.id)])


def _add_owned_category(db: Session, user: User, category: str) -> None:
    twin = twin_service.get_twin_row(db, user)
    if twin is None:
        return
    owned = [c for c in twin_service.active_criteria(db, twin)
             if c.key == "owned_category" and c.origin == "USER_STATED" and c.condition is None]
    if owned:
        row = owned[0]
        values = row.value if isinstance(row.value, list) else [row.value] if row.value else []
        if category in values:
            return
        row.value = [*values, category]
        row.confirmed = True
    else:
        db.add(TwinCriterion(
            id=new_id("crt"), twin_id=twin.id, key="owned_category", value=[category], condition=None,
            required=False, weight=Decimal("1.0"), origin="USER_STATED", confirmed=True, source_utterance=None,
            active=True, superseded_by=None,
        ))
    twin_service.bump_version(twin)
    db.flush()


def _check_product(db: Session, product_id: str | None) -> None:
    if product_id and catalog_product(db, product_id) is None:
        raise ApiError(404, "NOT_FOUND", "상품을 찾을 수 없어요.")


def add_item(db: Session, user: User, body: RoutineItemCreate) -> RoutineItemOut:
    custom = (body.custom_name or "").strip() or None
    if not body.product_id and not custom:
        raise ApiError(422, "VALIDATION_ERROR", "상품을 고르거나 이름을 적어 주세요.")
    _check_product(db, body.product_id)
    step = body.step_order
    if step is None:
        last = db.scalar(select(func.max(RoutineItem.step_order)).where(
            RoutineItem.user_id == user.id, RoutineItem.slot == body.slot))
        step = (last or 0) + 1
    row = RoutineItem(
        id=new_id("rtn"), user_id=user.id, product_id=body.product_id, custom_name=custom, category=body.category,
        slot=body.slot, step_order=step, status=body.status or "IN_USE", note=None,
    )
    db.add(row)
    db.flush()
    _add_owned_category(db, user, body.category)
    return item_out(db, row)


def _get_item(db: Session, user: User, item_id: str) -> RoutineItem:
    row = db.get(RoutineItem, item_id)
    if row is None or row.user_id != user.id:
        raise ApiError(404, "NOT_FOUND", "루틴 항목을 찾을 수 없어요.")
    return row


def patch_item(db: Session, user: User, item_id: str, body: RoutineItemPatch) -> RoutineItemOut:
    row = _get_item(db, user, item_id)
    sent = body.model_fields_set
    if "product_id" in sent:
        _check_product(db, body.product_id)
        row.product_id = body.product_id
    if "custom_name" in sent:
        row.custom_name = (body.custom_name or "").strip() or None
    for field in ("category", "slot", "step_order", "status"):
        if field in sent and getattr(body, field) is not None:
            setattr(row, field, getattr(body, field))
    if "note" in sent:
        row.note = body.note
    if not row.product_id and not row.custom_name:
        raise ApiError(422, "VALIDATION_ERROR", "상품을 고르거나 이름을 적어 주세요.")
    db.flush()
    if "category" in sent and body.category:
        _add_owned_category(db, user, body.category)
    return item_out(db, row)


def delete_item(db: Session, user: User, item_id: str) -> None:
    db.delete(_get_item(db, user, item_id))
    db.flush()
