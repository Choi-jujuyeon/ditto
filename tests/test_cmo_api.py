import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import cmo_auth
import cmo_llm
from cmo_store import Store
from cmo_main import create_app


class CmoWorkflow(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.accounts = Path(temp) / "accounts.json"
        self.enterContext(patch.dict(os.environ, {"CMO_ACCOUNTS_FILE": str(self.accounts),
            "CMO_LLM_MODEL": "", "CMO_DATA_FILE": "", "CMO_DEMO_DATA": "1", "CMO_SESSION_SECRET": ""}))
        password = "sample-only-password"
        for email, brand in (("demo@example.test", "brand-demo"), ("other@example.test", "other-brand")):
            cmo_auth.provision(self.accounts, email, password, brand, "KR")
        self.client = self.enterContext(TestClient(create_app(Store(Path(temp) / "test.db"))))
        self.headers = {}
        for email in ("demo@example.test", "other@example.test"):
            resp = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
            self.assertEqual(resp.status_code, 200, resp.text)
            self.headers[email.split("@")[0]] = {"Authorization": "Bearer " + resp.json()["accessToken"]}
        self.base = "/api/v1/admin/proposals"
        self.idea = "한국 직장인을 위한 2~3만 원 가벼운 워터 젤 선크림"

    def submit(self, url, key, payload):
        return self.client.post(url, headers={**self.headers["demo"], "Idempotency-Key": key}, json=payload)

    def draft(self):
        payload = {"ideaText": self.idea}
        first = self.submit(self.base, "initial-idea", payload)
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(self.submit(self.base, "initial-idea", payload).json(), first.json())
        return first.headers["Location"], first.json()["data"]["brief"]

    def confirm(self, url, brief, version):
        result = self.client.put(url + "/brief", headers=self.headers["demo"],
            json={"expectedVersion": version, "confirm": True, "brief": brief})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()["data"]["version"]

    def run_evaluation(self, url, version, key, **extra):
        args = {"proposalVersion": version, **extra}
        receipt = self.submit(url + "/evaluations", key, args)
        self.assertEqual(receipt.status_code, 202, receipt.text)
        self.assertEqual(self.submit(url + "/evaluations", key, args).json(), receipt.json())
        location = receipt.headers["Location"]
        for _ in range(150):
            result = self.client.get(location, headers=self.headers["demo"])
            self.assertEqual(result.status_code, 200, result.text)
            report = result.json()["data"]
            if report["status"] not in ("queued", "running"):
                return location, report
            time.sleep(.03)
        self.fail("평가가 완료되지 않았습니다.")

    def test_purchase_report_and_matched_retest(self):
        url, brief = self.draft()
        self.assertEqual(brief["price"], {"minAmount": 20000, "maxAmount": 30000, "currency": "KRW"})
        version = self.confirm(url, brief, 1)
        first_url, first = self.run_evaluation(url, version, "first-eval")
        self.assertEqual(first["status"], "completed")
        self.assertEqual(first["panel"]["metric"], "purchase_intent")
        self.assertEqual(len(first["panel"]["questions"]), 3)
        evidence = {entry["evidenceId"] for entry in first["evidence"]}
        self.assertTrue(first["improvements"])
        for finding in first["explanations"] + first["improvements"]:
            self.assertTrue(set(finding["evidenceIds"]) <= evidence)
        brief["featureTags"].append("hydration")
        version = self.confirm(url, brief, version)
        _, revised = self.run_evaluation(url, version, "retry-hydration", baselineEvaluationId=first["evaluationId"])
        self.assertEqual(revised["comparison"]["baselineEvaluationId"], first["evaluationId"])
        self.assertGreaterEqual(revised["comparison"]["matchedValidCount"], 5)
        self.assertEqual(first["snapshots"]["panelSnapshotId"], revised["snapshots"]["panelSnapshotId"])
        self.assertEqual(first["snapshots"]["trendSnapshotId"], revised["snapshots"]["trendSnapshotId"])
        self.assertEqual(self.client.get(first_url, headers=self.headers["demo"]).json()["data"], first)
        self.assertEqual(self.client.get(first_url, headers=self.headers["other"]).status_code, 404)
        history = self.client.get(url, headers=self.headers["demo"]).json()["data"]["evaluations"]
        self.assertEqual(len(history), 2)

    def test_unpriced_and_no_sources(self):
        url, brief = self.draft()
        brief["price"] = None
        version = self.confirm(url, brief, 1)
        _, report = self.run_evaluation(url, version, "concept-mode")
        self.assertEqual(report["panel"]["metric"], "concept_preference")
        with patch.dict(os.environ, {"CMO_DEMO_DATA": ""}):
            _, report = self.run_evaluation(url, version, "empty-feed")
            self.assertEqual(report["status"], "insufficient_data")
            self.assertIsNone(report["totalScore"])
            self.assertTrue(report["insufficiencyReasons"])

    def test_brand_scope_and_invalid_or_duplicate_requests(self):
        self.assertEqual(self.client.get(self.base).status_code, 401)
        url, brief = self.draft()
        self.assertEqual(self.client.get(url, headers=self.headers["other"]).status_code, 404)
        self.assertEqual(self.client.get(self.base, headers=self.headers["other"]).json()["data"]["items"], [])
        self.assertEqual(self.submit(self.base, "initial-idea", {"ideaText": "다른 아이디어"}).status_code, 409)
        self.assertEqual(self.submit(url + "/evaluations", "not-ready", {"proposalVersion": 1}).status_code, 409)
        self.assertEqual(self.client.put(url + "/brief", headers=self.headers["demo"],
            json={"expectedVersion": 1, "confirm": True, "brief": {}}).status_code, 422)
        self.confirm(url, brief, 1)
        self.assertEqual(self.client.put(url + "/brief", headers=self.headers["demo"],
            json={"expectedVersion": 1, "confirm": False, "brief": brief}).status_code, 409)
        day = datetime.now(timezone(timedelta(hours=9))).date() - timedelta(days=1)
        params = {"from": str(day - timedelta(days=6)), "to": str(day)}
        endpoint = "/api/v1/admin/dashboard"
        demo = self.client.get(endpoint, headers=self.headers["demo"], params=params).json()["data"]
        self.assertEqual(demo["sales"]["status"], "available")
        self.assertTrue(demo["trends"]["topTags"])
        other = self.client.get(endpoint, headers=self.headers["other"], params=params).json()["data"]
        self.assertEqual(other["sales"]["status"], "not_connected")
        self.assertIsNone(other["sales"]["metrics"])
        self.assertIn(self.base, self.client.get("/openapi.json").json()["paths"])

    def test_provider_failure_can_be_retried(self):
        with patch.dict(os.environ, {"CMO_LLM_MODEL": "test-model"}), patch.object(
                cmo_llm, "_object", side_effect=cmo_llm.ProviderError("provider offline")):
            self.assertEqual(self.submit(self.base, "initial-idea", {"ideaText": self.idea}).status_code, 503)
            self.assertEqual(self.client.get(self.base, headers=self.headers["demo"]).json()["data"]["items"], [])
        url, brief = self.draft()
        version = self.confirm(url, brief, 1)
        with patch.dict(os.environ, {"CMO_LLM_MODEL": "test-model"}), patch.object(
                cmo_llm, "_object", side_effect=cmo_llm.ProviderError("provider offline")):
            _, failed = self.run_evaluation(url, version, "provider-failure")
        self.assertEqual(failed["status"], "failed")
        self.assertTrue(failed["failure"]["retryable"])
        _, success = self.run_evaluation(url, version, "provider-recovery")
        self.assertEqual(success["status"], "completed")

    def test_withdrawn_panel_cannot_start_paired_retest(self):
        url, brief = self.draft()
        version = self.confirm(url, brief, 1)
        _, first = self.run_evaluation(url, version, "original-panel")
        with patch.dict(os.environ, {"CMO_DEMO_DATA": ""}):
            response = self.submit(url + "/evaluations", "withdrawn-panel", {
                "proposalVersion": version, "baselineEvaluationId": first["evaluationId"]})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "BASELINE_INCOMPATIBLE")

    def test_malformed_provider_answer_is_reported_as_invalid(self):
        url, brief = self.draft()
        version = self.confirm(url, brief, 1)
        invalid = {"rating": 4, "strengthTag": ["lightweight"], "concernTag": None,
                   "changeType": "none", "reason": "가벼운 제형을 선호합니다.", "requestedChange": ""}
        with patch.dict(os.environ, {"CMO_LLM_MODEL": "test-model"}), patch.object(
                cmo_llm, "_object", return_value=invalid):
            _, failed = self.run_evaluation(url, version, "invalid-answer")
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["failure"]["code"], "AGENT_RESPONSE_INVALID")
        self.assertIsNone(failed["totalScore"])

    def test_model_survey_uses_individual_anonymous_inputs(self):
        inputs_seen = []

        def model_result(model, instructions, inputs, *, response_format=None):
            if "idea" in inputs:
                return {"market": "KR", "category": "sun-care", "targetAudience": "직장인",
                        "valueProposition": "가벼운 워터 젤 제형", "featureTags": ["lightweight"]}
            inputs_seen.append(inputs)
            return {"rating": 4, "strengthTag": "lightweight", "concernTag": None,
                    "changeType": "none", "reason": "가벼운 제형을 선호합니다.", "requestedChange": ""}

        with patch.dict(os.environ, {"CMO_LLM_MODEL": "configured-test-model"}), patch.object(
                cmo_llm, "_object", side_effect=model_result):
            url, brief = self.draft()
            version = self.confirm(url, brief, 1)
            _, report = self.run_evaluation(url, version, "model-per-agent")
        self.assertEqual(report["snapshots"]["agentMode"], "model")
        self.assertEqual(report["status"], "completed")
        self.assertEqual(len(inputs_seen), report["panel"]["invitedCount"])
        for inputs in inputs_seen:
            self.assertNotIn("agentId", inputs["profile"])
            self.assertNotIn("trend", inputs)
            self.assertEqual(len(inputs["questions"]), 3)
