from copy import deepcopy
import unittest
from unittest.mock import patch

from cmo_evaluation import _profile_response, evaluate


WHEN = "2026-11-29T10:05:00+09:00"


def profile(index, preferences, **extra):
    return {"agentId": f"private-{index}", "preferredTags": preferences, "requiredTags": [],
            "avoidedTags": [], "budget": None, "audienceTags": [], **extra}


def brief(**changes):
    return {"category": "sun-care", "market": "KR", "targetAudience": "선케어 사용자",
            "valueProposition": "가벼운 선크림", "workingName": None, "featureTags": ["lightweight"],
            "price": {"amount": 20000, "currency": "KRW"}, **changes}


def source(agents, **changes):
    return {"asOf": WHEN, "sourceMode": "demo", "panelSnapshotId": "panel-01", "trendSnapshotId": "trend-01",
            "agents": agents, "trend": {"market": "KR", "category": "sun-care", "reason": None,
                "window": {"from": "2026-10-30", "to": "2026-11-28", "timezone": "Asia/Seoul"},
                "knownTags": ["hydration", "lightweight", "low_scent"],
                "counts": [{"tags": ["lightweight", "hydration"], "count": 300}, {"tags": ["low_scent"], "count": 200}]},
            **changes}


class SurveyEngineTests(unittest.TestCase):
    def test_documented_total_uses_valid_individual_ratings_and_raw_review_overlap(self):
        profiles = [
            profile(0, ["lightweight"], budget={"amount": 10000, "currency": "KRW"}),
            *[profile(i, ["lightweight", "a", "b", "c", "d"]) for i in range(1, 3)],
            *[profile(i, ["lightweight", "hydration", "low_scent"]) for i in range(3, 8)],
            *[profile(i, ["lightweight", "hydration"]) for i in range(8, 10)],
            *[profile(i, ["unrelated"]) for i in range(10, 12)],
        ]
        result, private = evaluate(brief(featureTags=["lightweight", "hydration"]), source(profiles), finished_at=WHEN)
        self.assertEqual(result["panel"]["ratingHistogram"], [0, 1, 2, 5, 2])
        self.assertEqual(result["panel"]["refusedCount"], 2)
        self.assertEqual(result["panel"]["score"], 70)
        self.assertEqual(result["trend"]["score"], 60)
        self.assertEqual(result["totalScore"], 67)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["panel"]["metric"], "purchase_intent")
        self.assertEqual(len(result["panel"]["questions"]), 3)
        evidence_keys = {e["evidenceId"] for e in result["evidence"]}
        for item in result["improvements"] + result["explanations"]:
            self.assertTrue(set(item["evidenceIds"]) <= evidence_keys)
        for question in result["panel"]["questions"]:
            self.assertTrue(set(question["trendEvidenceIds"]) <= evidence_keys)
        self.assertNotIn("private-", str(result))
        self.assertEqual(len(private["answers"]), 12)

    def test_fifty_frozen_agents_are_scored_and_an_oversized_cohort_is_rejected(self):
        agents = [profile(i, ["lightweight"]) for i in range(50)]
        result, ledger = evaluate(brief(), source(agents), finished_at=WHEN)
        self.assertEqual(result["panel"]["invitedCount"], 50)
        self.assertEqual(result["panel"]["validCount"], 50)
        self.assertEqual(len(ledger["answers"]), 50)
        with self.assertRaisesRegex(ValueError, "Invalid frozen survey cohort"):
            evaluate(brief(), source([*agents, profile(50, ["lightweight"])]), finished_at=WHEN)

    def test_unobserved_and_observed_zero_are_distinct(self):
        profiles = [profile(i, ["hydration"]) for i in range(5)]
        inputs = source(profiles)
        inputs["trend"]["counts"] = [{"tags": ["low_scent"], "count": 9}]
        result, _ = evaluate(brief(price=None, featureTags=["hydration"]), inputs, finished_at=WHEN)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["totalScore"], 52.5)
        self.assertEqual(result["trend"]["score"], 0.0)
        self.assertEqual(result["panel"]["metric"], "concept_preference")
        inputs["trend"]["reason"] = "incomplete_window"
        result, _ = evaluate(brief(price=None, featureTags=["hydration"]), inputs, finished_at=WHEN)
        self.assertEqual(result["status"], "insufficient_data")
        self.assertEqual(result["panel"]["score"], 75)
        self.assertIsNone(result["totalScore"])
        self.assertIn("TREND_WINDOW_INCOMPLETE", result["insufficiencyReasons"])

    def test_too_few_valid_responses_leave_panel_score_empty(self):
        profiles = [profile(i, ["lightweight"]) for i in range(4)] + [profile(5, ["low_scent"])]
        result, _ = evaluate(brief(), source(profiles), finished_at=WHEN)
        self.assertEqual(result["status"], "insufficient_data")
        self.assertEqual(result["panel"]["validCount"], 4)
        self.assertEqual(result["panel"]["refusedCount"], 1)
        self.assertIsNone(result["panel"]["score"])
        self.assertEqual(result["trend"]["score"], 60)

    def test_price_range_lower_and_upper_boundaries_use_the_actual_profile_budget(self):
        budgets = [10999, 11000, 18000, 20000, 20001]
        profiles = [profile(i, ["lightweight"], budget={"amount": amount, "currency": "KRW"})
                    for i, amount in enumerate(budgets)]
        offered = brief(price={"minAmount": 11000, "maxAmount": 20000, "currency": "KRW"})
        result, private = evaluate(offered, source(profiles), finished_at=WHEN)
        self.assertEqual(result["panel"]["metric"], "purchase_intent")
        answers = list(private["answers"].values())
        self.assertEqual([answer["rating"] for answer in answers], [2, 4, 4, 4, 4])
        self.assertEqual([answer["issue"] for answer in answers], [
            ["budget_exceeded", "price"], ["conditional_price", "price"],
            ["conditional_price", "price"], None, None])
        condition = next(item for item in result["evidence"] if "가격대 중 일부만 예산에 맞음" in item["measure"])
        self.assertEqual((condition["numerator"], condition["denominator"]), (2, 5))

    def test_model_mode_is_private_and_discards_unsupported_change_claim(self):
        inputs = source([profile(i, ["lightweight"]) for i in range(5)], model="configured-model")

        def agent_answer(model, *, brief, profile, questions):
            self.assertNotIn("agentId", profile)
            self.assertNotIn("counts", str(questions))
            self.assertEqual(len(questions), 3)
            return {"rating": 4, "strengthTag": "lightweight", "concernTag": "invented",
                    "changeType": "preference_conflict", "reason": "private reasoning",
                    "requestedChange": "private feedback"}

        with patch("cmo_llm.survey_agent", side_effect=agent_answer) as provider:
            result, private = evaluate(brief(), inputs, finished_at=WHEN)
        self.assertEqual(provider.call_count, 5)
        self.assertEqual(result["panel"]["score"], 75)
        self.assertNotIn("invented", str(result))
        self.assertNotIn("private feedback", str(result))
        self.assertEqual(private["answers"]["private-0"],
                         {"rating": 4, "strength": "lightweight", "issue": None})
        self.assertNotIn("private reasoning", str(private))
        self.assertNotIn("private feedback", str(private))
        with patch("cmo_llm.survey_agent", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                evaluate(brief(), inputs, finished_at=WHEN)

    def test_retest_preserves_questions_and_compares_only_paired_valid_responses(self):
        profiles = [profile(i, ["lightweight"], requiredTags=["hydration"]) for i in range(5)]
        profiles.append(profile(5, ["hydration"]))
        inputs = source(profiles)
        old = brief()
        first, ledger = evaluate(old, inputs, finished_at=WHEN)
        first["snapshots"] = {"brief": old, "panelSnapshotId": "panel-01", "trendSnapshotId": "trend-01"}
        baseline = {"evaluationId": "eval-a", "report": first, "privateResult": ledger}
        new = brief(featureTags=["lightweight", "hydration"])
        second, _ = evaluate(new, inputs, finished_at=WHEN, baseline=baseline)
        self.assertEqual(second["panel"]["validCount"], 6)
        self.assertEqual(second["comparison"]["matchedValidCount"], 5)
        self.assertEqual(second["comparison"]["beforePanelScore"], 50.0)
        self.assertEqual(second["comparison"]["afterPanelScore"], 100.0)
        self.assertEqual(second["comparison"]["concerns"][0]["beforeCount"], 5)
        self.assertEqual(second["comparison"]["concerns"][0]["afterCount"], 0)
        self.assertIn("정보 부족", second["comparison"]["concerns"][0]["issue"])
        self.assertEqual(first["panel"]["questions"], second["panel"]["questions"])
        different = deepcopy(new)
        different["price"] = None
        changed, _ = evaluate(different, inputs, finished_at=WHEN, baseline=baseline)
        self.assertEqual(changed["comparison"]["reason"], "metric_changed")
        self.assertIsNone(changed["comparison"]["deltaPanelScore"])

    def test_profile_scores_require_independent_support(self):
        def vote(tags, preferences, **other):
            return _profile_response(brief(featureTags=tags), profile(0, preferences, **other))["rating"]

        light, moist = "lightweight", "hydration"
        self.assertEqual(vote([light], [light]), 4)
        self.assertEqual(vote([light, light], [light, light], requiredTags=[light]), 4)
        self.assertEqual(vote([light, moist], [light]), 3)
        self.assertEqual(vote([light], [light], requiredTags=[moist]), 3)
        self.assertEqual(vote([light, moist], [light, moist]), 5)
        self.assertIsNone(vote([light], [light], avoidedTags=[light]))
        self.assertIsNone(vote([light], [moist]))

    def test_model_respects_profile_contradictions_and_budget_even_with_other_concerns(self):
        light, moist = "lightweight", "hydration"
        offered = brief(featureTags=[light, moist], price={"minAmount": 10000, "maxAmount": 15000, "currency": "KRW"})
        profiles = [
            profile(0, [], avoidedTags=[moist]),
            profile(1, [light], avoidedTags=[moist]),
            profile(2, [light, moist], budget={"amount": 12000, "currency": "KRW"}),
            profile(3, [light, moist], budget={"amount": 9999, "currency": "KRW"}),
            profile(4, [light, moist]),
        ]
        model_answer = {"rating": 5, "strengthTag": moist, "concernTag": "unrelated",
                        "changeType": "missing_information", "reason": "unverified test results",
                        "requestedChange": "repeat the unrelated assay"}
        with patch("cmo_llm.survey_agent", return_value=model_answer):
            result, ledger = evaluate(offered, source(profiles, model="fixture"), finished_at=WHEN)
        answers = list(ledger["answers"].values())
        self.assertEqual([answer["rating"] for answer in answers], [2, 3, 4, 2, 5])
        self.assertIsNone(answers[0]["strength"])
        self.assertEqual(answers[1]["issue"], ["preference_conflict", moist])
        self.assertEqual(answers[4]["strength"], moist)
        for words in ("unverified test results", "unrelated assay"):
            self.assertNotIn(words, str((result, ledger)))


if __name__ == "__main__":
    unittest.main()
