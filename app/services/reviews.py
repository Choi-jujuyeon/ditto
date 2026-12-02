"""후기 검색과 근거 후기 고르기. 기준: docs/06 7절, docs/04 7절·8절.

검색(`search_reviews`, docs/06 7절의 순서):
1. 질의 문장 = Twin의 확인된 기준 요약 + 지금 쓰는 제품의 카테고리와 제형 + 사용자의 질문(`build_query`).
2. 상품 ID로 거른 뒤, 그 상품의 후기에 모두 임베딩이 있고 질의 임베딩을 만들 수 있으면 pgvector 코사인 거리로
   20건(VECTOR). 아니면 `reviewer_attrs` 겹침 수와 낱말 점수로 20건(KEYWORD). 두 경로는 이 함수 하나 뒤에 있다.
3. `used_with`에 내 루틴의 카테고리가 있는 후기를 따로 5건까지 더한다.
`limit=None`이면 그 상품의 후기를 모두 검색 순서대로 돌려준다(직접 조합 후기가 있는지 같은 코드 확인용).

`find_evidence`는 이 검색으로 후보를 받아 근거 수준과 일치 조건을 붙인다. Twin Test와 Twin Pick, 맞춤 후기가
모두 이 함수들을 부른다. Twin Test 결과 구조는 바꾸지 않았다.

근거 수준(코드):
- DIRECT_COMBO: 후기의 used_with 에 같이 쓸 제품(내 루틴의 그 상품)의 ID가 있다.
- SIMILAR_COMBO: used_with 의 카테고리가 같이 쓸 제품과 같고, 제형을 알 수 있으면 제형도 같다.
  used_with 에 상품 ID가 없어 제형을 알 수 없으면 카테고리만 같아도 SIMILAR_COMBO 로 본다.
- PRODUCT_REVIEW: 그 상품의 후기지만 같이 쓴 내용이 없다(또는 같이 쓸 제품을 주지 않았다).

후기에 적히지 않은 작성자 특성은 추측하지 않는다. 일치·불일치는 reviewer_attrs 에 있는 값으로만 정한다.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Iterable, Literal

from sqlalchemy import case, func, literal, or_, select
from sqlalchemy.orm import Session

from ai.embeddings import embed_texts, embedding_available
from ai.guards import normalize_text, quote_in_source
from ai.tasks.match_reviews import HINTS, pick_key_sentence
from db.models import Product, Review, TwinCriterion
from schemas.reco import KeyQuote, MatchedReview, ReviewTag, UsedWith
from services.twin import josa


def _with(name: str) -> str:
    return josa(name, "과", "와")

LEVEL_RANK = {"DIRECT_COMBO": 0, "SIMILAR_COMBO": 1, "PRODUCT_REVIEW": 2}
SEARCH_LIMIT = 20   # docs/06 7절 3번
ROUTINE_EXTRA = 5   # used_with 에 내 루틴의 카테고리가 있는 후기를 따로 더하는 수
SearchMode = Literal["VECTOR", "KEYWORD"]

# 제형을 비슷한 무리로 묶는다(SIMILAR_COMBO 와 texture 기준 대조에 쓴다)
TEXTURE_CLASS = {
    "light": "light", "gel": "light", "watery": "light", "milky": "light", "liquid": "light",
    "light_cream": "moist", "gel_cream": "moist", "moist": "moist",
    "rich": "rich",
}

_ATTR_LABELS = {
    ("skinType", "dry"): "건성", ("skinType", "oily"): "지성", ("skinType", "combination"): "복합성",
    ("skinType", "normal"): "중성", ("texturePref", "light"): "가벼운 제형 선호",
    ("texturePref", "moist"): "촉촉한 제형 선호", ("texturePref", "rich"): "진한 제형 선호",
    ("layersDaily", True): "매일 겹쳐 바름", ("layersDaily", False): "한 제품만 바름",
    ("scentPref", "unscented"): "무향 선호", ("scentPref", "scented"): "향 선호",
}
# 핵심 문장을 고를 때 찾는 낱말 (규칙 대체 match_reviews 와 같은 표)
_HINTS = HINTS
_QUERY_WORDS = {
    ("skinType", "dry"): "건성 dry", ("skinType", "oily"): "지성 oily", ("skinType", "combination"): "복합성 combination",
    ("skinType", "normal"): "중성 normal", ("texturePref", "light"): "가벼운 light", ("texturePref", "moist"): "촉촉 moist",
    ("texturePref", "rich"): "꾸덕 rich", ("layersDaily", True): "매일 겹쳐 바름 layering", ("layersDaily", False): "한 제품만 바름",
    ("scentPref", "unscented"): "무향 향이 없 unscented fragrance",
}
_CATEGORY_QUERY = {
    "SUNSCREEN": "선크림 sunscreen", "MOISTURIZER": "수분크림 moisturizer", "TREATMENT": "트리트먼트 treatment",
    "EYE_CARE": "아이 케어 eye care", "MASK": "마스크 mask", "SERUM": "세럼 serum", "TONER": "토너 toner",
    "CLEANSER": "클렌저 cleanser",
}


@dataclass(frozen=True)
class Partner:
    """같이 쓸 제품: 루틴 항목이나 테스트에서 고른 상품."""

    product_id: str | None
    category: str
    texture: str | None
    name: str
    in_routine: bool = True


@dataclass
class ReviewEvidence:
    review: Review
    level: str
    partner: Partner | None
    matched: list[tuple[str, str]] = field(default_factory=list)
    unmatched: list[tuple[str, str]] = field(default_factory=list)
    quote: str = ""
    quote_verified: bool = False


def twin_attrs(criteria: Iterable[TwinCriterion]) -> dict[str, object]:
    """Twin 기준을 후기 작성자 특성의 낱말로 옮긴다. 후기와 같은 낱말을 쓴다(docs/03 5절)."""
    attrs: dict[str, object] = {}
    for c in criteria:
        if c.condition:
            continue
        if c.key == "skin_type":
            attrs["skinType"] = c.value
        elif c.key == "texture":
            attrs["texturePref"] = c.value
        elif c.key == "layering_frequency":
            attrs["layersDaily"] = c.value == "daily"
        elif c.key == "avoid_ingredient" and str(c.value).casefold() in ("fragrance", "parfum", "향료"):
            attrs["scentPref"] = "unscented"
    return attrs


def _attr_label(key: str, value: object) -> str:
    return _ATTR_LABELS.get((key, value), f"{key}: {value}")


def compare_attrs(attrs: dict[str, object], reviewer: dict | None) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    matched, unmatched = [], []
    reviewer = reviewer or {}
    for key, mine in attrs.items():
        if key not in reviewer:
            continue
        theirs = reviewer[key]
        if theirs == mine:
            matched.append((key, _attr_label(key, theirs)))
        else:
            unmatched.append((key, _attr_label(key, theirs)))
    return matched, unmatched


def _texture_class(texture: str | None) -> str | None:
    return TEXTURE_CLASS.get(texture or "") if texture else None


def combo_level(review: Review, partners: list[Partner], products: dict[str, Product]) -> tuple[str, Partner | None, dict | None]:
    """(근거 수준, 맞은 같이 쓸 제품, 맞은 used_with 한 칸)."""
    best: tuple[str, Partner | None, dict | None] = ("PRODUCT_REVIEW", None, None)
    for used in review.used_with or []:
        for partner in partners:
            if partner.product_id and used.get("productId") == partner.product_id:
                return "DIRECT_COMBO", partner, used
            if used.get("category") != partner.category or best[0] == "SIMILAR_COMBO":
                continue
            other = products.get(used.get("productId") or "")
            theirs = _texture_class(other.texture) if other else None
            mine = _texture_class(partner.texture)
            if theirs is None or mine is None or theirs == mine:
                best = ("SIMILAR_COMBO", partner, used)
    return best


def pick_quote(review: Review, used: dict | None, matched: list[tuple[str, str]]) -> str:
    used_texts = [used["text"]] if used and used.get("text") else []
    return pick_key_sentence(review.text_original or "", used_texts, [k for k, _ in matched])


# ---------------------------------------------------------------- 검색 (docs/06 7절)


@dataclass
class ReviewSearch:
    reviews: list[Review]
    mode: SearchMode
    query: str

    def rank(self) -> dict[str, int]:
        return {r.id: i for i, r in enumerate(self.reviews)}


def build_query(attrs: dict[str, object], partners: Iterable[Partner] = (), question: str | None = None) -> str:
    """질의 문장: 확인된 기준 요약 + 지금 쓰는 제품의 카테고리와 제형 + 사용자의 질문."""
    parts = [_QUERY_WORDS.get((k, v), "") for k, v in attrs.items()]
    for p in partners:
        parts.append(_CATEGORY_QUERY.get(p.category, ""))
        if p.texture:
            parts.append(p.texture)
    if question and question.strip():
        parts.append(question.strip())
    return " ".join(x for x in parts if x)


# 같은 질의를 여러 번 임베딩하지 않는다(추천 한 번에 상품마다 같은 질의로 검색한다)
_QUERY_CACHE: "OrderedDict[str, list[float]]" = OrderedDict()
_QUERY_CACHE_LOCK = threading.Lock()
_QUERY_CACHE_SIZE = 256


def _query_vector(query: str) -> list[float] | None:
    with _QUERY_CACHE_LOCK:
        if query in _QUERY_CACHE:
            _QUERY_CACHE.move_to_end(query)
            return _QUERY_CACHE[query]
    vectors = embed_texts([query])
    if not vectors:
        return None
    with _QUERY_CACHE_LOCK:
        _QUERY_CACHE[query] = vectors[0]
        while len(_QUERY_CACHE) > _QUERY_CACHE_SIZE:
            _QUERY_CACHE.popitem(last=False)
    return vectors[0]


def clear_query_cache() -> None:
    with _QUERY_CACHE_LOCK:
        _QUERY_CACHE.clear()


def _query_terms(query: str) -> list[str]:
    return [t for t in dict.fromkeys(normalize_text(query).split()) if len(t) >= 2]


def search_reviews(
    db: Session,
    product_id: str,
    *,
    attrs: dict[str, object],
    query: str,
    routine_categories: Iterable[str] = (),
    limit: int | None = SEARCH_LIMIT,
    extra: int = ROUTINE_EXTRA,
    combo_only: bool = False,
    partner_ids: Iterable[str] = (),
) -> ReviewSearch:
    """Rank inside PostgreSQL and materialize only the requested evidence."""
    categories = set(routine_categories)
    combo = [Review.used_with.contains([{"category": c}]) for c in categories]
    combo += [Review.used_with.contains([{"productId": pid}]) for pid in partner_ids]
    filters = [Review.product_id == product_id, Review.text_original.is_not(None),
               Review.source.is_distinct_from("KAGGLE_ARCHIVE")]
    if combo_only:
        if not combo:
            return ReviewSearch(reviews=[], mode="KEYWORD", query=query)
        filters.append(or_(*combo))
    stmt = select(Review).where(*filters)
    mode: SearchMode = "KEYWORD"
    vector = None
    if limit is not None and query and embedding_available():
        total, embedded = db.execute(
            select(func.count(Review.id), func.count(Review.embedding)).where(*filters)
        ).one()
        if total and total == embedded:
            vector = _query_vector(query)
    if vector is not None:
        stmt = stmt.order_by(Review.embedding.cosine_distance(vector), Review.id)
        mode = "VECTOR"
    else:
        overlap = sum((case((Review.reviewer_attrs.contains({k: v}), 1), else_=0)
                       for k, v in attrs.items()), literal(0))
        words = sum((case((func.strpos(func.lower(Review.text_original), term) > 0, 1), else_=0)
                     for term in _query_terms(query)), literal(0))
        stmt = stmt.order_by(overlap.desc(), words.desc(), Review.rating.desc().nullslast(), Review.id)
    picked = list(db.scalars(stmt.limit(limit)))
    if limit is not None and combo and extra > 0 and len(picked) == limit:
        remaining = stmt.where(or_(*combo), Review.id.not_in([r.id for r in picked])).limit(extra)
        picked.extend(db.scalars(remaining))
    return ReviewSearch(reviews=picked, mode=mode, query=query)


def evaluate(review: Review, attrs: dict[str, object], partners: list[Partner], products: dict[str, Product]) -> ReviewEvidence:
    level, partner, used = combo_level(review, partners, products) if partners else ("PRODUCT_REVIEW", None, None)
    matched, unmatched = compare_attrs(attrs, review.reviewer_attrs)
    quote = pick_quote(review, used, matched)
    verified = bool(quote) and quote_in_source(quote, review.text_original or "")
    return ReviewEvidence(review=review, level=level, partner=partner, matched=matched,
                          unmatched=unmatched, quote=quote if verified else "", quote_verified=verified)


def used_products(db: Session, reviews: Iterable[Review]) -> dict[str, Product]:
    used_ids = {u.get("productId") for r in reviews for u in (r.used_with or []) if u.get("productId")}
    return {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(used_ids)))} if used_ids else {}


def find_evidence(
    db: Session,
    product_id: str,
    *,
    criteria: Iterable[TwinCriterion] = (),
    partners: Iterable[Partner] = (),
    limit: int = 5,
    levels: Iterable[str] | None = None,
    question: str | None = None,
) -> list[ReviewEvidence]:
    """상품의 후기 중 근거로 쓸 것을 고른다. 후보는 `search_reviews`가 낸다.

    정렬: 근거 수준(직접 조합 > 유사 조합 > 개별 상품) → 일치한 작성자 특성 수 → 불일치 수(적은 쪽) → 검색 순서.
    `levels`를 주거나 `limit=0`이면 그 상품의 후기를 모두 본다(있는지 없는지를 코드로 확인하는 호출).
    인용문(quote)은 원문 대조를 통과한 것만 채운다.
    """
    partners = list(partners)
    attrs = twin_attrs(criteria)
    wanted = set(levels) if levels is not None else None
    complete = wanted is not None or not limit
    search = search_reviews(
        db, product_id, attrs=attrs, query=build_query(attrs, partners, question),
        routine_categories={p.category for p in partners}, limit=None if complete else SEARCH_LIMIT,
        combo_only=bool(wanted and "PRODUCT_REVIEW" not in wanted),
        partner_ids=[p.product_id for p in partners if p.product_id],
    )
    rank = search.rank()
    products = used_products(db, search.reviews)

    found: list[ReviewEvidence] = []
    for review in search.reviews:
        ev = evaluate(review, attrs, partners, products)
        if wanted is not None and ev.level not in wanted:
            continue
        found.append(ev)
    found.sort(key=lambda e: (LEVEL_RANK.get(e.level, 9), -len(e.matched), len(e.unmatched), rank[e.review.id]))
    return found[:limit] if limit else found


def matched_review(ev: ReviewEvidence, *, routine_categories: set[str], locale: str | None = None) -> MatchedReview:
    """ReviewEvidence → docs/04 7절의 MatchedReview."""
    r = ev.review
    translated = None
    if locale and r.lang != locale and isinstance(r.text_translated, dict):
        translated = r.text_translated.get(locale)
    matched = [ReviewTag(key=_criterion_key(k), label=label) for k, label in ev.matched]
    if ev.level in ("DIRECT_COMBO", "SIMILAR_COMBO") and ev.partner is not None:
        matched.append(ReviewTag(key="routine", label=f"{_with(ev.partner.name)} 같이 씀"))
    return MatchedReview(
        review_id=r.id,
        lang=r.lang if r.lang in ("ko", "en") else "und",
        original_text=r.text_original or "",
        translated_text=translated,
        rating=r.rating,
        matched=matched,
        unmatched=[ReviewTag(key=_criterion_key(k), label=label) for k, label in ev.unmatched],
        key_quote=KeyQuote(text=ev.quote, verified=ev.quote_verified),
        used_with=[
            UsedWith(category=u.get("category"), text=u.get("text", ""),
                     is_in_my_routine=u.get("category") in routine_categories)
            for u in (r.used_with or []) if u.get("category")
        ],
        source=r.source or "",
        data_label=r.data_label or "SAMPLE",
    )


_KEY_OF_ATTR = {"skinType": "skin_type", "texturePref": "texture", "layersDaily": "layering_frequency",
                "scentPref": "avoid_ingredient"}


def _criterion_key(attr: str) -> str:
    return _KEY_OF_ATTR.get(attr, "other")
