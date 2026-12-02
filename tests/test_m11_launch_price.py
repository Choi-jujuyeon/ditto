"""출시 시뮬레이션의 가격과 예산 대조. 기준: docs/09 T-47, docs/05 10절, docs/06 11절, docs/03 5절."""

from conftest import admin_token, bearer

MOIST = {
    "name": "t",
    "category": "MOISTURIZER",
    "keyIngredients": ["Niacinamide", "Centella Asiatica Extract", "Glycerin", "Panthenol"],
}
BUDGET = ("budget_usd", "over")


def _admin(client):
    return bearer(admin_token(client))


def _approved(client, h, concept):
    r = client.post("/api/v1/admin/launch-tests", headers=h, json={"concept": concept})
    assert r.status_code == 201, r.text
    r = client.post(f"/api/v1/admin/launch-tests/{r.json()['id']}/decision", headers=h,
                    json={"expectedVersion": 0, "stage": "PLAN", "action": "APPROVE"})
    assert r.status_code == 200, r.text
    return r.json()


def _level(result, level):
    return next(v["count"] for v in result["verdicts"] if v["level"] == level)


def _reasons(result):
    return {(r["key"], r["value"]): r["count"] for r in result["reasons"]}


def _simulate(concept, *, drop_budget=False):
    """기본 계획(트렌드 항목 전부)으로 직접 평가한다. drop_budget 이면 예산 기준을 뺀 사람들로 평가한다."""
    from db.session import session_scope
    from schemas.admin import SegmentFilter
    from schemas.launch import ProductConcept
    from services import launch_tests
    from services.trends import TwinPerson, twin_people

    with session_scope() as db:
        c = ProductConcept.model_validate(concept)
        segment = SegmentFilter(category=c.category)
        people = twin_people(db, segment)
        if drop_budget:
            copies = []
            for p in people:
                q = TwinPerson(p.user_id, p.sample)
                q.criteria = [k for k in p.criteria if k.key != "budget_usd"]
                copies.append(q)
            people = copies
        plan, _ = launch_tests.make_plan(c, segment, people, goal_text=None, trace=None, keep={})
        result, rows = launch_tests.simulate(db, c, plan, people)
        budgets = [next((float(k.value) for k in r.criteria if k.key == "budget_usd"), None) for r in rows]
        return result.model_dump(by_alias=True, mode="json"), [(r.level, b, set(r.mismatch)) for r, b in zip(rows, budgets)]


def test_t47_no_price_is_same_as_not_looking_at_price(client):
    plain, _ = _simulate(MOIST)
    zero, _ = _simulate({**MOIST, "priceUsd": 0})
    ignored, _ = _simulate(MOIST, drop_budget=True)
    for got in (plain, zero):
        assert got["verdicts"] == ignored["verdicts"]
        assert got["reasons"] == ignored["reasons"]
        assert BUDGET not in _reasons(got)


def test_t47_higher_price_never_lowers_low_and_counts_over_budget(client):
    lows = []
    for price in (10, 20, 28, 45, 60):
        result, rows = _simulate({**MOIST, "priceUsd": price})
        lows.append(_level(result, "LOW"))
        over_low = sum(1 for level, budget, _ in rows if budget is not None and budget < price and level == "LOW")
        assert _reasons(result).get(BUDGET, 0) == over_low
        assert all(r["key"] != "budget_usd" or (r["value"] == "over" and r["ingredient"] is False)
                   for r in result["reasons"])
    assert lows == sorted(lows), lows
    result, rows = _simulate({**MOIST, "priceUsd": 60})
    assert _reasons(result)[BUDGET] > 0


def test_t47_price_under_every_budget_has_no_budget_reason(client):
    result, rows = _simulate({**MOIST, "priceUsd": 10})
    assert BUDGET not in _reasons(result)
    assert not any(BUDGET in mismatch for _, _, mismatch in rows)
    assert any(budget is not None for _, budget, _ in rows)


def test_t47_two_people_budget_20_and_40_at_price_28(client):
    from db.models import TwinCriterion
    from db.session import session_scope
    from schemas.admin import SegmentFilter
    from schemas.launch import LaunchPlan, ProductConcept
    from services import launch_tests
    from services.trends import TwinPerson

    people = []
    for n, budget in ((1, 20), (2, 40)):
        p = TwinPerson(f"usr_price_{n}", True)
        p.criteria = [TwinCriterion(id=f"crt_price_{n}", twin_id=f"twn_price_{n}", key="budget_usd", value=budget,
                                    condition=None, required=False, weight=1.0, origin="USER_STATED",
                                    confirmed=True, active=True)]
        people.append(p)
    plan = LaunchPlan(segment=SegmentFilter(category="MOISTURIZER"), trend_items=[])
    with session_scope() as db:
        priced, rows = launch_tests.simulate(db, ProductConcept.model_validate({**MOIST, "priceUsd": 28}), plan, people)
        plain, plain_rows = launch_tests.simulate(db, ProductConcept.model_validate(MOIST), plan, people)
    assert [BUDGET in r.mismatch for r in rows] == [True, False]
    assert [r.level for r in rows] == ["LOW", "HIGH"]
    assert _reasons(priced.model_dump(by_alias=True, mode="json")) == {BUDGET: 1}
    assert [r.level for r in plain_rows] == ["CHECK", "CHECK"] and plain.reasons == []


def test_t47_api_flow_with_price_no_price_candidates_and_comparison(fresh_client):
    client = fresh_client
    h = _admin(client)
    lt = _approved(client, h, {**MOIST, "priceUsd": 45})
    assert lt["status"] == "WAITING_PROPOSAL"
    assert lt["result"]["labelStatus"] == "KEY_ONLY"
    changes = lt["proposal"]["changes"]
    assert all(c["field"] != "priceUsd" and c["because"]["key"] != "budget_usd" for c in changes)
    if changes:
        r = client.post(f"/api/v1/admin/launch-tests/{lt['id']}/decision", headers=h,
                        json={"expectedVersion": 1, "stage": "PROPOSAL", "action": "APPROVE"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["revisedConcept"]["priceUsd"] == 45
        comp = body["comparison"]
        for part in ("resolved", "remaining", "introduced"):
            assert all(x["key"] != "budget_usd" or x["value"] == "over" for x in comp[part])
        assert comp["explanation"]
        r = client.post(f"/api/v1/admin/launch-tests/{lt['id']}/decision", headers=h,
                        json={"expectedVersion": 2, "stage": "CONFIRM", "action": "REJECT", "note": "다른 대안"})
        assert r.status_code == 200, r.text


def test_t47_rule_sentence_for_budget_has_no_amount():
    from ai.rules.launch import reason_phrase

    text = reason_phrase("budget_usd", "over")
    assert "예산" in text and "가격" in text and not any(ch.isdigit() for ch in text)
