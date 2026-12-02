"""Consumer Insight 집계. 기준: docs/05-API-명세서-ADMIN.md 2절, docs/03 5절.

- 분모(denominator)는 대상 조건에 맞고, marketing 동의가 있고, 기간 안에 신호가 한 건 이상 있는 사용자 수.
- byCategory는 사용자마다 가장 최근의 보류·반려 신호 하나로 센다. 합은 분모를 넘지 않는다.
- 모든 수는 코드가 계산한다. 맞는 기록이 없으면 0과 빈 목록이고 값을 지어 채우지 않는다.
- 응답에 이메일, 이름, 사용자 ID를 넣지 않는다. 사람은 가명(alias)으로만 가리킨다.

대상 조건의 해석 (문서에 적히지 않은 부분은 보수적으로 정했다):
- `category`는 `firstTimeBuyer`와 함께 쓸 때만 사용자를 거른다(그 카테고리를 처음 사는지).
  `category`만 주면 분모가 바뀌지 않는다(docs/08의 "312명 → 118명" 예시).
- `firstTimeBuyer`만 주면 처음 사는 카테고리가 하나라도 있는지로 거른다.
- `ownsCategory`는 그 카테고리의 루틴 항목(STOPPED 제외)이 있는 사용자.
- `signalCategories`는 대표 신호(가장 최근 보류·반려)의 사유가 목록에 있는 사용자.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, exists, func, literal, not_, or_, select
from sqlalchemy.orm import Session

from db.models import Competitor, Consent, Product, RoutineItem, Signal, User
from db.seed import public_sample_users, public_signal_quotes
from schemas.admin import (
    CategoryCount,
    ClassifiedByCounts,
    CompetitorMention,
    DataLabelCounts,
    InsightSummary,
    RoutineCounts,
    SegmentFilter,
    SignalItem,
    SignalList,
    WeeklyDelta,
)
from schemas.common import SIGNAL_CATEGORIES

HOLD_KINDS = ("HOLD", "REJECT")
SAMPLE_QUOTES = 3
_CAT_ORDER = {c: i for i, c in enumerate(SIGNAL_CATEGORIES)}

# 점검용 공개 API 와 미션 2단계가 쓰는 기본 대상: 미국, 선크림 첫 구매자
SUNSCREEN_FIRST_TIME = SegmentFilter(country="US", category="SUNSCREEN", first_time_buyer=True)


@dataclass(frozen=True)
class _Sig:
    id: str
    user_id: str
    alias: str
    kind: str
    category: str
    classified_by: str
    competitor_id: str | None
    compare_basis: str | None
    product_id: str | None
    text_original: str
    lang: str
    created_at: datetime
    data_label: str | None


def _user_conditions(segment: SegmentFilter) -> list:
    conds = [User.role == "USER", Consent.marketing.is_(True)]
    if segment.country:
        conds.append(User.country == segment.country)
    if segment.first_time_buyer is not None:
        if segment.category:
            has = User.first_time_categories.contains([segment.category])
        else:
            has = func.jsonb_array_length(User.first_time_categories) > 0  # 비어 있지 않은 목록
        conds.append(has if segment.first_time_buyer else or_(User.first_time_categories.is_(None), not_(has)))
    if segment.owns_category:
        conds.append(
            exists().where(
                RoutineItem.user_id == User.id,
                RoutineItem.category == segment.owns_category,
                or_(RoutineItem.status.is_(None), RoutineItem.status != "STOPPED"),
            )
        )
    return conds


def _period_signals(db: Session, segment: SegmentFilter, since: datetime, *, samples_only: bool = False) -> list[_Sig]:
    stmt = (
        select(
            Signal.id, Signal.user_id, User.alias, Signal.kind, Signal.category, Signal.classified_by,
            Signal.competitor_id, Signal.compare_basis, Signal.product_id, literal("") if samples_only else Signal.text_original,
            Signal.lang, Signal.created_at, Signal.data_label,
        )
        .join(User, User.id == Signal.user_id)
        .join(Consent, Consent.user_id == User.id)
        # 보류·반려만 센다. 추천에서 상품을 고른 기록(ACCEPT)은 사유 집계에 넣지 않는다(docs/03 5절)
        .where(and_(*_user_conditions(segment)), Signal.created_at >= since, Signal.kind.in_(HOLD_KINDS))
    )
    if samples_only:
        quotes = public_signal_quotes()
        stmt = stmt.where(User.id.in_(public_sample_users()), User.data_label == "SAMPLE",
                          User.is_demo.is_(False), Signal.source == "SEED",
                          Signal.data_label == "SAMPLE", Signal.id.in_(quotes))
        return [replace(_Sig(*row), text_original=quotes[row.id]) for row in db.execute(stmt)]
    return [_Sig(*row) for row in db.execute(stmt)]


def _latest_hold(signals: list[_Sig]) -> dict[str, _Sig]:
    latest: dict[str, _Sig] = {}
    for s in signals:
        if s.kind not in HOLD_KINDS:
            continue
        cur = latest.get(s.user_id)
        if cur is None or (s.created_at, s.id) > (cur.created_at, cur.id):
            latest[s.user_id] = s
    return latest


def _scope(db: Session, segment: SegmentFilter, weeks: int, now: datetime, *,
           samples_only: bool = False) -> tuple[list[_Sig], dict[str, _Sig]]:
    """기간 안의 신호와 사용자별 대표 신호. signalCategories 가 있으면 대표 신호의 사유로 사용자를 거른다."""
    since = now - timedelta(weeks=weeks)
    signals = _period_signals(db, segment, since, samples_only=samples_only)
    latest = _latest_hold(signals)
    if segment.signal_categories:
        allowed = set(segment.signal_categories)
        users = {uid for uid, s in latest.items() if s.category in allowed}
        signals = [s for s in signals if s.user_id in users]
        latest = {uid: s for uid, s in latest.items() if uid in users}
    return signals, latest


def summarize(db: Session, segment: SegmentFilter, weeks: int = 4, now: datetime | None = None, *,
              samples_only: bool = False) -> InsightSummary:
    now = now or datetime.now(timezone.utc)
    signals, latest = _scope(db, segment, weeks, now, samples_only=samples_only)
    users = {s.user_id for s in signals}
    denominator = len(users)

    # 사유별: 사용자마다 대표 신호 하나
    by_cat: dict[str, list[_Sig]] = defaultdict(list)
    for s in latest.values():
        by_cat[s.category].append(s)
    by_category = []
    for cat, rows in sorted(by_cat.items(), key=lambda kv: (-len(kv[1]), _CAT_ORDER.get(kv[0], 99))):
        rows.sort(key=lambda s: (s.created_at, s.id), reverse=True)
        by_category.append(CategoryCount(
            category=cat,
            count=len(rows),
            share=round(len(rows) / denominator, 4) if denominator else 0.0,
            sample_quotes=[s.text_original for s in rows[:SAMPLE_QUOTES]],
        ))

    classified = Counter(s.classified_by for s in signals)

    # 루틴: 분모에 든 사용자 기준
    owns_moist: set[str] = set()
    layering: set[str] = set()
    if users:
        routine = db.execute(
            select(RoutineItem.user_id, RoutineItem.category, RoutineItem.slot).where(
                RoutineItem.user_id.in_(users),
                or_(RoutineItem.status.is_(None), RoutineItem.status != "STOPPED"),
            )
        ).all()
        for uid, category, slot in routine:
            if category == "MOISTURIZER":
                owns_moist.add(uid)
            if category in ("TREATMENT", "EYE_CARE") and slot in ("AM", "BOTH"):
                layering.add(uid)

    # 비교 대상: 경쟁사마다 언급한 사용자 수와 가장 많이 든 비교 기준
    mention_users: dict[str, set[str]] = defaultdict(set)
    bases: dict[str, Counter] = defaultdict(Counter)
    for s in signals:
        if s.competitor_id:
            mention_users[s.competitor_id].add(s.user_id)
            if s.compare_basis:
                bases[s.competitor_id][s.compare_basis] += 1
    names = {}
    if mention_users:
        names = dict(db.execute(select(Competitor.id, Competitor.name).where(Competitor.id.in_(mention_users))).all())
    mentions = []
    for cid, uids in sorted(mention_users.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        top = sorted(bases[cid].items(), key=lambda kv: (-kv[1], kv[0]))
        fields = {"competitor_id": cid, "name": names.get(cid, ""), "count": len(uids)}
        mentions.append(CompetitorMention(**fields, top_basis=top[0][0] if top else None))

    # 지난주와 이번 주: 보류·반려 신호의 건수
    week_ago, two_weeks_ago = now - timedelta(days=7), now - timedelta(days=14)
    this_week: Counter = Counter()
    last_week: Counter = Counter()
    for s in signals:
        if s.kind not in HOLD_KINDS:
            continue
        if s.created_at >= week_ago:
            this_week[s.category] += 1
        elif s.created_at >= two_weeks_ago:
            last_week[s.category] += 1
    delta_cats = [c.category for c in by_category]
    delta_cats += sorted((set(this_week) | set(last_week)) - set(delta_cats), key=lambda c: _CAT_ORDER.get(c, 99))
    weekly = [WeeklyDelta(category=c, this_week=this_week[c], last_week=last_week[c]) for c in delta_cats]

    labels = Counter(s.data_label for s in signals)
    return InsightSummary(
        segment=segment,
        denominator=denominator,
        by_category=by_category,
        classified_by=ClassifiedByCounts(
            model=classified.get("MODEL", 0), rule=classified.get("RULE", 0), admin=classified.get("ADMIN", 0)
        ),
        routine=RoutineCounts(owns_moisturizer=len(owns_moist), layers_before_sunscreen=len(layering)),
        competitor_mentions=mentions,
        weekly_delta=weekly,
        insights=[],
        data_labels=DataLabelCounts(real=labels.get("REAL", 0), sample=labels.get("SAMPLE", 0)),
    )


def list_signals(
    db: Session,
    segment: SegmentFilter,
    weeks: int = 4,
    signal_category: str | None = None,
    page: int = 1,
    size: int = 20,
    now: datetime | None = None,
) -> SignalList:
    now = now or datetime.now(timezone.utc)
    signals, _ = _scope(db, segment, weeks, now)
    if signal_category:
        signals = [s for s in signals if s.category == signal_category]
    signals.sort(key=lambda s: (s.created_at, s.id), reverse=True)
    total = len(signals)
    chunk = signals[(page - 1) * size: page * size]

    product_ids = {s.product_id for s in chunk if s.product_id}
    competitor_ids = {s.competitor_id for s in chunk if s.competitor_id}
    products = dict(db.execute(select(Product.id, Product.name).where(Product.id.in_(product_ids))).all()) if product_ids else {}
    competitors = (
        dict(db.execute(select(Competitor.id, Competitor.name).where(Competitor.id.in_(competitor_ids))).all())
        if competitor_ids else {}
    )
    items = [
        SignalItem(
            id=s.id,
            user_alias=s.alias or "",
            kind=s.kind,
            text_original=s.text_original,
            lang=s.lang,
            category=s.category,
            classified_by=s.classified_by,
            product_name=products.get(s.product_id) if s.product_id else None,
            competitor_name=competitors.get(s.competitor_id) if s.competitor_id else None,
            created_at=s.created_at.astimezone(timezone.utc).isoformat(),
            data_label=s.data_label,
        )
        for s in chunk
    ]
    return SignalList(items=items, total=total)


def reclassify_signal(db: Session, signal_id: str, category: str, actor_id: str) -> SignalItem:
    """관리자가 사유 분류를 고친다(docs/05 2절, T-15). classified_by=ADMIN, audit_logs 한 줄."""
    from core.errors import ApiError
    from core.ids import new_id
    from db.models import AuditLog

    signal = db.scalar(select(Signal).join(User, User.id == Signal.user_id)
                       .join(Consent, Consent.user_id == User.id)
                       .where(Signal.id == signal_id, Signal.kind.in_(HOLD_KINDS), *_user_conditions(SegmentFilter()))
                       .with_for_update(of=[Consent, Signal]))
    if signal is None:
        raise ApiError(404, "NOT_FOUND", "신호를 찾을 수 없습니다.")
    before = {"category": signal.category, "classifiedBy": signal.classified_by}
    signal.category = category
    signal.classified_by = "ADMIN"
    db.add(AuditLog(id=new_id("aud"), actor_id=actor_id, action="SIGNAL_RECLASSIFY", entity="signal",
                    entity_id=signal.id, detail={"before": before, "after": {"category": category}}))
    db.flush()
    user = db.get(User, signal.user_id)
    product = db.get(Product, signal.product_id) if signal.product_id else None
    competitor = db.get(Competitor, signal.competitor_id) if signal.competitor_id else None
    return SignalItem(
        id=signal.id, user_alias=(user.alias if user else "") or "", kind=signal.kind,
        text_original=signal.text_original or "", lang=signal.lang or "", category=signal.category,
        classified_by=signal.classified_by, product_name=product.name if product else None,
        competitor_name=competitor.name if competitor else None,
        created_at=signal.created_at.astimezone(timezone.utc).isoformat(), data_label=signal.data_label,
    )
