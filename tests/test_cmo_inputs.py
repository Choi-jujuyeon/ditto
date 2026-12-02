import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from cmo_inputs import SourceError, baseline_panel_allowed, dashboard, evaluation_inputs, evaluation_trend


NOW = "2026-11-29T10:00:00+09:00"
BRIEF = {"category": "sun-care", "market": "KR", "featureTags": ["lightweight", "hydration"],
         "targetAudience": "가벼운 제형을 찾는 직장인"}


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.file = Path(self.directory.name, "feeds.json")
        env = patch.dict(os.environ, {"CMO_DATA_FILE": str(self.file), "CMO_DEMO_DATA": "0"})
        env.start()
        self.addCleanup(env.stop)
        self.coverage = {
            "source": "검증용 원천", "market": "KR", "coverageFrom": "2026-09-01",
            "coverageTo": "2026-11-28", "asOf": "2026-11-29T08:00:00+09:00",
        }

    def write(self, **feeds):
        self.file.write_text(json.dumps(feeds, ensure_ascii=False), encoding="utf-8")

    def card(self, *, brand="brand-a", start=28, end=28, category="sun-care"):
        return dashboard(brand, date(2026, 11, start), date(2026, 11, end),
                         "KR", category, [], now=NOW)

    def test_sales_refunds_are_deduplicated_and_booked_at_source_cutoff(self):
        adjusted = {"adjustmentId": "refund", "units": 1, "merchandiseAmount": "12.15",
                    "recordedAt": "2026-11-29T07:59:00+09:00"}
        later = {**adjusted, "adjustmentId": "later", "recordedAt": "2026-11-29T09:01:00+09:00"}
        order = {"orderId": "o1", "paidAt": "2026-11-27T15:00:00Z", "units": 2,
                 "merchandiseAmount": "24.30", "adjustments": [adjusted, adjusted, later]}
        sales = {**self.coverage, "brandId": "brand-a", "currency": "USD",
                 "orders": [order, order, {**order, "orderId": "previous", "paidAt": "2026-11-27T14:59:00Z"}]}
        self.write(sales=[sales, {**sales, "brandId": "brand-b", "orders": []}])
        self.assertEqual(self.card()["sales"]["metrics"], {"paidOrderCount": 1, "netUnits": 1,
                         "netMerchandiseRevenue": 12.15, "currency": "USD"})
        self.assertEqual(self.card(brand="brand-b")["sales"]["metrics"]["paidOrderCount"], 0)
        self.assertEqual(self.card(brand="unknown")["sales"]["status"], "not_connected")

    def test_unique_reviews_joint_tags_change_and_frozen_recalculation(self):
        def record(rid, day, tags, category="sun-care"):
            return {"reviewId": rid, "date": f"2026-11-{day}", "category": category, "tags": tags}

        trend = {**self.coverage, "tagLabels": {"hydration": "보습", "lightweight": "가벼움", "x": "기타"},
                 "reviews": [record("prior", 27, ["x"]), record("one", 28, ["lightweight", "hydration"]),
                             record("one", 28, ["hydration"]), record("two", 28, ["x"]),
                             record("other-category", 28, ["hydration"], "lip")]}
        self.write(trends=[trend])
        card = self.card()["trends"]
        self.assertEqual(card["taggedReviewCount"], 2)
        hydration = next(tag for tag in card["topTags"] if tag["tagId"] == "hydration")
        self.assertEqual(hydration["mentionCount"], 1)
        self.assertEqual(hydration["priorShareDeltaPp"], 50)
        period = evaluation_inputs("brand-a", BRIEF, NOW)["trend"]
        report = evaluation_trend(period, BRIEF)
        self.assertEqual((report["matchedUniqueReviews"], report["eligibleTaggedReviews"]), (1, 3))
        self.write()
        self.assertEqual(evaluation_trend(period, {**BRIEF, "featureTags": ["x"]})["score"], 66.7)
        self.assertEqual(evaluation_trend(period, {**BRIEF, "featureTags": ["z"]})["reason"], "unsupported_tags")

    def test_missing_coverage_empty_denominator_and_measured_zero_are_distinct(self):
        trend = {**self.coverage, "tagLabels": {"x": "기타", "hydration": "보습", "lightweight": "가벼움"},
                 "reviews": [{"reviewId": "one", "date": "2026-11-28", "category": "sun-care", "tags": ["x"]}]}
        self.write(trends=[trend])
        period = evaluation_inputs("brand-a", BRIEF, NOW)["trend"]
        self.assertEqual(evaluation_trend(period, BRIEF)["score"], 0)
        self.write(trends=[{**trend, "missingDays": ["2026-11-28"]}])
        self.assertEqual(self.card()["trends"]["reason"], "incomplete_period")
        self.write(trends=[{**trend, "reviews": []}])
        self.assertEqual(self.card()["trends"]["reason"], "no_tagged_reviews")
        self.write(trends=[{**trend, "reviews": "damaged"}],
                   sales=[{**self.coverage, "currency": "KRW", "brandId": "brand-a", "orders": []}])
        self.assertEqual(self.card()["sales"]["status"], "available")
        self.assertEqual(self.card()["trends"]["reason"], "source_error")
        with self.assertRaises(SourceError):
            evaluation_inputs("brand-a", BRIEF, NOW)

    def test_panel_only_contains_matching_consented_pseudonymous_profiles(self):
        profile = {"agentId": "real-supplier-key", "confirmed": True, "consent": True, "brandIds": ["brand-a"],
                   "markets": ["KR"], "categories": ["sun-care"], "audienceTags": ["직장인", "가벼운"],
                   "preferredTags": ["hydration"], "privateEmail": "private@example.invalid"}
        changes = [{"confirmed": False}, {"consent": False}, {"brandIds": ["brand-b"]}, {"markets": ["US"]},
                   {"categories": ["lip"]}, {"audienceTags": ["학생"]}]
        agents = [profile] + [{**profile, "agentId": f"p{i}", **chg} for i, chg in enumerate(changes)]
        self.write(panel={"asOf": NOW, "agents": agents})
        source = evaluation_inputs("brand-a", BRIEF, NOW)
        self.assertEqual(len(source["agents"]), 1)
        self.assertNotIn("supplier-key", json.dumps(source))
        self.assertNotIn("private@example", json.dumps(source))
        self.assertEqual(evaluation_inputs("brand-a", {**BRIEF, "targetAudience": "60대 직장인"}, NOW)["agents"], [])

    def test_demo_explicit_and_real_source_takes_precedence(self):
        os.environ["CMO_DEMO_DATA"] = "1"
        self.write()
        self.assertEqual(self.card(brand="brand-demo")["sales"]["status"], "not_connected")
        os.environ.pop("CMO_DATA_FILE")
        self.assertEqual(self.card(brand="brand-demo")["sales"]["status"], "available")
        self.assertEqual(self.card(brand="brand-a")["sales"]["status"], "not_connected")
        s = evaluation_inputs("brand-demo", {**BRIEF, "targetAudience": "전체"}, NOW)
        self.assertEqual(len(s["agents"]), 12)
        self.assertEqual(s["sourceMode"], "demo")
        os.environ["CMO_DEMO_DATA"] = "0"
        self.assertEqual(evaluation_inputs("brand-demo", BRIEF, NOW)["sourceMode"], "empty")

    def test_baseline_rechecks_consent_without_resampling_or_replacing_profiles(self):
        member = {"agentId": "baseline", "confirmed": True, "consent": True, "brandIds": ["brand-a"],
                  "markets": ["KR"], "categories": ["sun-care"], "audienceTags": ["직장인", "가벼운"],
                  "preferredTags": ["hydration"]}
        self.write(panel={"asOf": NOW, "agents": [member]})
        original = evaluation_inputs("brand-a", BRIEF, NOW)
        self.assertEqual(len(original["agents"]), 1)
        # A current first-time sample cannot stand in for an authorization lookup.
        others = [{**member, "agentId": str(i)} for i in range(51)]
        edited = {**member, "preferredTags": ["long_wear"], "audienceTags": ["다른 관심사"]}
        self.write(panel={"asOf": NOW, "agents": [edited, *others]})
        fresh = evaluation_inputs("brand-a", BRIEF, NOW)
        self.assertEqual(len(fresh["agents"]), 50)
        self.assertNotIn(original["agents"][0]["agentId"], [p["agentId"] for p in fresh["agents"]])
        self.assertTrue(baseline_panel_allowed("brand-a", BRIEF, original, NOW))
        self.assertEqual(original["agents"][0]["preferredTags"], ["hydration"])
        for change in [{"confirmed": False}, {"consent": False}, {"brandIds": ["other"]},
                       {"markets": ["US"]}, {"categories": ["lip"]}]:
            with self.subTest(change=change):
                self.write(panel={"asOf": NOW, "agents": [{**member, **change}, *others]})
                self.assertFalse(baseline_panel_allowed("brand-a", BRIEF, original, NOW))
        self.write(panel={"asOf": NOW, "agents": others})
        self.assertFalse(baseline_panel_allowed("brand-a", BRIEF, original, NOW))
        self.write()
        self.assertFalse(baseline_panel_allowed("brand-a", BRIEF, original, NOW))
        self.write(panel={"asOf": NOW, "agents": None})
        with self.assertRaises(SourceError):
            baseline_panel_allowed("brand-a", BRIEF, original, NOW)
        os.environ.pop("CMO_DATA_FILE")
        self.assertFalse(baseline_panel_allowed("brand-a", BRIEF, original, NOW))
