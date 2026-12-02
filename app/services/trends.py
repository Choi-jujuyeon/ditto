"""트렌드 대시보드와 출시 시뮬레이션이 같이 쓰는 Twin 집합. 기준: docs/05 2절 `GET /trends`, docs/06 11절.

- 대시보드는 marketing 동의가 있는 USER의 Twin을 집계한다. 신제품 조사에는 그 브랜드에 동의하고
  프로필을 확정한 실제 Twin이 참여한다. 데모 계정(is_demo)은 제외한다.
  그래서 시드 상태에서 샘플 Twin 은 312명이고 향료 기피는 109명이다(docs/09 T-42).
- active 이고 확인된(confirmed) 기준만 쓴다. 확인된 기준이 하나도 없는 Twin 은 세지 않는다.
- 시드 사용자(data_label=SAMPLE)의 Twin 은 sample, 가입한 사용자의 Twin 은 real 로 센다.
- 대상 조건(SegmentFilter): country, category(그 카테고리를 firstTimeCategories 나 루틴에 가진 사람),
  firstTimeBuyer(category 와 함께면 그 카테고리를 처음 사는지), ownsCategory(루틴), signalCategories(최근 보류 사유).
- 응답에는 사람을 가리키는 값이 없다. 모든 수는 코드가 센다.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from db.models import BrandResearchConsent, Consent, RoutineItem, Signal, Twin, TwinCriterion, User
from db.seed import public_sample_users, public_signal_quotes
from schemas.admin import SegmentFilter
from schemas.common import SIGNAL_CATEGORIES
from schemas.launch import HoldCount, NameCount, Trends, TwinCounts, ValueCount
from services.insights import HOLD_KINDS

TOP_PREFER = 10
WEEKS = 4
_CAT_ORDER = {c: i for i, c in enumerate(SIGNAL_CATEGORIES)}


@dataclass
class TwinPerson:
    user_id: str
    sample: bool
    criteria: list[TwinCriterion] = field(default_factory=list)

    def value(self, key: str) -> str | None:
        c = next((c for c in self.criteria if c.key == key), None)
        return str(c.value) if c is not None else None


def _latest_hold_categories(db: Session, user_ids: set[str], now: datetime, *, samples_only: bool = False) -> dict[str, str]:
    if not user_ids:
        return {}
    since = now - timedelta(weeks=WEEKS)
    stmt = (
        select(Signal.user_id, Signal.category, Signal.created_at, Signal.id)
        .where(Signal.user_id.in_(user_ids), Signal.kind.in_(HOLD_KINDS), Signal.created_at >= since)
    )
    if samples_only:
        stmt = stmt.where(Signal.source == "SEED", Signal.data_label == "SAMPLE", Signal.id.in_(public_signal_quotes()))
    rows = db.execute(stmt)
    latest: dict[str, tuple] = {}
    for uid, cat, at, sid in rows:
        if uid not in latest or (at, sid) > latest[uid][1:]:
            latest[uid] = (cat, at, sid)
    return {uid: v[0] for uid, v in latest.items() if v[0]}


def twin_people(db: Session, segment: SegmentFilter, now: datetime | None = None, *,
                research_brand: str | None = None, samples_only: bool = False,
                research_panel_only: bool = False) -> list[TwinPerson]:
    """대상 조건에 맞고 확인된 기준이 있는 Twin. user_id 는 안에서만 쓰고 응답에 내보내지 않는다."""
    now = now or datetime.now(timezone.utc)
    query = select(User.id, User.data_label, User.first_time_categories).join(Consent, Consent.user_id == User.id)
    conds = [User.role == "USER", User.is_demo.is_not(True)]
    if research_brand is None:
        conds.append(Consent.marketing.is_(True))
    else:
        # Keep the labelled sample fit cards. A real Twin requires explicit permission for this brand.
        grant = select(BrandResearchConsent.user_id).where(
            BrandResearchConsent.user_id == User.id, BrandResearchConsent.brand == research_brand,
            BrandResearchConsent.granted.is_(True),
        ).exists()
        real_grant = and_(User.data_label == "REAL", grant)
        conds.append(real_grant if research_panel_only else
                     or_(real_grant, and_(User.data_label == "SAMPLE", Consent.marketing.is_(True))))
    if samples_only:
        conds.extend((User.data_label == "SAMPLE", User.id.in_(public_sample_users())))
    if segment.country:
        conds.append(User.country == segment.country)
    users = db.execute(query.where(*conds)).all()
    if not users:
        return []
    ids = {u[0] for u in users}
    routine: dict[str, set[str]] = defaultdict(set)
    if segment.category or segment.owns_category:
        for uid, cat in db.execute(
            select(RoutineItem.user_id, RoutineItem.category).where(
                RoutineItem.user_id.in_(ids), or_(RoutineItem.status.is_(None), RoutineItem.status != "STOPPED"))
        ).all():
            routine[uid].add(cat)
    holds = _latest_hold_categories(db, ids, now, samples_only=samples_only) if segment.signal_categories else {}

    kept: dict[str, bool] = {}
    for uid, label, first in users:
        first = set(first or [])
        if segment.category:
            if segment.first_time_buyer is True and segment.category not in first:
                continue
            if segment.first_time_buyer is False and segment.category in first:
                continue
            if segment.first_time_buyer is None and segment.category not in first | routine[uid]:
                continue
        elif segment.first_time_buyer is not None and bool(first) != segment.first_time_buyer:
            continue
        if segment.owns_category and segment.owns_category not in routine[uid]:
            continue
        if segment.signal_categories and holds.get(uid) not in set(segment.signal_categories):
            continue
        kept[uid] = label == "SAMPLE"
    if not kept:
        return []

    people: dict[str, TwinPerson] = {}
    criteria_query = (
        select(Twin.user_id, TwinCriterion)
        .join(TwinCriterion, TwinCriterion.twin_id == Twin.id)
        .where(Twin.user_id.in_(kept), TwinCriterion.active.is_(True), TwinCriterion.confirmed.is_(True))
        .order_by(Twin.user_id, TwinCriterion.created_at, TwinCriterion.id)
    )
    if research_brand is not None:
        criteria_query = criteria_query.where(or_(Twin.status == "CONFIRMED",
                                                 Twin.user_id.in_([uid for uid, sample in kept.items() if sample])))
    rows = db.execute(criteria_query).all()
    for uid, criterion in rows:
        person = people.setdefault(uid, TwinPerson(uid, kept[uid]))
        person.criteria.append(criterion)
    return [people[uid] for uid in sorted(people)]


def twin_counts(people: list[TwinPerson]) -> TwinCounts:
    sample = sum(1 for p in people if p.sample)
    return TwinCounts(real=len(people) - sample, sample=sample)


def value_counts(people: list[TwinPerson], key: str) -> list[tuple[str, int]]:
    """기준 값마다 그 기준을 가진 사람 수. 많은 순, 같으면 값 순."""
    counter: Counter = Counter()
    for p in people:
        for v in {str(c.value) for c in p.criteria if c.key == key}:
            counter[v] += 1
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def build(db: Session, category: str | None = None, now: datetime | None = None, *, samples_only: bool = False) -> Trends:
    now = now or datetime.now(timezone.utc)
    people = twin_people(db, SegmentFilter(category=category), now, samples_only=samples_only)
    holds = Counter(_latest_hold_categories(db, {p.user_id for p in people}, now, samples_only=samples_only).values())
    counts = twin_counts(people)
    return Trends(
        category=category,
        twins=counts,
        prefer_ingredients=[NameCount(name=v, count=n) for v, n in value_counts(people, "prefer_ingredient")[:TOP_PREFER]],
        avoid_ingredients=[NameCount(name=v, count=n) for v, n in value_counts(people, "avoid_ingredient")],
        texture=[ValueCount(value=v, count=n) for v, n in value_counts(people, "texture")],
        scent=[ValueCount(value=v, count=n) for v, n in value_counts(people, "scent")],
        finish=[ValueCount(value=v, count=n) for v, n in value_counts(people, "finish")],
        skin_type=[ValueCount(value=v, count=n) for v, n in value_counts(people, "skin_type")],
        hold_categories=[HoldCount(category=c, count=n)
                         for c, n in sorted(holds.items(), key=lambda kv: (-kv[1], _CAT_ORDER.get(kv[0], 99)))],
        data_labels=counts,
    )
