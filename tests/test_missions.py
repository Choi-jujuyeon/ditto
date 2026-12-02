"""T-15, T-19~T-28: 미션 9단계, 패널, 실험, 소비자 선택지 (docs/09, docs/05 4~6절, docs/06 4절).

모두 LLM_MODE=mock(규칙 대체)으로 돈다. 단계 실행은 같은 스레드(sync 실행기)에서 돈다.
"""

from datetime import datetime, timedelta, timezone

import pytest

from conftest import admin_token, bearer, user_token

GOAL = ("미국 온라인몰에서 K-뷰티 선크림을 처음 구매하는 소비자의 구매 불안을 줄이고, "
        "현지 경쟁사와 차별화된 상품 및 프로모션 전략을 수립해 줘.")
REJECT_REASON = "샘플 재고가 부족해 전체 고객에게 줄 수 없다"
NON_PRICE = ["FIT_ANXIETY", "COMBO_CONCERN", "ALREADY_OWNED"]
BASE = "/api/v1/admin/missions"


@pytest.fixture(autouse=True)
def sync_runner():
    from ai import mission_runner

    old = mission_runner.set_runner(mission_runner.MissionRunner(sync=True))
    yield
    mission_runner.set_runner(old)


def _step(mission, n):
    return mission["steps"][n - 1]


def _decide(c, h, mid, n, body, status=200):
    r = c.post(f"{BASE}/{mid}/steps/{n}/decision", json=body, headers=h)
    assert r.status_code == status, r.text
    return r.json()


