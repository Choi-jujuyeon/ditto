"""추천에서 우리 브랜드를 고른 비율. 기준: docs/05 2절 `GET /insights/brand-choice`, docs/03 3-5절.

- marketing 동의가 있는 USER 의 추천(recommendations)만 센다. 기간은 추천을 만든 시각 기준 최근 `weeks`주.
- exposures: 목록(items[].product.id)에 우리 브랜드(products.brand == OWN_BRAND) 상품이 한 개 이상 든 추천.
- 고른 것: 그 추천을 가리키는 signals(kind=ACCEPT, recommendation_id)의 product_id.
  우리 상품을 하나라도 골랐으면 pickedOwn, 다른 브랜드만 골랐으면 pickedOther, 아무것도 없으면 noPick.
- 다른 브랜드는 합계로만 낸다. 브랜드 이름이나 사람을 가리키는 값은 응답에 없다.
- dataLabels: 시드 사용자(data_label=SAMPLE, 데모 계정 아님)의 추천은 sample, 그 밖은 real.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from db.models import Consent, Product, Recommendation, Signal, User
from schemas.launch import BrandChoice, TwinCounts


def _item_ids(items) -> list[str]:
    ids = []
    for item in items or []:
        if isinstance(item, dict):
            pid = (item.get("product") or {}).get("id") or item.get("productId")
            if pid:
                ids.append(pid)
    return ids


def build(db: Session, category: str | None = None, weeks: int = 4, now: datetime | None = None) -> BrandChoice:
    now = now or datetime.now(timezone.utc)
    brand = get_settings().own_brand
    since = now - timedelta(weeks=weeks)
    recs = db.execute(
        select(Recommendation.id, Recommendation.query, Recommendation.items, User.data_label, User.is_demo)
        .join(User, User.id == Recommendation.user_id).join(Consent, Consent.user_id == User.id)
        .where(User.role == "USER", Consent.marketing.is_(True), Recommendation.created_at >= since)
    ).all()
    if category:
        recs = [r for r in recs if (r[1] or {}).get("category") == category]
    all_ids = {pid for r in recs for pid in _item_ids(r[2])}
    own = set(db.scalars(select(Product.id).where(Product.id.in_(all_ids), Product.brand == brand))) if all_ids else set()
    exposed = [r for r in recs if own & set(_item_ids(r[2]))]

    picks: dict[str, set[str]] = defaultdict(set)
    if exposed:
        for rec_id, pid in db.execute(
            select(Signal.recommendation_id, Signal.product_id)
            .where(Signal.kind == "ACCEPT", Signal.recommendation_id.in_([r[0] for r in exposed]))
        ).all():
            if pid:
                picks[rec_id].add(pid)
    picked_own = picked_other = no_pick = sample = 0
    for rec_id, _, _, label, is_demo in exposed:
        chosen = picks.get(rec_id, set())
        if chosen & own:
            picked_own += 1
        elif chosen:
            picked_other += 1
        else:
            no_pick += 1
        sample += int(label == "SAMPLE" and not is_demo)
    exposures = len(exposed)
    return BrandChoice(
        brand=brand, category=category, weeks=weeks, exposures=exposures, picked_own=picked_own,
        picked_other=picked_other, no_pick=no_pick,
        own_share=round(picked_own / exposures, 4) if exposures else None,
        data_labels=TwinCounts(real=exposures - sample, sample=sample),
    )
