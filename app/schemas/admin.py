"""ADMIN API 요청과 응답. 기준: docs/05-API-명세서-ADMIN.md 1절, 2절, 9절.

관리자 응답에는 사용자의 이메일, 이름, ID를 넣지 않는다. 사람은 userAlias(U-0001)로만 가리킨다.
"""

from pydantic import Field

from schemas.common import ApiModel, PlainModel, ClassifiedBy, DataLabel, ProductCategory, SignalCategory, SignalKind


class AdminLoginRequest(PlainModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class AdminBrief(ApiModel):
    id: str
    display_name: str


class AdminAuthResponse(ApiModel):
    token: str
    admin: AdminBrief


class SegmentFilter(ApiModel):
    """대상 조건 (docs/03 4-1절). 값이 null이면 그 조건은 쓰지 않는다."""

    country: str | None = None
    category: ProductCategory | None = None
    first_time_buyer: bool | None = None
    owns_category: ProductCategory | None = None
    signal_categories: list[SignalCategory] | None = None


class CategoryCount(ApiModel):
    category: SignalCategory
    count: int
    share: float
    sample_quotes: list[str]


class ClassifiedByCounts(ApiModel):
    model: int
    rule: int
    admin: int


class RoutineCounts(ApiModel):
    owns_moisturizer: int
    layers_before_sunscreen: int


class CompetitorMention(ApiModel):
    competitor_id: str
    name: str
    count: int
    top_basis: str | None = None


class WeeklyDelta(ApiModel):
    category: SignalCategory
    this_week: int
    last_week: int


class SupportingCount(ApiModel):
    label: str
    value: int


class Insight(ApiModel):
    text: str
    supporting_counts: list[SupportingCount]


class DataLabelCounts(ApiModel):
    real: int
    sample: int


class InsightSummary(ApiModel):
    # M1: insights 는 빈 목록이고 ai 는 넣지 않는다 (docs/작업지시/M1-자료와-로그인.md)
    segment: SegmentFilter
    denominator: int
    by_category: list[CategoryCount]
    classified_by: ClassifiedByCounts
    routine: RoutineCounts
    competitor_mentions: list[CompetitorMention]
    weekly_delta: list[WeeklyDelta]
    insights: list[Insight]
    data_labels: DataLabelCounts


class SignalItem(ApiModel):
    id: str
    user_alias: str
    kind: SignalKind
    text_original: str
    lang: str
    text_translated: str | None = None
    category: SignalCategory
    classified_by: ClassifiedBy
    product_name: str | None = None
    competitor_name: str | None = None
    created_at: str
    data_label: DataLabel


class SignalList(ApiModel):
    items: list[SignalItem]
    total: int


class ResetResult(ApiModel):
    ok: bool