def _create(c, h, **extra):
    r = c.post(BASE, json={"goalText": GOAL, **extra}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _to_step4_with_first_time(c, h):
    """수정 장면: 1~3단계를 지난 뒤 1단계 대상을 첫 구매 고객으로 고친다."""
    m = _create(c, h)
    mid = m["id"]
    _decide(c, h, mid, 1, {"action": "APPROVE"})
    _decide(c, h, mid, 2, {"action": "ACK"})
    m = _decide(c, h, mid, 3, {"action": "ACK"})
    assert _step(m, 4)["status"] == "WAITING_DECISION"
    m = _decide(c, h, mid, 1, {"action": "REVISE", "patch": {"segment": {"firstTimeBuyer": True}}})
    return m


def _to_step7(c, h):
    m = _to_step4_with_first_time(c, h)
    mid = m["id"]
    _decide(c, h, mid, 4, {"action": "APPROVE"})
    m = _decide(c, h, mid, 5, {"action": "ACK"})
    assert _step(m, 6)["status"] == "WAITING_DECISION"
    m = _decide(c, h, mid, 6, {"action": "REJECT", "reason": REJECT_REASON, "constraints": {"stockLimit": 2000}})
    return m


def _add_signal_for_a(category="COMBO_CONCERN", text="트리트먼트 위에서 밀릴까 봐 걱정돼요"):
    """소비자 A가 먼저 남긴 보류 사유(M2의 추천 피드백 자리). 시드의 A에게는 신호가 없다."""
    from core.ids import new_id
    from db.models import Signal
    from db.session import session_scope

    with session_scope() as db:
        db.add(Signal(id=new_id("sig"), user_id="usr_consumer_a", product_id="prd_sun_a", kind="HOLD",
                      text_original=text, lang="ko", category=category, classified_by="RULE",
                      source="RECOMMENDATION_FEEDBACK", data_label="SAMPLE"))


def _no_pii(text):
    assert "usr_" not in text
    assert "@" not in text
    assert "소비자 A" not in text


@pytest.fixture
def admin_h(fresh_client):
    return bearer(admin_token(fresh_client))


# ---------------------------------------------------------------- T-20


def test_t20_create_mission_waits_at_plan(fresh_client, admin_h):
    m = _create(fresh_client, admin_h)
    assert m["status"] == "WAITING_DECISION" and m["currentStep"] == 1
    s1 = _step(m, 1)
    assert s1["status"] == "WAITING_DECISION" and s1["allowedActions"] == ["APPROVE", "REVISE"]
    assert s1["runCount"] == 1 and s1["ai"]["mode"] == "FALLBACK_RULE" and s1["ai"]["task"] == "plan_mission"
    plan = m["plan"]
    assert plan["segment"]["category"] == "SUNSCREEN" and plan["segment"]["firstTimeBuyer"] is None
    assert plan["competitorIds"] == ["cmp_sokoglam", "cmp_ulta", "cmp_amazon", "cmp_target"]
    assert plan["strategyTypes"] == ["BUNDLE_DISCOUNT", "SAMPLE_CHOICE", "DISCOUNT"]
    assert plan["assumptions"] == {"monthlyFirstTimeBuyers": 3000}
    assert [s["stepNo"] for s in plan["steps"]] == list(range(1, 10))
    assert all(s["status"] == "PENDING" and s["allowedActions"] == [] for s in m["steps"][1:])
    listed = fresh_client.get(BASE, headers=admin_h).json()["items"]
    assert listed[0]["id"] == m["id"] and listed[0]["status"] == "WAITING_DECISION"
    _no_pii(fresh_client.get(f"{BASE}/{m['id']}", headers=admin_h).text)


def test_create_mission_with_panel_id_camel_case(fresh_client, admin_h):
    m = _create(fresh_client, admin_h, panelId="pnl_default")
    assert m["panel"]["id"] == "pnl_default" and m["panel"]["size"] == 12
    r = fresh_client.post(BASE, json={"goalText": GOAL, "panelId": "pnl_none"}, headers=admin_h)
    assert r.status_code == 404
    assert fresh_client.post(BASE, json={"goalText": ""}, headers=admin_h).status_code == 422


# ---------------------------------------------------------------- T-21


def test_t21_revise_segment_reruns_2_4_not_3(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _create(c, h)
    mid = m["id"]
    _decide(c, h, mid, 1, {"action": "APPROVE"})
    m = c.get(f"{BASE}/{mid}", headers=h).json()
    assert _step(m, 2)["output"]["denominator"] == 312
    _decide(c, h, mid, 2, {"action": "ACK"})
    _decide(c, h, mid, 3, {"action": "ACK"})
    m = _decide(c, h, mid, 1, {"action": "REVISE", "patch": {"segment": {"firstTimeBuyer": True}}})
    s2, s3, s4 = _step(m, 2), _step(m, 3), _step(m, 4)
    assert s2["output"]["denominator"] == 118
    assert s2["output"]["previousDenominator"] == 312
    assert [c_["count"] for c_ in s2["output"]["byCategory"]] == [41, 29, 19, 17, 12]
    assert s2["runCount"] == 2 and s2["status"] == "DONE"     # 다시 실행된 ACK 단계는 기다리지 않는다
    assert s2["staleReason"] and "대상 조건" in s2["staleReason"]
    assert s3["runCount"] == 1 and s3["status"] == "DONE"
    assert s4["runCount"] == 2 and s4["status"] == "WAITING_DECISION"
    assert _step(m, 5)["status"] == "PENDING" and _step(m, 6)["status"] == "PENDING"
    assert m["plan"]["segment"] == {"country": "US", "category": "SUNSCREEN", "firstTimeBuyer": True,
                                    "ownsCategory": None, "signalCategories": None}
    assert _step(m, 1)["decision"]["action"] == "REVISE"
    assert m["currentStep"] == 4 and m["status"] == "WAITING_DECISION"
    # 인사이트 문장은 숫자 없이, 근거 수치는 코드 값으로
    for ins in s2["output"]["insights"]:
        assert not any(ch.isdigit() for ch in ins["text"])
        assert ins["supportingCounts"]


def test_t21_revise_while_waiting_at_plan(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _create(c, h)
    m = _decide(c, h, m["id"], 1, {"action": "REVISE", "patch": {"segment": {"firstTimeBuyer": True}}})
    assert _step(m, 1)["status"] == "DONE"
    assert _step(m, 2)["status"] == "WAITING_DECISION" and _step(m, 2)["output"]["denominator"] == 118
    assert "previousDenominator" not in _step(m, 2)["output"]


def test_revise_competitors_reruns_3_and_bad_patch(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _create(c, h)
    mid = m["id"]
    _decide(c, h, mid, 1, {"action": "APPROVE"})
    _decide(c, h, mid, 2, {"action": "ACK"})
    _decide(c, h, mid, 3, {"action": "ACK"})
    _decide(c, h, mid, 1, {"action": "REVISE", "patch": {"steps": []}}, status=422)
    _decide(c, h, mid, 1, {"action": "REVISE", "patch": {"competitorIds": ["cmp_none"]}}, status=422)
    m = _decide(c, h, mid, 1, {"action": "REVISE", "patch": {"competitorIds": ["cmp_sokoglam"]}})
    assert _step(m, 2)["runCount"] == 1 and _step(m, 3)["runCount"] == 2
    assert _step(m, 3)["output"]["unverifiedCompetitors"] == []


# ---------------------------------------------------------------- T-22, T-23


def test_t22_t23_candidates_and_simulation(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step4_with_first_time(c, h)
    s4 = _step(m, 4)["output"]
    assert s4["panel"] == {"id": s4["panel"]["id"], "size": 12, "realValidated": 0, "demoPersona": 12}
    costs = {s["label"]: (s["promotionType"], s["priceUsd"], s["promoCostUsd"]) for s in s4["strategies"]}
    assert costs == {"A": ("BUNDLE_DISCOUNT", 34.0, 6.0), "B": ("SAMPLE_CHOICE", 18.0, 1.5),
                     "C": ("DISCOUNT", 16.2, 1.8)}
    m = _decide(c, h, m["id"], 4, {"action": "APPROVE"})
    sim = _step(m, 5)["output"]
    assert sim["label"] == "가상 선택"
    assert sum(r["count"] for r in sim["results"]) == sim["panel"]["size"] == 12
    assert sim["panel"] == {"size": 12, "realValidated": 0, "demoPersona": 12}
    counts = {r["label"]: r["count"] for r in sim["results"]}
    assert counts == {"A": 2, "B": 6, "C": 2, "NONE": 2}          # 한쪽으로 몰리지 않는다
    assert all(len(r["topReasons"]) <= 3 for r in sim["results"])
    assert sum(sum(t["choices"].values()) for t in sim["byType"]) == 12
    m = _decide(c, h, m["id"], 5, {"action": "ACK"})
    s6 = _step(m, 6)["output"]
    assert [r["estimatedMonthlyUnits"] for r in s6["comparison"]] == [3000, 3000, 3000]
    assert [r["estimatedMonthlyCostUsd"] for r in s6["comparison"]] == [18000.0, 4500.0, 5400.0]
    b = next(s for s in s4["strategies"] if s["label"] == "B")
    assert s6["recommendedStrategyId"] == b["id"]
    assert s6["evidence"][0]["kind"] == "SIGNALS"
    assert {e["kind"] for e in s6["evidence"]} == {"SIGNALS", "COMPETITOR", "PANEL"}
    assert _step(m, 6)["allowedActions"] == ["APPROVE", "REJECT"]
    panel_choice = {s["label"]: s["panelChoice"]["count"] for s in m["strategies"] if s["round"] == 1}
    assert panel_choice == {"A": 2, "B": 6, "C": 2}


def test_step4_revise_strategy_price(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step4_with_first_time(c, h)
    a = next(s for s in _step(m, 4)["output"]["strategies"] if s["label"] == "A")
    _decide(c, h, m["id"], 4, {"action": "REVISE", "patch": {"strategies": [{"id": a["id"], "promoCostUsd": 1}]}},
            status=422)
    m = _decide(c, h, m["id"], 4, {"action": "REVISE", "patch": {"strategies": [{"id": a["id"], "priceUsd": 36}]}})
    a2 = next(s for s in _step(m, 4)["output"]["strategies"] if s["label"] == "A")
    assert a2["priceUsd"] == 36.0 and a2["promoCostUsd"] == 4.0
    assert _step(m, 5)["status"] == "WAITING_DECISION"


# ---------------------------------------------------------------- T-24


def test_t24_reject_needs_reason_then_narrows(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step4_with_first_time(c, h)
    mid = m["id"]
    _decide(c, h, mid, 4, {"action": "APPROVE"})
    _decide(c, h, mid, 5, {"action": "ACK"})
    _decide(c, h, mid, 6, {"action": "REJECT"}, status=422)
    _decide(c, h, mid, 6, {"action": "REJECT", "reason": "   "}, status=422)
    m = _decide(c, h, mid, 6, {"action": "REJECT", "reason": REJECT_REASON, "constraints": {"stockLimit": 2000}})
    s7 = _step(m, 7)
    assert s7["status"] == "WAITING_DECISION" and s7["allowedActions"] == ["APPROVE", "REJECT"]
    out = s7["output"]
    rev = out["revisedStrategy"]
    assert rev["quantityCap"] == 2000
    assert rev["targetRule"]["signalCategories"] == NON_PRICE
    assert rev["targetRule"]["firstTimeBuyer"] is True and rev["targetRule"]["category"] == "SUNSCREEN"
    assert rev["estimatedMonthlyUnits"] == 1780
    assert out["feasibility"] == {"estimatedMonthlyUnits": 1780, "withinLimit": True}
    assert out["rejectReason"] == REJECT_REASON
    assert {"type": "STOCK_LIMIT", "value": 2000.0} in [{k: x[k] for k in ("type", "value")} for x in out["constraints"]]
    assert rev["promotionType"] == "SAMPLE_CHOICE" and rev["promoCostUsd"] == 1.5 and rev["round"] == 2
    assert out["simulation"]["label"] == "가상 선택" and out["simulation"]["round"] == 2
    assert sum(r["count"] for r in out["simulation"]["results"]) == 12
    assert any("수량 상한" in ch for ch in out["changes"])
    assert _step(m, 6)["decision"] == {"action": "REJECT", "reason": REJECT_REASON,
                                       "patch": {"constraints": {"stockLimit": 2000}},
                                       "decidedAt": _step(m, 6)["decision"]["decidedAt"]}


def test_t24_constraint_from_reason_text(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step4_with_first_time(c, h)
    mid = m["id"]
    _decide(c, h, mid, 4, {"action": "APPROVE"})
    _decide(c, h, mid, 5, {"action": "ACK"})
    m = _decide(c, h, mid, 6, {"action": "REJECT", "reason": "샘플 재고가 1000개뿐이라 전체에게 줄 수 없다"})
    out = _step(m, 7)["output"]
    # 1780 > 1000 이라 한 번 더 좁힌다: 가장 적은 사유(COMBO_CONCERN 0명)를 뺀 뒤에도 넘으면 withinLimit=false
    assert out["revisedStrategy"]["quantityCap"] == 1000
    assert out["feasibility"]["withinLimit"] is False
    assert out["revisedStrategy"]["targetRule"]["signalCategories"] == ["FIT_ANXIETY", "ALREADY_OWNED"]


def test_step7_reject_at_most_three(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step7(c, h)
    mid = m["id"]
    _decide(c, h, mid, 7, {"action": "REJECT"}, status=422)
    m = _decide(c, h, mid, 7, {"action": "REJECT", "reason": "재고가 더 줄었다", "constraints": {"stockLimit": 1500}})
    assert _step(m, 7)["runCount"] == 2 and _step(m, 7)["output"]["revisedStrategy"]["quantityCap"] == 1500
    assert _step(m, 7)["output"]["revisedStrategy"]["round"] == 3
    m = _decide(c, h, mid, 7, {"action": "REJECT", "reason": "한 번 더 줄여 주세요"})
    s7 = _step(m, 7)
    assert s7["runCount"] == 3 and s7["allowedActions"] == ["APPROVE"]
    assert s7["output"]["revisedStrategy"]["quantityCap"] == 1500   # 앞의 상한을 이어받는다
    _decide(c, h, mid, 7, {"action": "REJECT", "reason": "또"}, status=409)


# ---------------------------------------------------------------- T-25, T-26, T-27


def test_t25_t26_t27_approve_opens_offer_for_a(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step7(c, h)
    mid = m["id"]
    _add_signal_for_a()
    m = _decide(c, h, mid, 7, {"action": "APPROVE"})
    s8 = _step(m, 8)
    assert s8["status"] == "WAITING_DECISION" and s8["allowedActions"] == ["APPROVE", "REVISE", "REJECT"]
    assert s8["output"]["eligibleUsers"] == 1
    assert s8["output"]["quantityCap"] == 2000 and s8["output"]["twinRule"]
    assert _step(m, 7)["status"] == "DONE"
    m = _decide(c, h, mid, 8, {"action": "APPROVE"})
    assert m["experimentId"] and _step(m, 9)["status"] == "WAITING_DECISION"
    assert _step(m, 9)["output"] == {"experimentId": m["experimentId"]}

    exp = c.get(f"/api/v1/admin/experiments/{m['experimentId']}", headers=h).json()
    assert exp["status"] == "ACTIVE" and exp["quantityCap"] == 2000
    assert exp["counts"] == {"eligible": 1, "shown": 1, "chosen": 0, "held": 0, "dismissed": 0, "suppressed": 0}
    assert exp["targetRule"]["signalCategories"] == NON_PRICE

    ua = bearer(user_token(c, "consumer_a"))
    offers = c.get("/api/v1/offers", headers=ua).json()["items"]
    assert len(offers) == 1
    offer = offers[0]
    assert offer["outcome"] == "SHOWN" and offer["promotion"]["isExperiment"] is True
    assert offer["promotion"]["type"] == "SAMPLE_CHOICE" and offer["product"]["id"] == "prd_sun_a"
    assert offer["twinCheck"]["ok"] is True
    assert [x["criterionId"] for x in offer["twinCheck"]["conflicts"]] == ["crt_a_avoid_fragrance"]
    samples = {s["id"]: (s["twinOk"], s["twinNote"]) for s in offer["sampleOptions"]}
    assert samples["prd_moist_b"] == (True, None)
    assert samples["prd_serum_a"][0] is False and "향료" in samples["prd_serum_a"][1]   # T-26
    assert "같이 쓸 때" in offer["description"]
    # 소비자 B는 첫 구매자가 아니라 대상이 아니다
    ub = bearer(user_token(c, "consumer_b"))
    assert c.get("/api/v1/offers", headers=ub).json() == {"items": []}

    # T-27: 보류와 사유
    r = c.post(f"/api/v1/offers/{offer['exposureId']}/respond",
               json={"outcome": "HELD", "reasonText": "가격은 괜찮은데 안 맞을까 봐요"}, headers=ua)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["exposure"]["outcome"] == "HELD" and body["signal"]["kind"] == "HOLD"
    assert body["signal"]["classifiedBy"] == "RULE"
    again = c.post(f"/api/v1/offers/{offer['exposureId']}/respond", json={"outcome": "DISMISSED"}, headers=ua)
    assert again.status_code == 409
    exp = c.get(f"/api/v1/admin/experiments/{m['experimentId']}", headers=h).json()
    assert exp["counts"]["held"] == 1 and exp["counts"]["shown"] == 1
    assert any("가격은 괜찮은데 안 맞을까 봐요" in q for hr in exp["heldReasons"] for q in hr["sampleQuotes"])
    _no_pii(c.get("/api/v1/admin/experiments", headers=h).text)
    _no_pii(c.get(f"{BASE}/{mid}", headers=h).text)

    from db.models import Signal
    from db.session import session_scope

    with session_scope() as db:
        sig = db.get(Signal, body["signal"]["id"])
        assert sig.source == "OFFER_RESPONSE" and sig.exposure_id == offer["exposureId"]

    m = _decide(c, h, mid, 9, {"action": "ACK"})
    assert m["status"] == "COMPLETED"
    # 실험을 만든 뒤에는 1단계를 다시 고칠 수 없다
    _decide(c, h, mid, 1, {"action": "REVISE", "patch": {"segment": {"firstTimeBuyer": None}}}, status=409)


def test_offer_choose_sample_and_status(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step7(c, h)
    _add_signal_for_a("FIT_ANXIETY", "안 맞을까 봐요")
    _decide(c, h, m["id"], 7, {"action": "APPROVE"})
    m = _decide(c, h, m["id"], 8, {"action": "APPROVE"})
    ua = bearer(user_token(c, "consumer_a"))
    offer = c.get("/api/v1/offers", headers=ua).json()["items"][0]
    assert "안 맞을까" in offer["description"]
    url = f"/api/v1/offers/{offer['exposureId']}/respond"
    assert c.post(url, json={"outcome": "CHOSEN"}, headers=ua).status_code == 422
    assert c.post(url, json={"outcome": "CHOSEN", "sampleProductId": "prd_serum_a"}, headers=ua).status_code == 409
    r = c.post(url, json={"outcome": "CHOSEN", "sampleProductId": "prd_moist_b"}, headers=ua)
    assert r.status_code == 200 and r.json()["exposure"]["outcome"] == "CHOSEN"
    xid = m["experimentId"]
    st = f"/api/v1/admin/experiments/{xid}/status"
    assert c.post(st, json={"status": "PAUSED"}, headers=h).json()["status"] == "PAUSED"
    assert c.get("/api/v1/offers", headers=ua).json() == {"items": []}
    assert c.post(st, json={"status": "ENDED"}, headers=h).status_code == 200
    assert c.post(st, json={"status": "ACTIVE"}, headers=h).status_code == 409
    exp = c.get(f"/api/v1/admin/experiments/{xid}", headers=h).json()
    assert exp["counts"]["chosen"] == 1


def test_offer_consent_off_and_suppressed(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step7(c, h)
    _add_signal_for_a()
    _decide(c, h, m["id"], 7, {"action": "APPROVE"})
    _decide(c, h, m["id"], 8, {"action": "APPROVE"})
    ua = bearer(user_token(c, "consumer_a"))
    r = c.put("/api/v1/me/consents", json={"personalization": True, "marketing": True, "experiment": False}, headers=ua)
    assert r.status_code == 200
    assert c.get("/api/v1/offers", headers=ua).json() == {"items": []}


def _open_sample_experiment(client, headers):
    mission = _to_step7(client, headers)
    _add_signal_for_a()
    _decide(client, headers, mission["id"], 7, {"action": "APPROVE"})
    return _decide(client, headers, mission["id"], 8, {"action": "APPROVE"})["experimentId"]


@pytest.mark.parametrize("withdraw_after_response", [False, True])
def test_experiment_results_respect_current_marketing_consent(fresh_client, admin_h, withdraw_after_response):
    c = fresh_client
    exp = _open_sample_experiment(c, admin_h)
    user = bearer(user_token(c))
    consents = {"personalization": True, "marketing": False, "experiment": True}
    if not withdraw_after_response:
        assert c.put("/api/v1/me/consents", headers=user, json=consents).status_code == 200
    offer = c.get("/api/v1/offers", headers=user).json()["items"][0]
    reason = "Private response about the price."
    assert c.post(f"/api/v1/offers/{offer['exposureId']}/respond", headers=user,
                  json={"outcome": "HELD", "reasonText": reason}).status_code == 200
    endpoint = f"/api/v1/admin/experiments/{exp}"
    if withdraw_after_response:
        assert c.get(endpoint, headers=admin_h).json()["counts"]["held"] == 1
        assert c.put("/api/v1/me/consents", headers=user, json=consents).status_code == 200
    result = c.get(endpoint, headers=admin_h).json()
    assert not any(result["counts"].values())
    assert result["heldReasons"] == []


@pytest.mark.parametrize("list_first", [False, True])
def test_existing_offer_obeys_new_required_ingredient(fresh_client, admin_h, list_first):
    from db.models import ExperimentExposure, TwinCriterion
    from db.session import session_scope

    c = fresh_client
    _open_sample_experiment(c, admin_h)
    user = bearer(user_token(c))
    offer = c.get("/api/v1/offers", headers=user).json()["items"][0]
    with session_scope() as db:
        db.get(TwinCriterion, "crt_a_avoid_fragrance").value = "Dibutyl Adipate"
    if list_first:
        assert c.get("/api/v1/offers", headers=user).json()["items"] == []
    stale = c.post(f"/api/v1/offers/{offer['exposureId']}/respond", headers=user,
                   json={"outcome": "CHOSEN", "sampleProductId": "prd_moist_b"})
    assert stale.status_code == 409
    with session_scope() as db:
        stored = db.get(ExperimentExposure, offer["exposureId"])
        assert stored.outcome == "SUPPRESSED" and stored.choice is None
    assert c.get("/api/v1/offers", headers=user).json()["items"] == []


@pytest.mark.parametrize("same_user", [False, True])
def test_final_experiment_place_is_allocated_once(fresh_client, admin_h, same_user):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from db.models import Experiment, ExperimentExposure
    from db.session import session_scope

    c = fresh_client
    exp_id = _open_sample_experiment(c, admin_h)
    with session_scope() as db:
        exp = db.get(Experiment, exp_id)
        exp.quantity_cap, exp.target_rule = 1, {}
        db.query(ExperimentExposure).filter_by(experiment_id=exp_id).delete()
    users = [bearer(user_token(c, name)) for name in ("consumer_a", "consumer_a" if same_user else "consumer_b")]
    start = Barrier(2)

    def read_offer(h):
        start.wait(timeout=5)
        response = c.get("/api/v1/offers", headers=h)
        assert response.status_code == 200
        return [x["exposureId"] for x in response.json()["items"] if x["experimentId"] == exp_id]

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(read_offer, users))
    assert sum(map(len, results)) == (2 if same_user else 1)
    assert len(set(results[0] + results[1])) == 1


def test_step8_revise_and_reject(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _to_step4_with_first_time(c, h)
    mid = m["id"]
    _decide(c, h, mid, 4, {"action": "APPROVE"})
    _decide(c, h, mid, 5, {"action": "ACK"})
    m = _decide(c, h, mid, 6, {"action": "APPROVE"})
    assert _step(m, 7)["status"] == "SKIPPED" and _step(m, 8)["status"] == "WAITING_DECISION"
    assert _step(m, 8)["output"]["quantityCap"] is None
    _decide(c, h, mid, 8, {"action": "REVISE", "patch": {"quantityCap": 0}}, status=422)
    m = _decide(c, h, mid, 8, {"action": "REVISE", "patch": {"quantityCap": 500}})
    assert _step(m, 8)["runCount"] == 2 and _step(m, 8)["output"]["quantityCap"] == 500
    assert _step(m, 8)["status"] == "WAITING_DECISION"
    m = _decide(c, h, mid, 8, {"action": "REJECT", "reason": REJECT_REASON, "constraints": {"stockLimit": 2000}})
    s7 = _step(m, 7)
    assert s7["status"] == "WAITING_DECISION" and s7["runCount"] == 1
    assert s7["output"]["revisedStrategy"]["quantityCap"] == 2000
    assert s7["output"]["feasibility"]["estimatedMonthlyUnits"] == 1780


# ---------------------------------------------------------------- T-28 과 허용되지 않은 결정


def test_t28_disallowed_decisions(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    m = _create(c, h)
    mid = m["id"]
    _decide(c, h, mid, 1, {"action": "ACK"}, status=409)
    _decide(c, h, mid, 1, {"action": "REJECT", "reason": "x"}, status=409)
    _decide(c, h, mid, 2, {"action": "ACK"}, status=409)            # 대기 상태가 아님
    _decide(c, h, mid, 1, {"action": "APPROVE"})
    r = c.post(f"{BASE}/{mid}/steps/2/decision", json={"action": "REJECT", "reason": "싫어요"}, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"
    _decide(c, h, mid, 2, {"action": "REJECT"}, status=409)
    _decide(c, h, mid, 2, {"action": "APPROVE"}, status=409)
    _decide(c, h, mid, 5, {"action": "ACK"}, status=409)
    _decide(c, h, mid, 1, {"action": "APPROVE"}, status=409)        # 이미 끝난 단계
    _decide(c, h, mid, 10, {"action": "ACK"}, status=404)
    _decide(c, h, mid, 2, {"action": "NOPE"}, status=422)
    assert c.post(f"{BASE}/msn_none/steps/1/decision", json={"action": "APPROVE"}, headers=h).status_code == 404
    assert c.post(f"{BASE}/{mid}/steps/2/retry", headers=h).status_code == 409


def test_user_token_cannot_call_missions(fresh_client):
    ua = bearer(user_token(fresh_client, "consumer_a"))
    assert fresh_client.get(BASE, headers=ua).status_code == 403
    assert fresh_client.post(BASE, json={"goalText": GOAL}).status_code == 401


# ---------------------------------------------------------------- 실패, 다시 실행, 실행 기록


def test_failed_step_and_retry(fresh_client, admin_h, monkeypatch):
    from services import missions as svc

    c, h = fresh_client, admin_h
    original = svc.EXECUTORS[2]
    calls = {"n": 0}

    def boom(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("secret text must not leak")
        return original(*args, **kwargs)

    monkeypatch.setitem(svc.EXECUTORS, 2, boom)
    m = _create(c, h)
    m = _decide(c, h, m["id"], 1, {"action": "APPROVE"})
    assert m["status"] == "FAILED" and _step(m, 2)["status"] == "FAILED"
    assert "secret" not in _step(m, 2)["error"]
    r = c.post(f"{BASE}/{m['id']}/steps/2/retry", headers=h)
    assert r.status_code == 200
    m = r.json()
    assert _step(m, 2)["status"] == "WAITING_DECISION" and _step(m, 2)["runCount"] == 2
    tr = c.get(f"{BASE}/{m['id']}/trace", headers=h).json()["traces"]
    keys = [(t["stepNo"], t["runCount"]) for t in tr]
    assert (1, 1) in keys and (2, 2) in keys
    s1 = next(t for t in tr if t["stepNo"] == 1)
    assert any(s["type"] == "model" and s["name"] == "plan_mission" for s in s1["steps"])
    s2 = next(t for t in tr if t["stepNo"] == 2 and t["runCount"] == 2)
    assert [s["name"] for s in s2["steps"] if s["type"] != "guard"][:2] == ["aggregate_records", "write_insights"]
    # 실행 기록은 DB 의 agent_traces 에 남는다(services/ai_records.py 의 기록 함수)
    from ai import recorder
    from db.models import AgentTrace, LlmCall
    from db.session import session_scope

    recorder.clear_memory()
    assert c.get(f"{BASE}/{m['id']}/trace", headers=h).json()["traces"] == tr
    with session_scope() as db:
        assert db.query(AgentTrace).filter_by(owner_id=m["id"], agent="mission_runner").count() == len(tr)
        assert db.query(LlmCall).filter_by(task="plan_mission").count() >= 1


@pytest.mark.parametrize("crashed_after_claim", [False, True])
def test_recover_saved_mission_after_restart_in_creation_language(fresh_client, monkeypatch, crashed_after_claim):
    import re

    from ai import mission_runner
    from core.language import request_language

    runner = mission_runner.get_runner()
    with monkeypatch.context() as lost_queue:
        lost_queue.setattr(runner, "submit", lambda _: None)
        token = request_language.set("en")
        try:
            mid = mission_runner.create_mission("usr_admin", "Plan a sunscreen trial", None)
        finally:
            request_language.reset(token)
    if crashed_after_claim:
        old_claim = mission_runner._claim(mid)
        assert old_claim
        runner.recover()
        assert mission_runner.read_mission(mid).steps[0].status == "RUNNING"
    runner.recover(now=datetime.now(timezone.utc) + timedelta(minutes=3))
    runner.recover(now=datetime.now(timezone.utc) + timedelta(minutes=4))
    got = mission_runner.read_mission(mid)
    assert got.status == "WAITING_DECISION"
    assert got.steps[0].run_count == (2 if crashed_after_claim else 1)
    assert got.steps[0].output["notes"] and not re.search("[가-힣]", str(got.steps[0].output["notes"]))
    if crashed_after_claim:
        assert not mission_runner._execute(mid, *old_claim)


def test_committed_approval_resumes_rollout_once(fresh_client, admin_h, monkeypatch):
    from ai import mission_runner
    from db.models import AuditLog, Experiment
    from db.session import session_scope

    c = fresh_client
    mission = _to_step7(c, admin_h)
    mid = mission["id"]
    _decide(c, admin_h, mid, 7, {"action": "APPROVE"})
    runner = mission_runner.get_runner()
    with monkeypatch.context() as lost_queue:
        lost_queue.setattr(runner, "submit", lambda _: None)
        approved = _decide(c, admin_h, mid, 8, {"action": "APPROVE"})
    runner.recover()
    runner.recover()
    got = mission_runner.read_mission(mid)
    assert got.steps[8].run_count == 1 and got.steps[8].status == "WAITING_DECISION"
    assert got.steps[8].output["experimentId"] == approved["experimentId"]
    with session_scope() as db:
        assert db.query(Experiment).filter_by(mission_id=mid).count() == 1
        assert db.query(AuditLog).filter_by(entity_id=got.experiment_id, action="EXPERIMENT_APPROVE").count() == 1


def test_recovery_skips_a_long_running_live_worker(fresh_client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from ai import mission_runner
    from services import missions

    runner = mission_runner.get_runner()
    with monkeypatch.context() as lost_queue:
        lost_queue.setattr(runner, "submit", lambda _: None)
        mid = mission_runner.create_mission("usr_admin", "Plan a sunscreen trial", None)
    started, release = Event(), Event()
    plan = missions.EXECUTORS[1]

    def slow_plan(*args):
        started.set()
        assert release.wait(10)
        return plan(*args)

    monkeypatch.setitem(missions.EXECUTORS, 1, slow_plan)
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(mission_runner.advance, mid)
        try:
            assert started.wait(10)
            runner.recover(now=datetime.now(timezone.utc) + timedelta(minutes=3))
            step = mission_runner.read_mission(mid).steps[0]
            assert step.status == "RUNNING" and step.run_count == 1
        finally:
            release.set()
        job.result(timeout=10)
    assert mission_runner.read_mission(mid).steps[0].status == "WAITING_DECISION"


def test_panel_workers_keep_creation_language():
    from core.language import request_language
    from services.panels import RunMember, run_panel

    token = request_language.set("en")
    try:
        choices, _ = run_panel([RunMember("m", "DEMO_PERSONA", "Example", "Example", [], [], [])], [])
    finally:
        request_language.reset(token)
    assert choices[0].reason == "There are no options to choose from."


def test_worker_tracks_same_mission_id_independently_in_each_schema(monkeypatch):
    from threading import Barrier, Event

    from ai import mission_runner
    from core.isolation import demo_scope, in_demo_scope

    together, both_started = Barrier(2), Event()
    scopes = []

    def record_scope(_):
        scopes.append(in_demo_scope())
        together.wait(timeout=5)
        both_started.set()

    monkeypatch.setattr(mission_runner, "_safe_advance", record_scope)
    worker = mission_runner.MissionRunner(workers=2)
    try:
        for demo in (False, True):
            with demo_scope(demo):
                worker.submit("same_id")
        assert both_started.wait(6)
    finally:
        worker.shutdown()
    assert sorted(scopes) == [False, True]


# ---------------------------------------------------------------- T-19 패널


def test_t19_panel_all_demo_personas(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    r = c.post("/api/v1/admin/panels", json={"name": "선크림 첫 구매", "filters": {
        "country": "US", "category": "SUNSCREEN", "firstTimeBuyer": True}}, headers=h)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["size"] == 12 and p["realValidated"] == 0 and p["demoPersona"] == 12
    assert all(m["kind"] == "DEMO_PERSONA" and m["holdout"] is None for m in p["members"])
    assert p["filters"]["firstTimeBuyer"] is True
    got = c.get(f"/api/v1/admin/panels/{p['id']}", headers=h).json()
    assert got["size"] == 12 and got["demoPersona"] == 12
    typed = c.post("/api/v1/admin/panels", json={"name": "가격", "filters": {"types": ["가격 중시"]}, "size": 5},
                   headers=h).json()
    assert typed["size"] == 2 and {m["type"] for m in typed["members"]} == {"가격 중시"}
    items = c.get("/api/v1/admin/panels", headers=h).json()["items"]
    assert {"pnl_default", p["id"], typed["id"]} <= {i["id"] for i in items}
    assert c.get("/api/v1/admin/panels/pnl_none", headers=h).status_code == 404
    _no_pii(c.get("/api/v1/admin/panels", headers=h).text)


# ---------------------------------------------------------------- T-15 분류 고치기


def test_t15_reclassify_signal(fresh_client, admin_h):
    c, h = fresh_client, admin_h
    q = "/api/v1/admin/insights/summary?category=SUNSCREEN&firstTimeBuyer=true"
    before = c.get(q, headers=h).json()
    assert before["classifiedBy"]["admin"] == 0
    sig = c.get("/api/v1/admin/insights/signals?category=SUNSCREEN&firstTimeBuyer=true&signalCategory=FIT_ANXIETY&size=1",
                headers=h).json()["items"][0]
    r = c.patch(f"/api/v1/admin/insights/signals/{sig['id']}", json={"category": "PRICE"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["category"] == "PRICE" and r.json()["classifiedBy"] == "ADMIN"
    _no_pii(r.text)
    after = c.get(q, headers=h).json()
    assert after["classifiedBy"]["admin"] == 1
    counts = {x["category"]: x["count"] for x in after["byCategory"]}
    assert counts["FIT_ANXIETY"] == 40 and counts["PRICE"] == 20
    assert c.patch("/api/v1/admin/insights/signals/sig_none", json={"category": "PRICE"}, headers=h).status_code == 404
    assert c.patch(f"/api/v1/admin/insights/signals/{sig['id']}", json={"category": "NOPE"},
                   headers=h).status_code == 422
    from db.models import AuditLog
    from db.session import session_scope

    with session_scope() as db:
        assert db.query(AuditLog).filter_by(action="SIGNAL_RECLASSIFY", entity_id=sig["id"]).count() == 1


# ---------------------------------------------------------------- 공개 점검 경로


def test_demo_plan_is_not_saved(fresh_client, admin_h):
    r = fresh_client.post("/api/v1/demo/admin/missions/plan",
                          json={"goalText": "미국 온라인몰에서 선크림을 처음 구매하는 소비자의 구매 불안을 줄이는 전략을 세워 줘"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["plan"]["segment"]["category"] == "SUNSCREEN"
    assert body["ai"]["mode"] == "FALLBACK_RULE" and body["ai"]["task"] == "plan_mission"
    assert fresh_client.get(BASE, headers=admin_h).json() == {"items": []}
