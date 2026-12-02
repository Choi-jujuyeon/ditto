"""Twin Review: 같은 상품에서 나와 조건이 비슷한 사람의 후기. 기준: docs/04 7절, docs/06 3절·7절.

1. 검색(services/reviews.search_reviews): 20건 + 내 루틴의 카테고리와 같이 쓴 후기 5건까지.
2. 코드가 후보마다 일치·불일치 조건을 정한다(reviewer_attrs 와 used_with 에 적힌 것만).
3. `match_reviews`가 Twin과 가까운 순서와 핵심 문장을 고른다. 핵심 문장은 원문 대조를 통과한 것만 내보낸다.
4. 순서(코드): 일치 조건 수 → "도움이 됐어요" 표시 → 불일치 수(적은 쪽) → match_reviews 의 순서.
5. 사용자 locale 과 언어가 다른 후기는 `translate`로 옮기고 모델 번역만 `reviews.text_translated`에 저장해 다시 쓴다.
   규칙 대체(번역 안 됨)면 translatedText 를 비운다.
- 일치 조건이 2개 이상인 후보가 3건 미만이면 insufficient=true. 지어내서 채우지 않는다.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.consents import allows_personalization

from ai.client import run_task
from ai.guards import quote_in_source
from ai.tasks.match_reviews import ATTR_KEYS, MatchReviewsInput, MatchReviewsOutput, ReviewCandidate, pick_key_sentence
from ai.tasks.translate import TranslateInput, TranslateOutput
from ai.trace import Trace
from core.errors import ApiError
from core.language import request_language
from core.ids import new_id
from db.models import Review, ReviewFeedback, User
from services.products import catalog_product
from schemas.common import AiMeta
from schemas.reco import KeyQuote
from schemas.review import MatchedReviewList
from services.fit import owned_categories, routine_partners
from services.reviews import (
    ReviewEvidence,
    build_query,
    evaluate,
    matched_review,
    search_reviews,
    twin_attrs,
    used_products,
)
from services.routine import routine_rows
from services.twin import criteria_for_user, value_label

INSUFFICIENT_MIN_MATCHED = 2
INSUFFICIENT_MIN_REVIEWS = 3
MODEL_CANDIDATES_MIN = 8   # match_reviews 에 넘기는 후보 수(limit*2 와 이 값 중 큰 쪽)
MODEL_TEXT_CHARS = 1200    # 후보 하나의 글을 이만큼만 넘긴다(인용문 대조는 원문 전체로 한다)


def _locale(user: User) -> str:
    return request_language.get() or ("ko" if user.locale == "ko" else "en")


def _helpful_scores(db: Session, user: User, review_ids: list[str]) -> dict[str, int]:
    rows = db.scalars(
        select(ReviewFeedback)
        .where(ReviewFeedback.user_id == user.id, ReviewFeedback.review_id.in_(review_ids))
        .order_by(ReviewFeedback.created_at)
    )
    return {r.review_id: (1 if r.helpful else -1) for r in rows}


def _routine_texts(ev: ReviewEvidence, partner_categories: set[str]) -> list[str]:
    if ev.level not in ("DIRECT_COMBO", "SIMILAR_COMBO"):
        return []
    return [u.get("text", "") for u in (ev.review.used_with or [])
            if u.get("category") in partner_categories and u.get("text")]


def _translate(db: Session, review: Review, locale: str, trace: Trace, metas: list[AiMeta]) -> None:
    """locale 과 다른 언어의 후기를 옮긴다. 모델 번역만 저장한다(다시 쓴다)."""
    if not review.text_original or review.lang not in ("en", "ko") or review.lang == locale:
        return
    cache = dict(review.text_translated or {})
    if cache.get(locale):
        return
    out, meta = run_task(
        "translate",
        TranslateInput(text=review.text_original[:4000], source_lang="ko" if review.lang == "ko" else "en",
                       target_lang=locale),
        TranslateOutput,
        trace=trace,
    )
    metas.append(meta)
    if meta.mode == "MODEL":
        cache[locale] = out.translated
        review.text_translated = cache  # 새 dict 를 넣어야 JSONB 변경이 저장된다


def matched_reviews(db: Session, user: User, product_id: str, *, limit: int = 5,
                    question: str | None = None) -> MatchedReviewList:
    product = catalog_product(db, product_id)
    if product is None:
        raise ApiError(404, "NOT_FOUND", "상품을 찾을 수 없어요.")
    trace = Trace(agent="twin_review", owner_id=user.id)
    personalize = allows_personalization(db, user.id)
    criteria = criteria_for_user(db, user) if personalize else []
    routine = routine_rows(db, user.id) if personalize else []
    owned = owned_categories(criteria, routine)
    partners = [p for p in routine_partners(db, routine) if p.category != product.category]
    partner_categories = {p.category for p in partners}
    attrs = twin_attrs(criteria)
    locale = _locale(user)

    with trace.step("tool", "find_reviews") as s:
        search = search_reviews(db, product.id, attrs=attrs, query=build_query(attrs, partners, question),
                                routine_categories=owned - {product.category})
        products = used_products(db, search.reviews)
        evidences = [evaluate(r, attrs, partners, products) for r in search.reviews]
        s["outputSummary"] = f"mode={search.mode}, 후보 {len(evidences)}건"

    candidates = [
        ReviewCandidate(
            review_id=ev.review.id,
            text=(ev.review.text_original or "")[:4000],
            code_matched_keys=[ATTR_KEYS.get(k, "other") for k, _ in ev.matched],
            code_unmatched_keys=[ATTR_KEYS.get(k, "other") for k, _ in ev.unmatched],
            routine_texts=_routine_texts(ev, partner_categories),
        )
        for ev in evidences
    ]
    labels = [value_label(c.key, c.value) for c in criteria if c.key != "owned_category"]
    by_id = {ev.review.id: ev for ev in evidences}
    search_rank = search.rank()
    helpful = _helpful_scores(db, user, list(by_id)) if personalize else {}

    # 모델에는 코드 순서(일치 수 → 도움 표시 → 불일치 수 → 검색 순위)의 상위 몇 건만, 글은 앞부분만 넘긴다.
    # 최종 순서의 앞 세 기준이 코드 값이라 나머지 후보는 모델 순서 없이도 그 뒤에 선다(핵심 문장은 규칙으로).
    def pre_order(c: ReviewCandidate) -> tuple:
        matched = len(c.code_matched_keys) + (1 if c.routine_texts else 0)
        return (-matched, -helpful.get(c.review_id, 0), len(c.code_unmatched_keys), search_rank.get(c.review_id, 0))

    model_candidates = [c.model_copy(update={"text": c.text[:MODEL_TEXT_CHARS]})
                        for c in sorted(candidates, key=pre_order)[:max(limit * 2, MODEL_CANDIDATES_MIN)]]
    metas: list[AiMeta] = []
    out, meta = run_task(
        "match_reviews",
        MatchReviewsInput(twin_labels=labels, routine_categories=sorted(owned), question=question,
                          lang=locale, candidates=model_candidates),
        MatchReviewsOutput,
        trace=trace,
    )
    metas.append(meta)

    cand_by_id = {c.review_id: c for c in candidates}
    position = {m.review_id: i for i, m in enumerate(out.matches)}
    model_quote = {m.review_id: m.key_quote for m in out.matches}

    items = []
    for rid, ev in by_id.items():
        c = cand_by_id[rid]
        text = ev.review.text_original or ""
        quote = model_quote.get(rid) or ""
        if not quote or not quote_in_source(quote, text):
            quote = pick_key_sentence(text, c.routine_texts, c.code_matched_keys)
        verified = bool(quote) and quote_in_source(quote, text)
        mr = matched_review(ev, routine_categories=owned, locale=None)
        mr = mr.model_copy(update={"key_quote": KeyQuote(text=quote if verified else "", verified=verified)})
        items.append((mr, rid))

    def order(entry) -> tuple:
        mr, rid = entry
        return (-len(mr.matched), -helpful.get(rid, 0), len(mr.unmatched),
                position.get(rid, len(position) + search_rank.get(rid, 0)))

    items.sort(key=order)
    strong = sum(1 for mr, _ in items if len(mr.matched) >= INSUFFICIENT_MIN_MATCHED)

    picked = []
    for mr, rid in items[:limit]:
        review = by_id[rid].review
        _translate(db, review, locale, trace, metas)
        translated = None
        if review.lang != locale and isinstance(review.text_translated, dict):
            translated = review.text_translated.get(locale)
        picked.append(mr.model_copy(update={"translated_text": translated}))
    db.flush()
    trace.finish()

    model_ok = all(m.mode == "MODEL" for m in metas)
    ai = AiMeta(
        task="+".join(dict.fromkeys(m.task for m in metas)),
        mode="MODEL" if model_ok else "FALLBACK_RULE",
        model=metas[0].model if model_ok else None,
        latency_ms=sum(m.latency_ms for m in metas),
        trace_id=trace.id,
    )
    return MatchedReviewList(items=picked, insufficient=strong < INSUFFICIENT_MIN_REVIEWS,
                             total_candidates=len(items), ai=ai)


def mark_helpful(db: Session, user: User, product_id: str, review_id: str, helpful: bool) -> None:
    review = db.get(Review, review_id)
    if catalog_product(db, product_id) is None or review is None or review.product_id != product_id or review.source == "KAGGLE_ARCHIVE":
        raise ApiError(404, "NOT_FOUND", "후기를 찾을 수 없어요.")
    row = db.scalar(select(ReviewFeedback).where(ReviewFeedback.user_id == user.id,
                                                 ReviewFeedback.review_id == review_id))
    if row is None:
        db.add(ReviewFeedback(id=new_id("rfb"), user_id=user.id, review_id=review_id, helpful=helpful))
    else:
        row.helpful = helpful
    db.flush()
