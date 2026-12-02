"""M6 Dashboard와 품질 (docs/05 2절 `GET /dashboard`, 8절 `GET /quality`). LLM_MODE=mock.

- 대시보드의 수가 시드 상태에서 Consumer Insight 집계와 같다. 관리자 응답에 이메일과 사용자 ID가 없다.
- 품질: 결과 파일에 모델 값이 없으면 modelCorrect=null, 규칙 값은 채워져 있다. 확인되지 않은 정답이 있으면
  labelsReviewed=false. Twin 검증, 인용문 대조, 호출 통계는 DB에서 센다.
"""

import json
from datetime import datetime, timezone

import pytest

from conftest import admin_token, bearer, user_token
from test_market import _save_demo_change
from test_missions import _add_signal_for_a, _decide, _to_step7, sync_runner  # noqa: F401

DASH = "/api/v1/admin/dashboard"
QUALITY = "/api/v1/admin/quality"


def _no_pii(text):
    assert "usr_" not in text
    assert "@" not in text


@pytest.fixture(scope="module")
def admin_headers(client):
    return bearer(admin_token(client))


# ---------------------------------------------------------------- Dashboard


def test_dashboard_matches_insight_summary_at_seed(client, admin_headers):
    r = client.get(DASH, headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    summary = client.get("/api/v1/admin/insights/summary", headers=admin_headers).json()

    assert body["topHoldCategories"] == [{"category": c["category"], "count": c["count"]}
                                         for c in summary["byCategory"]]
    assert body["signalsLast4Weeks"] == sum(summary["classifiedBy"].values()) == 312
    assert body["dataLabels"] == summary["dataLabels"] == {"real": 0, "sample": 312}

    from db.models import Consent, User
    from db.session import session_scope

    with session_scope() as db:
        consented = (db.query(User).join(Consent, Consent.user_id == User.id)
                     .filter(User.role == "USER", Consent.marketing.is_(True)).count())
        emails = [u.email for u in db.query(User).all() if u.email]
    assert body["consentedUsers"] == consented == 314  # 집계용 312명 + 소비자 A, B
    assert body["activeExperiments"] == [] and body["recheckNotices"] == [] and body["missionsWaiting"] == []
    _no_pii(r.text)
    for email in emails:
        assert email not in r.text


def test_dashboard_needs_admin(client):
    assert client.get(DASH).status_code == 401
    assert client.get(DASH, headers=bearer(user_token(client))).status_code == 403
    assert client.get(QUALITY, headers=bearer(user_token(client))).status_code == 403


def test_dashboard_missions_experiments_and_recheck(fresh_client):
    c = fresh_client
    h = bearer(admin_token(c))
    m = _to_step7(c, h)
    mid = m["id"]
    body = c.get(DASH, headers=h).json()
    assert body["missionsWaiting"] == [{"id": mid, "goalText": m["goalText"], "stepNo": 7, "stepKey": "REVISION"}]

    _add_signal_for_a()
    _decide(c, h, mid, 7, {"action": "APPROVE"})
    m = _decide(c, h, mid, 8, {"action": "APPROVE"})
    exp_id = m["experimentId"]
    exp = c.get(f"/api/v1/admin/experiments/{exp_id}", headers=h).json()
    body = c.get(DASH, headers=h).json()
    assert body["activeExperiments"] == [{"id": exp_id, "title": exp["title"], "status": "ACTIVE",
                                          "shown": exp["counts"]["shown"], "chosen": 0, "held": 0}]
    assert body["missionsWaiting"][0]["stepNo"] == 9 and body["missionsWaiting"][0]["stepKey"] == "ROLLOUT_FEEDBACK"
    assert body["recheckNotices"] == []

    # M5: Soko Glam 의 가상 변경안을 저장하면 실험이 재검토 상태가 된다
    saved = _save_demo_change(c, h)
    assert saved["recheckedExperimentIds"] == [exp_id]
    exp = c.get(f"/api/v1/admin/experiments/{exp_id}", headers=h).json()
    r = c.get(DASH, headers=h)
    body = r.json()
    assert body["recheckNotices"] == [{"experimentId": exp_id, "summary": exp["recheck"]["reason"],
                                       "detectedAt": saved["change"]["detectedAt"]}]
    assert body["activeExperiments"][0]["status"] == "NEEDS_RECHECK"
    _no_pii(r.text)


# ---------------------------------------------------------------- 품질


def test_quality_reads_committed_results(client, admin_headers):
    r = client.get(QUALITY, headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    from services import quality

    data = json.loads(quality.RESULTS_PATH.read_text(encoding="utf-8"))
    assert body["resultsFound"] is True
    by_task = {e["task"]: e for e in body["evals"]}
    assert {"classify_signal", "extract_criteria"} <= set(by_task)
    for entry in data["tasks"]:
        item = by_task[entry["task"]]
        assert item["total"] == entry["total"]
        assert item["ruleCorrect"] == entry["rule"]["correct"]
        if entry["model"] is None:
            assert item["modelCorrect"] is None and item["misses"]["model"] is None
        assert item["labelsReviewed"] is entry["labelsReviewed"]
        assert len(item["misses"]["rule"]) == entry["total"] - entry["rule"]["correct"]
    assert body["labelsReviewed"] is all(e["labelsReviewed"] for e in body["evals"])
    measured = set(by_task) | {n["task"] for n in body["notMeasured"]}
    assert "extract_competitor_offer" in measured
    _no_pii(r.text)


def _results(tmp_path, *, model, reviewed):
    entry = {
        "task": "classify_signal", "label": "구매 보류 사유 분류", "total": 4, "reviewedCount": 4 if reviewed else 1,
        "labelsReviewed": reviewed, "dataSha256": "x" * 64,
        "rule": {"correct": 2, "ranAt": "2026-11-28T01:00:00+00:00",
                 "breakdown": [{"key": "trap", "label": "함정 문장", "total": 2, "correct": 0}],
                 "misses": [{"text": "가격은 괜찮은데 안 맞을까 봐요", "expected": "FIT_ANXIETY", "got": "PRICE"},
                            {"text": "b", "expected": "SIZE", "got": "OTHER"}]},
        "model": model,
    }
    path = tmp_path / "latest.json"
    path.write_text(json.dumps({"schema": 1, "tasks": [entry], "notMeasured": []}, ensure_ascii=False), "utf-8")
    return path


def test_quality_model_null_and_labels_not_reviewed(client, admin_headers, tmp_path, monkeypatch):
    from services import quality

    monkeypatch.setattr(quality, "RESULTS_PATH", _results(tmp_path, model=None, reviewed=False))
    body = client.get(QUALITY, headers=admin_headers).json()
    item = body["evals"][0]
    assert item["modelCorrect"] is None and item["ruleCorrect"] == 2 and item["total"] == 4
    assert item["modelRanAt"] is None and item["modelFallbackCount"] is None
    assert item["labelsReviewed"] is False and body["labelsReviewed"] is False
    assert item["breakdown"] == [{"key": "trap", "label": "함정 문장", "total": 2, "ruleCorrect": 0, "modelCorrect": None}]
    assert item["misses"]["rule"][0]["got"] == "PRICE" and item["misses"]["model"] is None
    assert body["modelName"] is None


def test_quality_with_model_values(client, admin_headers, tmp_path, monkeypatch):
    from services import quality

    model = {"correct": 3, "ranAt": "2026-11-28T02:00:00+00:00", "modelName": "some-model", "fallbackCount": 0,
             "breakdown": [{"key": "trap", "label": "함정 문장", "total": 2, "correct": 2}],
             "misses": [{"text": "b", "expected": "SIZE", "got": "PRICE"}]}
    monkeypatch.setattr(quality, "RESULTS_PATH", _results(tmp_path, model=model, reviewed=True))
    body = client.get(QUALITY, headers=admin_headers).json()
    item = body["evals"][0]
    assert item["modelCorrect"] == 3 and item["ruleCorrect"] == 2
    assert item["ranAt"] == "2026-11-28T02:00:00+00:00" and item["modelRanAt"] == "2026-11-28T02:00:00+00:00"
    assert item["breakdown"][0]["modelCorrect"] == 2
    assert item["labelsReviewed"] is True and body["labelsReviewed"] is True
    assert body["modelName"] == "some-model"


def test_quality_without_results_file(client, admin_headers, tmp_path, monkeypatch):
    from services import quality

    monkeypatch.setattr(quality, "RESULTS_PATH", tmp_path / "none.json")
    body = client.get(QUALITY, headers=admin_headers).json()
    assert body["evals"] == [] and body["resultsFound"] is False and body["labelsReviewed"] is False


def test_quality_db_counts(fresh_client):
    c = fresh_client
    h = bearer(admin_token(c))
    before = c.get(QUALITY, headers=h).json()
    assert before["twinValidation"] == {"participants": 0, "calibration": {"total": 0, "match": 0},
                                        "holdout": {"total": 0, "match": 0}}
    assert before["quoteChecks"] == {"total": 0, "verified": 0}

    # 소비자 A가 보정 문항 4개에 답한다(예상은 predict_choice 규칙, llm_calls 에 남는다)
    uh = bearer(user_token(c))
    data = c.post("/api/v1/twin/validation/sessions", headers=uh, json={"kind": "CALIBRATION", "count": 4}).json()
    for item in data["items"]:
        r = c.post(f"/api/v1/twin/validation/items/{item['id']}/answer", headers=uh,
                   json={"optionKey": item["options"][0]["key"]})
        assert r.status_code == 200, r.text
    summary = c.get("/api/v1/twin/validation/summary", headers=uh).json()

    # 인용문 대조 기록(모델 출력에만 걸리므로 mock 에서는 직접 넣는다)
    from db.models import AgentTrace
    from db.session import session_scope

    steps = [
        {"seq": 1, "type": "guard", "name": "quote_check", "inputSummary": "5건", "outputSummary": "1건 걸러 냄",
         "ms": 0, "ok": False},
        {"seq": 2, "type": "guard", "name": "source_span_check", "inputSummary": "2건",
         "outputSummary": "0건 걸러 냄", "ms": 0, "ok": True},
        {"seq": 3, "type": "guard", "name": "id_check", "inputSummary": "9건", "outputSummary": "9건 걸러 냄",
         "ms": 0, "ok": False},
        {"seq": 4, "type": "model", "name": "quote_check", "inputSummary": "7건", "outputSummary": "", "ms": 3,
         "ok": True},
    ]
    now = datetime.now(timezone.utc)
    with session_scope() as db:
        db.add(AgentTrace(id="trc_m6_test", agent="test", owner_id=None, steps=steps, started_at=now, finished_at=now))

    r = c.get(QUALITY, headers=h)
    body = r.json()
    assert body["twinValidation"] == {"participants": 1, "calibration": summary["calibration"],
                                      "holdout": {"total": 0, "match": 0}}
    assert body["twinValidation"]["calibration"]["total"] == 4
    assert body["quoteChecks"] == {"total": 7, "verified": 6}
    calls = {row["task"]: row for row in body["llmCalls"]}
    assert calls["predict_choice"]["calls"] >= 4
    assert calls["predict_choice"]["fallbackCount"] == calls["predict_choice"]["calls"]  # mock 이면 모두 규칙
    assert all(row["avgLatencyMs"] >= 0 for row in body["llmCalls"])
    _no_pii(r.text)
