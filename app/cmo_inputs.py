"""Read immutable, normalized supplier snapshots for CMO analytics.

CMO_DATA_FILE points to one JSON object: sales (list of SalesFeed), trends (list
of ReviewFeed), and panel (PanelFeed). Published coverage is inclusive, KST, and
complete except dates listed in missingDays. A producer should replace the file
atomically. The models below document the input fields; money excludes shipping.
The demo uses only generated records, enabled explicitly for brand-demo.
"""

import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field, StrictBool, ValidationError


KST = timezone(timedelta(hours=9), "Asia/Seoul")
DAY = timedelta(days=1)
PANEL_LIMIT = 50
TAG_LABELS = {
    "lightweight": "가벼운 사용감", "hydration": "보습감", "non_greasy": "산뜻한 사용감",
    "low_scent": "향이 없거나 약함", "low_stickiness": "끈적임이 적음",
    "no_white_cast": "백탁이 적음", "low_irritation": "자극이 적음",
    "fast_absorption": "빠른 흡수", "no_pilling": "밀림이 적음", "long_wear": "지속력",
    "blendability": "고르게 펴 바르기 쉬움", "high_coverage": "높은 커버력",
    "color_payoff": "선명한 발색", "frizz_control": "부스스함이 적음",
    "detangling": "엉킴을 풀기 쉬움", "ease_of_use": "사용 편의성", "value_for_money": "가격 대비 만족",
}
Name = Annotated[str, Field(min_length=1, max_length=300)]
Identifier = Annotated[str, Field(min_length=1, max_length=96)]
Money = Annotated[Decimal, Field(ge=0, allow_inf_nan=False, max_digits=20, decimal_places=4)]
Units = Annotated[int, Field(ge=0, strict=True)]
Market = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class SourceError(Exception):
    """The configured source cannot currently be consumed."""


class Coverage(BaseModel):
    source: Name
    asOf: AwareDatetime
    coverageFrom: date
    coverageTo: date
    missingDays: set[date] = Field(default_factory=set)

    def covers(self, start: date, end: date, as_of: datetime) -> bool:
        return (
            self.coverageFrom <= start <= end <= self.coverageTo
            and self.asOf <= as_of
            and end < self.asOf.astimezone(KST).date()
            and not any(start <= gap <= end for gap in self.missingDays)
        )


class Adjustment(BaseModel):
    adjustmentId: Identifier
    recordedAt: AwareDatetime
    units: Units
    merchandiseAmount: Money


class Order(BaseModel):
    orderId: Identifier
    paidAt: AwareDatetime
    units: Units
    merchandiseAmount: Money
    adjustments: list[Adjustment] = Field(default_factory=list)


class SalesFeed(Coverage):
    brandId: Identifier
    market: Market
    currency: Currency
    orders: list[Order]


class Review(BaseModel):
    reviewId: Identifier  # Canonical review-event ID shared by duplicate listings.
    date: date
    category: Name
    tags: list[Identifier]


class ReviewFeed(Coverage):
    market: Market
    tagLabels: dict[Identifier, Name]
    reviews: list[Review]


class Budget(BaseModel):
    amount: Money
    currency: Currency


class AgentProfile(BaseModel):
    agentId: Identifier
    brandIds: list[Identifier]  # An explicit "*" permits all onboarded brands.
    confirmed: StrictBool
    consent: StrictBool  # Explicit participation in brand research.
    markets: list[Market]
    categories: list[Name]
    audienceTags: list[Name]
    preferredTags: list[Identifier] = Field(default_factory=list)
    avoidedTags: list[Identifier] = Field(default_factory=list)
    requiredTags: list[Identifier] = Field(default_factory=list)
    budget: Budget | None = None


class PanelFeed(BaseModel):
    asOf: AwareDatetime
    agents: list[AgentProfile]


