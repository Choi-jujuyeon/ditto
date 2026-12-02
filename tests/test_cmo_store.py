from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from cmo_store import Store, StoreError


def draft(idea):
    return {"brief": {"workingName": idea, "market": "KR", "category": "sun-care",
                      "featureTags": ["hydration"], "targetAudience": "daily",
                      "valueProposition": "moisturizing"},
            "missingFields": [], "clarifyingQuestions": []}


def snapshot(brief, accepted_at, baseline):
    return {"policyVersion": "v1"}, baseline or {"agents": ["private-agent"], "asOf": accepted_at}


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "cmo.db"
        self.store = Store(self.path)

    def create(self, key="create", word="gel"):
        return self.store.create_proposal("brand", key, {"ideaText": word}, draft)

    def confirm(self):
        proposal = self.create()
        proposal_id = proposal["proposalId"]
        self.store.update_brief("brand", proposal_id, 1, True, proposal["brief"], [], [])
        return proposal_id

    def start(self, proposal_id, key="run", **extra):
        return self.store.start_evaluation("brand", proposal_id, key,
                                           {"proposalVersion": 2, **extra}, snapshot)

    def test_duplicate_requests_racing_create_one_proposal_and_replay_initial_receipt(self):
        rendezvous = Barrier(2)

        def make(idea):
            rendezvous.wait(timeout=5)
            return draft(idea)

        def submit(_):
            return Store(self.path).create_proposal("brand", "key", {"ideaText": "sun"}, make)

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(submit, range(2))
        self.assertEqual(first, second)
        self.store.update_brief("brand", first["proposalId"], 1, True, first["brief"], [], [])
        self.assertEqual(self.create("key", "sun"), first)
        with self.assertRaises(StoreError) as error:
            self.create("key", "other")
        self.assertEqual(error.exception.code, "IDEMPOTENCY_CONFLICT")
        self.assertEqual(len(self.store.list_proposals("brand")["items"]), 1)

    def test_atomic_version_check_and_brand_bound_pagination(self):
        proposal = self.create()
        rendezvous = Barrier(2)

        def edit(_):
            rendezvous.wait(timeout=5)
            try:
                self.store.update_brief("brand", proposal["proposalId"], 1, True, proposal["brief"], [], [])
            except StoreError as exc:
                return exc.code
            return "ok"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(edit, range(2)), ["ok", "VERSION_CONFLICT"])
        self.create("two", "cream")
        cursor = self.store.list_proposals("brand", limit=1)["nextCursor"]
        self.assertEqual(self.store.list_proposals("brand", limit=1, cursor=cursor)["items"][0]["version"], 2)
        for brand, status in [("someone-else", None), ("brand", "confirmed")]:
            with self.assertRaises(StoreError) as err:
                self.store.list_proposals(brand, status, cursor=cursor)
            self.assertEqual(err.exception.status, 422)
        with self.assertRaises(StoreError) as err:
            self.store.get_proposal("another", proposal["proposalId"])
        self.assertEqual(err.exception.status, 404)

    def test_evaluation_recovery_fences_abandoned_worker_and_preserves_history(self):
        proposal_id = self.confirm()
        receipt = self.start(proposal_id)
        with self.assertRaises(StoreError) as err:
            self.start(proposal_id, "second")
        self.assertEqual(err.exception.code, "ACTIVE_EVALUATION")
        with patch("cmo_store.time.time", return_value=100):
            old_job = self.store.claim_job(lease_seconds=5)
        restarted = Store(self.path)
        with patch("cmo_store.time.time", return_value=106):
            new_job = restarted.claim_job()
        self.assertEqual(old_job["inputs"], new_job["inputs"])
        report = {**new_job["report"], "status": "completed", "finishedAt": receipt["acceptedAt"]}
        eid = receipt["evaluationId"]
        self.assertFalse(self.store.finish_job(eid, old_job["leaseToken"], report))
        private = {"answers": {"private-agent": {"rating": 4}}}
        self.assertTrue(restarted.finish_job(eid, new_job["leaseToken"], report, private))
        self.assertEqual(restarted.get_evaluation("brand", proposal_id, eid), report)
        for brand, pid in [("other", proposal_id), ("brand", "missing")]:
            with self.assertRaises(StoreError) as err:
                restarted.get_evaluation(brand, pid, eid)
            self.assertEqual(err.exception.status, 404)
        previous = self.store.get_proposal("brand", proposal_id)
        after = {**previous["brief"], "valueProposition": "updated"}
        self.store.update_brief("brand", proposal_id, 2, True, after, [], [])
        self.assertEqual(self.start(proposal_id), receipt)
        self.assertEqual(previous["evaluations"][0]["evaluationId"], eid)
        self.store.start_evaluation("brand", proposal_id, "updated",
                                    {"proposalVersion": 3, "baselineEvaluationId": eid}, snapshot)
        comparison = self.store.claim_job()
        self.assertEqual(comparison["inputs"], old_job["inputs"])
        self.assertEqual(comparison["baseline"]["privateResult"], private)
        self.assertEqual(comparison["report"]["snapshots"]["brief"], after)
        self.assertNotIn("private-agent", str(self.store.get_evaluation("brand", proposal_id, eid)))

    def test_failed_callbacks_do_not_poison_retries(self):
        def broken(*args):
            raise RuntimeError("offline")

        with self.assertRaises(RuntimeError):
            self.store.create_proposal("brand", "create", {"ideaText": "gel"}, broken)
        proposal_id = self.confirm()
        with self.assertRaises(RuntimeError):
            self.store.start_evaluation("brand", proposal_id, "run", {"proposalVersion": 2}, broken)
        self.assertIsNone(self.store.claim_job())
        self.assertEqual(self.start(proposal_id)["status"], "queued")

    def test_parallel_evaluation_keys_share_one_active_slot(self):
        proposal_id = self.confirm()
        rendezvous = Barrier(2)

        def capture(*args):
            rendezvous.wait(timeout=5)
            return snapshot(*args)

        def submit(key):
            try:
                receipt = self.store.start_evaluation("brand", proposal_id, key,
                                                      {"proposalVersion": 2}, capture)
                return receipt["status"]
            except StoreError as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertCountEqual(workers.map(submit, ("one", "two")), ["queued", "ACTIVE_EVALUATION"])

    def test_paired_comparison_requires_unchanged_price(self):
        proposal_id = self.confirm()
        receipt = self.start(proposal_id)
        job = self.store.claim_job()
        report = {**job["report"], "status": "completed", "finishedAt": receipt["acceptedAt"]}
        self.store.finish_job(receipt["evaluationId"], job["leaseToken"], report)
        updated = {**report["snapshots"]["brief"], "price": {"amount": 19000, "currency": "KRW"}}
        self.store.update_brief("brand", proposal_id, 2, True, updated, [], [])
        with self.assertRaises(StoreError) as err:
            self.store.start_evaluation("brand", proposal_id, "paired",
                {"proposalVersion": 3, "baselineEvaluationId": receipt["evaluationId"]}, snapshot)
        self.assertEqual(err.exception.code, "BASELINE_INCOMPATIBLE")
        self.assertEqual(self.store.start_evaluation(
            "brand", proposal_id, "new", {"proposalVersion": 3}, snapshot)["status"], "queued")

    def test_policy_upgrade_preserves_history_and_requires_fresh_baseline(self):
        from cmo_api import EvaluationWorker
        from cmo_evaluation import POLICY_VERSION

        proposal_id = self.confirm()
        prior_id = self.start(proposal_id)["evaluationId"]
        job = self.store.claim_job()
        prior = {**job["report"], "status": "completed"}
        self.store.finish_job(prior_id, job["leaseToken"], prior)

        def current(brief, timestamp, inputs):
            return {"policyVersion": POLICY_VERSION}, inputs or {}

        with self.assertRaises(StoreError) as error:
            self.store.start_evaluation("brand", proposal_id, "paired",
                {"proposalVersion": 2, "baselineEvaluationId": prior_id}, current)
        self.assertEqual(error.exception.code, "BASELINE_INCOMPATIBLE")
        self.assertEqual(self.store.get_evaluation("brand", proposal_id, prior_id), prior)

        queued_id = self.start(proposal_id, "queued-before-upgrade")["evaluationId"]
        EvaluationWorker(self.store)._run(self.store.claim_job())
        failed = self.store.get_evaluation("brand", proposal_id, queued_id)
        self.assertEqual(failed["failure"]["code"], "SCORING_POLICY_CHANGED")
        self.assertTrue(failed["failure"]["retryable"])
        self.assertIsNone(failed["totalScore"])
        self.assertEqual(self.store.start_evaluation("brand", proposal_id, "fresh",
            {"proposalVersion": 2}, current)["status"], "queued")
