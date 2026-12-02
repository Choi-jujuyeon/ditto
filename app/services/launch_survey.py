"""Brand research survey using native, explicitly granted Twins and historical catalog reviews."""

import os
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from secrets import SystemRandom

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import cmo_evaluation
from cmo_inputs import PANEL_LIMIT, _snapshot_id
from core.config import get_settings
from db.models import Product, Review
from schemas.launch import LaunchPlan, ProductConcept
from services.launch_survey_features import TOPICS, concept_features, profile
from services.launch_twin_response import native_respondent, public_response
from services.trends import TwinPerson


WINDOW_DAYS = 30
DATASET = "Sephora Products and Skincare Reviews (Kaggle v2)"


def _archive(db, category, cutoff, targets):
    """Aggregate topic combinations in PostgreSQL. No review text or reviewer identity is loaded."""
    submitted = Review.reviewer_attrs["submittedOn"].astext
    topics = Review.reviewer_attrs["topics"]
    scope = (Review.source == "KAGGLE", Review.data_label == "REAL", Product.category == category,
             Product.data_label == "REAL", submitted <= cutoff.isoformat())
    latest = db.scalar(select(func.max(submitted)).join_from(Review, Product, Review.product_id == Product.id)
                       .where(*scope))
    period = {"market": None, "category": category, "knownTags": sorted(TOPICS), "tagLabels": dict(TOPICS),
              "counts": [], "reason": "missing_source"}
    meta = {"reviewDataset": DATASET, "reviewScope": "historical_category_archive", "reviewMarket": None,
            "dateFrom": None, "dateTo": None, "reviewCount": 0, "reviewExamples": [],
            "reviewTopicLabels": dict(TOPICS)}
    if not latest:
        return period, meta

    start = (date.fromisoformat(latest) - timedelta(days=WINDOW_DAYS - 1)).isoformat()
    meta.update(dateFrom=start, dateTo=latest)
    buckets = db.execute(
        select(topics, func.count(), func.min(Review.id)).join_from(Review, Product, Review.product_id == Product.id)
        .where(*scope, submitted.between(start, latest)).group_by(topics)
    )
    counts = Counter()
    examples = []
    for raw_topics, count, example_id in buckets:
        meta["reviewCount"] += count
        tags = tuple(sorted(set(raw_topics).intersection(TOPICS))) if isinstance(raw_topics, list) else ()
        if tags:
            counts[tags] += count
            if targets.intersection(tags):
                examples.append(example_id)
    period["counts"] = [{"tags": list(tags), "count": count} for tags, count in sorted(counts.items())]
    period["reason"] = None
    if not counts:
        period["reason"] = "no_tagged_reviews"
    elif not targets:
        period["reason"] = "unsupported_tags"
    if examples:
        rows = db.execute(select(Review.id, Review.reviewer_attrs).where(Review.id.in_(sorted(examples)[:3]))
                          .order_by(Review.id))
        for rid, attrs in rows:
            meta["reviewExamples"].append({"reviewId": rid, "sourceFile": attrs["sourceFile"],
                                           "recordNumber": attrs["recordNumber"], "submittedOn": attrs["submittedOn"],
                                           "topics": sorted(set(attrs["topics"]).intersection(TOPICS))})
    return period, meta


def _configured_model():
    from core.isolation import in_demo_scope

    settings = get_settings()
    if in_demo_scope() or settings.llm_mode == "mock" or not settings.openai_api_key:
        return None
    return os.getenv("CMO_LLM_MODEL", settings.openai_model or "").strip() or None


def evaluate_launch_survey(db: Session, concept: ProductConcept, plan: LaunchPlan, *, brand: str,
                           people: list[TwinPerson], now: datetime | None = None) -> dict:
    """Score the already grant- and segment-filtered people from this launch transaction."""
    started_at = now or datetime.now(timezone.utc)
    label_map = {}
    features, topics, ingredients = concept_features(concept, label_map)
    eligible = sorted((person for person in people if not person.sample), key=lambda p: p.user_id)
    agents = [profile(person, _snapshot_id("agent", [brand, person.user_id]), concept.category, features, ingredients, label_map)
              for person in eligible[:PANEL_LIMIT]]
    price = {"amount": concept.price_usd, "currency": "USD"} if concept.has_price else None
    # Only categorical codes and price go to the optional model. No names, raw criteria or review text.
    brief = {"category": concept.category, "featureTags": sorted(features), "price": price, "volumeMl": concept.volume_ml,
             "featureLabels": {tag: label_map[tag] for tag in sorted(features)}}
    review_brief = {"market": None, "category": concept.category, "featureTags": sorted(topics)}
    period, metadata = _archive(db, concept.category, started_at.date(), topics)
    trend_id = _snapshot_id("trend", [period, metadata]) if metadata["reviewCount"] else None
    period["tagLabels"].update(label_map)
    source = {"asOf": started_at.isoformat(), "agents": agents, "trend": period, "trendSnapshotId": trend_id,
              "panelSnapshotId": _snapshot_id("panel", [brand, agents]) if agents else None,
              "model": _configured_model() if agents else None}
    report, ledger = cmo_evaluation.evaluate(brief, source, finished_at=source["asOf"], archive_brief=review_brief,
                                             respondent=native_respondent(label_map))
    answers = list(ledger["answers"].values())
    # Public row numbers are assigned afresh on each run; they cannot track a Twin across launches.
    SystemRandom().shuffle(answers)
    responses = [public_response(i, row) for i, row in enumerate(answers, 1)]
    modes = {row["mode"] for row in answers}
    mode = "mixed" if len(modes) > 1 else next(iter(modes), "profile_rules")
    failures = {row.get("fallback") for row in answers}
    fallback = next((x for x in ("provider_unavailable", "invalid_model_response") if x in failures), None)
    report["finishedAt"] = (now or datetime.now(timezone.utc)).isoformat()
    for item in report["evidence"]:
        item["observedAt"] = metadata["dateTo"] if item["source"] == "internal_trend" else report["finishedAt"]
    return {**report, "responses": responses, "agentMode": mode, "fallbackReason": fallback,
            "sources": {**metadata, "brand": brand, "panelCountry": plan.segment.country,
                        "eligibleTwinCount": len(eligible), "panelLimit": PANEL_LIMIT}}