def _snapshot_id(kind, value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return kind + "-" + hashlib.sha256(encoded.encode()).hexdigest()[:24]


def _kst(value=None):
    if value is None:
        return datetime.now(KST)
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError("An explicit timezone is required")
    return value.astimezone(KST)


def _load(brand_id, now):
    path = os.environ.get("CMO_DATA_FILE")
    if path:
        try:
            with Path(path).open(encoding="utf-8-sig") as stream:
                data = json.load(stream)
            if not isinstance(data, dict):
                raise ValueError("Invalid source document")
        except (OSError, ValueError) as exc:
            raise SourceError("집계 원천 파일을 읽을 수 없습니다.") from exc
        return data, "configured"
    if os.environ.get("CMO_DEMO_DATA") == "1" and brand_id == "brand-demo":
        return _demo_data(now), "demo"
    return {}, "empty"


def _feed(data, key, model, **scope):
    rows = data.get(key, [])
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise SourceError("집계 원천 목록이 올바르지 않습니다.")
    matched = [row for row in rows if all(row.get(k) == v for k, v in scope.items())]
    if not matched:
        return None
    if len(matched) != 1:
        raise SourceError("같은 범위의 원천 스냅샷이 중복됐습니다.")
    return model.model_validate(matched[0])


def _unique(rows, field):
    result = {}
    for row in rows:
        key = getattr(row, field)
        if key in result and row != result[key]:
            raise SourceError("하나의 원천 식별자에 서로 다른 기록이 있습니다.")
        result[key] = row
    return result.values()


def _sales(feed, start, end, now):
    result = {"status": "not_connected", "source": None, "asOf": None, "metrics": None}
    if feed is None:
        return result
    result.update(status="unavailable", source=feed.source, asOf=feed.asOf.isoformat())
    if not feed.covers(start, end, now):
        return result
    count, units, amount = 0, 0, Decimal(0)
    for order in _unique(feed.orders, "orderId"):
        if not start <= order.paidAt.astimezone(KST).date() <= end:
            continue
        remaining_units, remaining_amount = order.units, order.merchandiseAmount
        for adjustment in _unique(order.adjustments, "adjustmentId"):
            if adjustment.recordedAt <= feed.asOf:
                remaining_units -= adjustment.units
                remaining_amount -= adjustment.merchandiseAmount
        if remaining_units < 0 or remaining_amount < 0:
            raise SourceError("환불 합계가 결제 내역을 초과합니다.")
        count += 1
        units += remaining_units
        amount += remaining_amount
    result.update(status="available", metrics={
        "paidOrderCount": count, "netUnits": units, "netMerchandiseRevenue": float(amount),
        "currency": feed.currency,
    })
    return result


def _tag_groups(feed, start, end, category):
    reviews = defaultdict(set)
    for record in feed.reviews:
        if start <= record.date <= end and (category is None or record.category == category):
            reviews[record.reviewId].update(t for t in record.tags if t in feed.tagLabels)
    return Counter(tuple(sorted(tags)) for tags in reviews.values() if tags)


def _period(feed, start, end, market, category, now):
    window = {"from": start.isoformat(), "to": end.isoformat(), "timezone": "Asia/Seoul"}
    result = {"market": market, "category": category, "window": window, "reason": "missing_source",
              "tagLabels": {}, "knownTags": [], "counts": []}
    if feed is None:
        return result
    result.update(tagLabels=feed.tagLabels, knownTags=sorted(feed.tagLabels))
    if not feed.covers(start, end, now):
        result["reason"] = "incomplete_window"
        return result
    groups = _tag_groups(feed, start, end, category)
    result.update(reason=None if groups else "no_tagged_reviews",
                  counts=[{"tags": list(tags), "count": count} for tags, count in sorted(groups.items())])
    return result


def _trend_id(feed, period):
    if feed is None:
        return None
    return _snapshot_id("trend", [feed.source, feed.asOf.isoformat(), period])


def _mentions(groups):
    counts = Counter()
    for group in groups:
        for tag in group["tags"]:
            counts[tag] += group["count"]
    return counts


def _pct(value):
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _dashboard_trends(feed, start, end, market, category, now):
    current = _period(feed, start, end, market, category, now)
    reason = {"missing_source": "no_source", "incomplete_window": "incomplete_period"}.get(
        current["reason"], current["reason"])
    result = {
        "status": "unavailable", "market": market, "category": category,
        "source": feed.source if feed else None, "asOf": feed.asOf.isoformat() if feed else None,
        "snapshotId": _trend_id(feed, current), "coverageFrom": feed.coverageFrom.isoformat() if feed else None,
        "coverageTo": feed.coverageTo.isoformat() if feed else None, "taggedReviewCount": None,
        "topTags": None, "reason": reason,
    }
    if reason:
        return result
    length = end.toordinal() - start.toordinal() + 1
    prior_groups = []
    if start.toordinal() > length:
        previous = _period(feed, start - timedelta(days=length), start - DAY, market, category, now)
        prior_groups = previous["counts"]
    denominator = sum(group["count"] for group in current["counts"])
    prior_total = sum(group["count"] for group in prior_groups)
    counts, prior = _mentions(current["counts"]), _mentions(prior_groups)
    top = []
    for tag in sorted(counts, key=lambda t: (-counts[t], t))[:10]:
        share = Decimal(100) * counts[tag] / denominator
        delta = share - Decimal(100) * prior[tag] / prior_total if prior_total else None
        top.append({"tagId": tag, "label": feed.tagLabels[tag], "mentionCount": counts[tag],
                    "mentionSharePct": _pct(share), "priorShareDeltaPp": _pct(delta) if delta is not None else None})
    result.update(status="available", taggedReviewCount=denominator, topTags=top)
    return result


def dashboard(brand_id, start, end, market, category, recent_proposals, *, now=None):
    """Build dashboard data; recent_proposals must be supplied in tenant-scoped update order."""
    if start > end:
        raise ValueError("시작일은 종료일보다 늦을 수 없습니다.")
    now = _kst(now)
    try:
        data, _ = _load(brand_id, now)
    except SourceError:
        data = {"sales": None, "trends": None}
    try:
        feed = _feed(data, "sales", SalesFeed, brandId=brand_id, market=market)
        sales = _sales(feed, start, end, now)
    except (SourceError, ValidationError):
        sales = {"status": "unavailable", "source": None, "asOf": None, "metrics": None}
    try:
        feed = _feed(data, "trends", ReviewFeed, market=market)
        trends = _dashboard_trends(feed, start, end, market, category, now)
    except (SourceError, ValidationError):
        trends = _dashboard_trends(None, start, end, market, category, now)
        trends["reason"] = "source_error"
    return {"brandId": brand_id, "period": {"from": start.isoformat(), "to": end.isoformat(),
            "timezone": "Asia/Seoul", "market": market}, "sales": sales, "trends": trends,
            "recentProposals": recent_proposals[:5]}


def _normalized(s):
    return re.sub(r"[\s_-]+", "", s).casefold()


def _audience_scope(target, eligible, category, market):
    """Match declared audience descriptors; category or market alone cannot satisfy a qualifier."""
    target = _normalized(target)
    generic = {"전체", "모든사용자", "전체사용자", "전체소비자", "일반소비자", "일반사용자",
               "소비자", "사용자", "모두", "일반", "대중", "all", "everyone", "allusers"}
    scope = {_normalized(category), _normalized(market)}
    if category == "sun-care":
        scope.update({"선케어", "선크림", "sunscreen"})
    if market == "KR":
        scope.update({"국내", "한국"})
    broad = target in generic or target in scope or any(
        target == name + suffix for name in scope for suffix in ("사용자", "소비자", "관심소비자", "고객"))
    labels = {tag for profile in eligible for tag in map(_normalized, profile.audienceTags)}
    criteria = {tag for tag in labels - generic - scope if tag and tag in target}
    # A stated age group must be present even if some other descriptor (e.g. 직장인) matches.
    criteria.update(re.findall(r"\d{1,2}대", target))
    return broad, criteria


def _authorized_profiles(feed, brand_id, brief):
    return [p for p in _unique(feed.agents, "agentId")
            if p.confirmed and p.consent and (brand_id in p.brandIds or "*" in p.brandIds)
            and brief["market"] in p.markets and brief["category"] in p.categories]


def _panel(raw, brand_id, brief, now):
    if raw is None:
        return [], None
    feed = PanelFeed.model_validate(raw)
    if feed.asOf > now:
        return [], None
    eligible = _authorized_profiles(feed, brand_id, brief)
    broad, criteria = _audience_scope(brief["targetAudience"], eligible, brief["category"], brief["market"])
    profiles = []
    for profile in eligible:
        if not broad and (not criteria or not criteria.issubset(map(_normalized, profile.audienceTags))):
            continue
        private = profile.model_dump(mode="json", include={
            "preferredTags", "avoidedTags", "requiredTags", "budget",
        })
        if profile.budget is not None:
            private["budget"]["amount"] = float(profile.budget.amount)
        # Keep cohort membership and raw supplier IDs out of the private job payload too.
        private["agentId"] = _snapshot_id("agent", [brand_id, profile.agentId])
        profiles.append(private)
    profiles.sort(key=lambda p: p["agentId"])
    selected = profiles[:PANEL_LIMIT]
    return selected, _snapshot_id("panel", [feed.asOf.isoformat(), selected])


def baseline_panel_allowed(brand_id, brief, original_inputs, as_of):
    """Verify every frozen participant is still authorized before starting another survey."""
    now = _kst(as_of)
    data, mode = _load(brand_id, now)
    if mode != original_inputs.get("sourceMode"):
        return False
    previous = {p["agentId"] for p in original_inputs["agents"]}
    raw = data.get("panel")
    if raw is None:
        return not previous and original_inputs.get("panelSnapshotId") is None
    try:
        feed = PanelFeed.model_validate(raw)
    except ValidationError as exc:
        raise SourceError("패널의 현재 참여 동의를 확인할 수 없습니다.") from exc
    if feed.asOf > now:
        return False
    current_ids = {_snapshot_id("agent", [brand_id, p.agentId])
                   for p in _authorized_profiles(feed, brand_id, brief)}
    return previous.issubset(current_ids)


def evaluation_inputs(brand_id, brief, as_of):
    """Freeze minimal private profiles and aggregate review counts for the evaluation worker."""
    now = _kst(as_of)
    data, mode = _load(brand_id, now)
    market, category = brief["market"], brief["category"]
    end = now.date() - DAY
    try:
        feed = _feed(data, "trends", ReviewFeed, market=market)
        period = _period(feed, end - 29 * DAY, end, market, category, now)
        agents, panel_id = _panel(data.get("panel"), brand_id, brief, now)
    except ValidationError as exc:
        raise SourceError("평가 원천의 레코드를 읽을 수 없습니다.") from exc
    return {"sourceMode": mode, "asOf": now.isoformat(), "trend": period,
            "panelSnapshotId": panel_id, "trendSnapshotId": _trend_id(feed, period), "agents": agents}


def evaluation_trend(period, brief):
    """Calculate the score for this brief using its frozen joint tag distribution."""
    tags = set(brief["featureTags"])
    reason = period["reason"]
    if period["market"] != brief["market"] or period["category"] != brief["category"]:
        reason = "incomplete_window"
    if reason is None and not tags.issubset(period["knownTags"]):
        reason = "unsupported_tags"
    total = sum(g["count"] for g in period["counts"])
    result = {"market": brief["market"], "category": brief["category"], "featureTags": brief["featureTags"],
              "eligibleTaggedReviews": None, "matchedUniqueReviews": None,
              "score": None, "dataStatus": "unavailable", "reason": reason}
    if reason:
        return result
    matched = sum(g["count"] for g in period["counts"] if tags.intersection(g["tags"]))
    result.update(eligibleTaggedReviews=total, matchedUniqueReviews=matched,
                  score=_pct(Decimal(100) * matched / total), dataStatus="available")
    return result


def _demo_data(now):
    """Generate two complete, deterministic 30-day periods of explicitly synthetic inputs."""
    day = now.date()
    cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
    coverage = {"asOf": cutoff.isoformat(), "coverageFrom": (day - 60 * DAY).isoformat(),
                "coverageTo": (day - DAY).isoformat(), "market": "KR"}
    reviews, orders = [], []
    for offset in range(1, 61):
        recorded = day - offset * DAY
        date_id = recorded.isoformat()
        features = [["hydration"], ["no_white_cast"], ["lightweight", "low_stickiness"]]
        if recorded.toordinal() % 3 == 0:
            features.append(["hydration", "lightweight"])
        for index, tags in enumerate(features):
            reviews.append({"reviewId": f"demo-{date_id}-{index}", "date": date_id,
                            "category": "sun-care", "tags": tags})
        if recorded.weekday() < 5:
            orders.append({"orderId": f"demo-{date_id}", "paidAt": date_id + "T10:00:00+09:00",
                           "units": 2, "merchandiseAmount": 36000})
    agents = []
    for i in range(12):
        everyday = ["일상", "선케어", "선크림", "한국", "국내", "sunscreen", "sun-care"]
        light = ["메이크업", "출근", "직장인", "가벼운", "가벼움", "워터젤", "끈적임", "가볍", "20대"]
        dry = ["건조", "건성", "촉촉", "보습"]
        audience = everyday + (light if i < 9 else []) + (dry if i >= 5 else [])
        preferred = (["lightweight", "low_stickiness", "fast_absorption"] if i < 5
                     else ["hydration", "lightweight"] if i < 9 else ["hydration", "no_white_cast"])
        agents.append({"agentId": f"demo-twin-{i + 1}", "brandIds": ["brand-demo"],
                       "confirmed": True, "consent": True, "markets": ["KR"], "categories": ["sun-care"],
                       "audienceTags": audience, "preferredTags": preferred,
                       "avoidedTags": ["low_scent"] if i == 3 else [],
                       "requiredTags": ["hydration"] if i >= 5 else [],
                       "budget": {"amount": 12000 + i * 2500, "currency": "KRW"}})
    return {"sales": [{**coverage, "source": "시연 데이터 · 가상 주문", "brandId": "brand-demo",
                       "currency": "KRW", "orders": orders}],
            "trends": [{**coverage, "source": "시연 데이터 · 가상 후기", "tagLabels": TAG_LABELS,
                        "reviews": reviews}],
            "panel": {"asOf": cutoff.isoformat(), "agents": agents}}
