"""M2 소비자 줄기: T-03, T-08~T-12 와 Twin·루틴·Twin Test·추천·실행 기록. 모두 LLM_MODE=mock(규칙 대체)."""

import json

from ai_fakes import FakeClient, llm  # noqa: F401
from conftest import bearer, user_token

T12_REASON = "크림은 집에 남았어요. 파우치가 마음에 든 거예요"


def _new_user_token(email: str) -> str:
    from core.security import create_token
    from db.session import session_scope
    from services.accounts import create_user

    with session_scope() as db:
        user = create_user(db, email=email, display_name="새 사용자", password=None)
        user_id = user.id
    return create_token(user_id, "USER", "user")


def _twin(client, token):
    r = client.get("/api/v1/twin", headers=bearer(token))
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- T-03


def test_t03_bootstrap_free_text_inferred_then_confirm_bumps_version(client):
    token = _new_user_token("t03@example.test")
    h = bearer(token)
    assert client.get("/api/v1/twin", headers=h).status_code == 404

    body = {"skinType": "dry", "firstTimeCategories": ["SUNSCREEN"],
            "freeText": "가벼운 제형이 좋아요. 향료는 피하고 싶어요."}
    r = client.post("/api/v1/twin/bootstrap", headers=h, json=body)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["ai"]["mode"] == "FALLBACK_RULE"
    assert data["followUpQuestion"]
    crit = data["twin"]["criteria"]
    stated = [c for c in crit if c["key"] == "skin_type"]
    assert stated and stated[0]["origin"] == "USER_STATED" and stated[0]["confirmed"] is True
    inferred = [c for c in crit if c["origin"] == "AI_INFERRED"]
    assert {c["key"] for c in inferred} >= {"texture", "avoid_ingredient"}
    assert all(c["confirmed"] is False for c in inferred)
    assert all(c["sourceUtterance"] for c in inferred)
    version = data["twin"]["version"]

    # 확인 안 된 기준이 남아 있으면 확정할 수 없다
    r = client.post("/api/v1/twin/confirm", headers=h)
    assert r.status_code == 409
    assert len(r.json()["error"]["details"]["criteria"]) == len(inferred)

    texture = next(c for c in inferred if c["key"] == "texture")
    r = client.patch(f"/api/v1/twin/criteria/{texture['id']}", headers=h, json={"confirmed": True})
    assert r.status_code == 200, r.text
    assert r.json()["confirmed"] is True
    assert _twin(client, token)["version"] == version + 1

    me = client.get("/api/v1/me", headers=h).json()
    assert me["twinStatus"] == "DRAFT"
    # 두 번 만들 수 없다
    assert client.post("/api/v1/twin/bootstrap", headers=h, json={}).status_code == 409


def test_criterion_delete_and_confirm(fresh_client):
    client = fresh_client
    token = user_token(client, "consumer_b")
    h = bearer(token)
    twin = _twin(client, token)
    target = twin["criteria"][0]
    assert client.delete(f"/api/v1/twin/criteria/{target['id']}", headers=h).status_code == 204
    after = _twin(client, token)
    assert target["id"] not in {c["id"] for c in after["criteria"]}
    assert after["version"] == twin["version"] + 1
    r = client.post("/api/v1/twin/confirm", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "CONFIRMED"


# ---------------------------------------------------------------- 루틴


def test_routine_add_puts_owned_category(fresh_client):
    client = fresh_client
    token = user_token(client, "consumer_b")
    h = bearer(token)
    r = client.get("/api/v1/routine", headers=h)
    assert r.status_code == 200 and len(r.json()["items"]) == 3

    assert client.post("/api/v1/routine/items", headers=h, json={"category": "TREATMENT", "slot": "AM"}).status_code == 422
    r = client.post("/api/v1/routine/items", headers=h,
                    json={"productId": "prd_treatment_a", "category": "TREATMENT", "slot": "AM"})
    assert r.status_code == 201, r.text
    item = r.json()
    assert item["product"]["id"] == "prd_treatment_a" and item["status"] == "IN_USE" and item["stepOrder"] >= 1
    owned = [c for c in _twin(client, token)["criteria"] if c["key"] == "owned_category"]
    assert owned and "TREATMENT" in owned[0]["value"] and owned[0]["origin"] == "USER_STATED"

    r = client.patch(f"/api/v1/routine/items/{item['id']}", headers=h, json={"status": "OWNED", "stepOrder": 5})
    assert r.status_code == 200 and r.json()["status"] == "OWNED" and r.json()["stepOrder"] == 5
    assert client.delete(f"/api/v1/routine/items/{item['id']}", headers=h).status_code == 204
    assert len(client.get("/api/v1/routine", headers=h).json()["items"]) == 3


# ---------------------------------------------------------------- Twin Test T-08 ~ T-10


def _dim(result, key):
    return next(d for d in result["dimensions"] if d["key"] == key)


def test_t08_fragrance_product_fit_low(client):
    h = bearer(user_token(client))
    for pid in ("prd_sun_d", "prd_serum_a"):
        r = client.post("/api/v1/twin/tests", headers=h, json={"kind": "PRODUCT", "productId": pid})
        assert r.status_code == 201, r.text
        result = r.json()["result"]
        assert _dim(result, "PRODUCT_FIT")["level"] == "LOW"
        assert result["suggestion"] == "LOOK_FOR_OTHERS"
        assert pid not in result["alternatives"]
    # 향료가 없는 상품은 LOW 가 아니다
    r = client.post("/api/v1/twin/tests", headers=h, json={"kind": "PRODUCT", "productId": "prd_sun_a"})
    assert _dim(r.json()["result"], "PRODUCT_FIT")["level"] != "LOW"


def test_t09_no_direct_combo_review(client):
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/tests", headers=h,
                    json={"kind": "COMBINATION", "productId": "prd_sun_a", "withProductIds": ["prd_treatment_a"]})
    assert r.status_code == 201, r.text
    combo = _dim(r.json()["result"], "COMBO_FIT")
    assert combo["noDirectReview"] is True
    assert combo["level"] == "CHECK"
    assert all(e["level"] != "DIRECT_COMBO" for e in combo["evidence"])
    assert "후기는 아직 없어요" in combo["summary"]

    # B 선크림과 A 진정 트리트먼트은 같이 쓴 후기가 있다
    r = client.post("/api/v1/twin/tests", headers=h,
                    json={"kind": "COMBINATION", "productId": "prd_sun_b", "withProductIds": ["prd_treatment_a"]})
    combo = _dim(r.json()["result"], "COMBO_FIT")
    assert combo["noDirectReview"] is False
    assert any(e["level"] == "DIRECT_COMBO" and e["quoteVerified"] for e in combo["evidence"])


def test_t10_set_overlap_buy_single_instead(client):
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/tests", headers=h, json={"kind": "SET", "productId": "prd_set_sun_moist"})
    assert r.status_code == 201, r.text
    result = r.json()["result"]
    overlap = _dim(result, "OVERLAP")
    assert "수분크림" in overlap["summary"]
    assert overlap["level"] == "LOW"
    assert result["suggestion"] == "BUY_SINGLE_INSTEAD"
    assert result["alternatives"] == ["prd_sun_a"]
    benefit = _dim(result, "BENEFIT")
    assert "34달러" in benefit["summary"] and "18달러" in benefit["summary"]  # 금액은 코드 계산


def test_twin_test_list_get_and_trace(client):
    token = user_token(client)
    h = bearer(token)
    r = client.post("/api/v1/twin/tests", headers=h, json={"kind": "ROUTINE", "productId": "prd_sun_b"})
    assert r.status_code == 201, r.text
    created = r.json()
    trace_id = created["ai"]["traceId"]
    assert trace_id
    got = client.get(f"/api/v1/twin/tests/{created['id']}", headers=h)
    assert got.status_code == 200 and got.json()["result"] == created["result"]
    listed = client.get("/api/v1/twin/tests?limit=3", headers=h).json()["items"]
    assert listed and listed[0]["id"] == created["id"]

    trace = client.get(f"/api/v1/traces/{trace_id}", headers=h)
    assert trace.status_code == 200, trace.text
    names = [s["name"] for s in trace.json()["steps"]]
    assert "check_label" in names and "twin_test" in names
    # 남의 기록은 볼 수 없다
    other = bearer(user_token(client, "consumer_b"))
    assert client.get(f"/api/v1/traces/{trace_id}", headers=other).status_code == 404
    assert client.get(f"/api/v1/twin/tests/{created['id']}", headers=other).status_code == 404


def test_all_quotes_are_in_original_text(client):
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/tests", headers=h, json={"kind": "COMBINATION", "productId": "prd_sun_b"})
    from db.models import Review
    from db.session import session_scope

    with session_scope() as db:
        texts = {rv.id: rv.text_original for rv in db.query(Review).all()}
    for d in r.json()["result"]["dimensions"]:
        for e in d["evidence"]:
            if e.get("quote"):
                assert e["quote"] in texts[e["reviewId"]]


# ---------------------------------------------------------------- 추천 T-11, T-12


def _rank(items, pid):
    return next((i["rank"] for i in items if i["product"]["id"] == pid), None)


def test_t11_recommendation_limit_and_excluded(client):
    h = bearer(user_token(client))
    r = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"})
    assert r.status_code == 201, r.text
    data = r.json()
    assert 0 < len(data["items"]) <= 5
    assert "prd_sun_d" in {e["productId"] for e in data["excluded"]}
    assert "prd_sun_d" not in {i["product"]["id"] for i in data["items"]}
    for i in data["items"]:
        assert i["counts"]["matched"] <= i["counts"]["total"]
        assert set(i["fit"]) == {"product", "routine", "benefit"}
    assert [i["rank"] for i in data["items"]] == list(range(1, len(data["items"]) + 1))
    assert data["holdSuggested"] is False
    assert data["ai"]["task"] == "write_pick_reasons" and data["ai"]["mode"] == "FALLBACK_RULE"

    r = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN", "limit": 2})
    assert len(r.json()["items"]) == 2
    assert client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN", "limit": 6}).status_code == 422


def test_t12_hold_reason_fixes_twin_and_set_rank_drops(fresh_client):
    client = fresh_client
    token = user_token(client)
    h = bearer(token)
    first = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    before = _rank(first["items"], "prd_set_sun_moist")
    assert before is not None

    r = client.post(f"/api/v1/recommendations/{first['id']}/feedback", headers=h,
                    json={"productId": "prd_set_sun_moist", "action": "HOLD", "reasonText": T12_REASON})
    assert r.status_code == 200, r.text
    fb = r.json()
    assert fb["signal"]["kind"] == "HOLD"
    assert fb["signal"]["category"] == "ALREADY_OWNED"
    assert fb["signal"]["classifiedBy"] == "RULE"
    # 소비자 A에게는 Twin의 짐작(세트 선호, 확인 전)이 있어 새 제안이 아니라 그 짐작을 고치는 제안이 온다
    assert not [c for c in fb["proposedCriteria"] if c["key"] == "benefit_pref"]
    changes = [c for c in fb["changedCriteria"] if c["before"]["key"] == "benefit_pref"]
    assert len(changes) == 1
    assert changes[0]["before"]["id"] == "crt_a_benefit_pref"
    assert changes[0]["before"]["value"] == "BUNDLE_DISCOUNT" and changes[0]["before"]["origin"] == "AI_INFERRED"
    benefit = [changes[0]["after"]]
    assert benefit[0]["value"] == "COLLAB_GIFT"
    assert benefit[0]["confirmed"] is False and benefit[0]["origin"] == "FEEDBACK"

    from db.models import Signal
    from db.session import session_scope

    with session_scope() as db:
        row = db.get(Signal, fb["signal"]["id"])
        assert row.category == "ALREADY_OWNED" and row.source == "RECOMMENDATION_FEEDBACK"
        assert row.recommendation_id == first["id"] and row.text_original == T12_REASON

    # 확인하기 전에는 추천이 그대로다
    same = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    assert _rank(same["items"], "prd_set_sun_moist") == before

    r = client.patch(f"/api/v1/twin/criteria/{benefit[0]['id']}", headers=h, json={"confirmed": True})
    assert r.status_code == 200
    again = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    after = _rank(again["items"], "prd_set_sun_moist")
    assert after is None or after > before
    # 고친 제안을 확인하면 옛 짐작은 확인 대기 목록에 남지 않는다
    left = [c for c in _twin(client, token)["criteria"] if c["key"] == "benefit_pref"]
    assert [(c["value"], c["confirmed"]) for c in left] == [("COLLAB_GIFT", True)]


def test_hold_suggested_ignores_routine_check_without_routine(fresh_client):
    """루틴을 등록하지 않아 routine 이 CHECK 인 사용자에게 늘 보류를 권하지 않는다(docs/04 9절)."""
    client = fresh_client
    token = _new_user_token("no-routine@example.test")
    h = bearer(token)
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"texture": "light", "avoidIngredients": ["Fragrance"]})
    assert r.status_code == 201, r.text
    data = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    assert data["items"]
    assert any(i["fit"]["routine"] == "CHECK" and i["fit"]["product"] in ("HIGH", "MEDIUM") for i in data["items"])
    assert data["holdSuggested"] is False


def test_feedback_without_reason_and_unknown_product(client):
    h = bearer(user_token(client))
    rec = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    r = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=h,
                    json={"productId": rec["items"][0]["product"]["id"], "action": "APPROVE"})
    # 사유 없는 APPROVE 도 분류하지 않은 ACCEPT 신호를 남긴다(T-39, docs/04 9절)
    assert r.status_code == 200 and r.json()["signal"]["kind"] == "ACCEPT"
    r = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=h,
                    json={"productId": rec["items"][0]["product"]["id"], "action": "HOLD"})
    assert r.status_code == 200 and r.json()["signal"] is None
    r = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=h,
                    json={"productId": "prd_sun_d", "action": "REJECT", "reasonText": "별로"})
    assert r.status_code == 404


def test_llm_calls_are_written_to_db(client):
    from sqlalchemy import func, select

    from db.models import LlmCall
    from db.session import session_scope

    with session_scope() as db:
        before = db.scalar(select(func.count()).select_from(LlmCall).where(LlmCall.task == "write_pick_reasons"))
    h = bearer(user_token(client))
    assert client.post("/api/v1/recommendations", headers=h, json={"category": "MOISTURIZER"}).status_code == 201
    with session_scope() as db:
        after = db.scalar(select(func.count()).select_from(LlmCall).where(LlmCall.task == "write_pick_reasons"))
        row = db.scalars(select(LlmCall).where(LlmCall.task == "write_pick_reasons")).first()
        assert row.created_at is not None and row.error_code == "MOCK_MODE" and row.ok is False
    assert after == before + 1


# ---------------------------------------------------------------- 점검용 공개 경로


def test_demo_consumer_routes(client):
    r = client.get("/api/v1/demo/twin")
    assert r.status_code == 200 and {"criteria", "status"} <= set(r.json())
    r = client.post("/api/v1/demo/twin-tests", json={"productId": "prd_sun_a", "withProductIds": ["prd_treatment_a"]})
    assert r.status_code == 201 and {"result", "ai"} <= set(r.json())
    assert _dim(r.json()["result"], "COMBO_FIT")["noDirectReview"] is True
    r = client.post("/api/v1/demo/recommendations", json={"category": "SUNSCREEN"})
    assert r.status_code == 201 and {"items", "holdSuggested"} <= set(r.json())


def test_admin_token_cannot_use_twin(client):
    from conftest import admin_token

    assert client.get("/api/v1/twin", headers=bearer(admin_token(client))).status_code == 403
    assert client.get("/api/v1/twin").status_code == 401


# llm 고정값은 끝날 때 기록 함수를 메모리로 되돌리므로 이 모듈의 마지막에 둔다
def test_model_quote_not_in_source_is_dropped(fresh_client, llm):
    """모델이 원문에 없는 인용을 내면 걸러지고 코드가 고른 근거로 돌아간다."""
    client = fresh_client
    h = bearer(user_token(client))
    fake_out = {
        "dimensions": [
            {"key": "PRODUCT_FIT", "summary": "가벼운 제형이라 잘 맞아요. 트러블이 생기지 않아요.",
             "evidence": [{"reviewId": "rev_sun_a_01", "quote": "이 선크림은 완벽해요"}]},
            {"key": "BENEFIT", "summary": "50% 할인이에요.", "evidence": []},
        ],
        "regretRisks": ["가격이 12달러라 아까울 수 있어요.", "향은 직접 맡아 봐야 알아요."],
        "suggestion": "HOLD",
    }
    llm("model", client=FakeClient([json.dumps(fake_out, ensure_ascii=False)]))
    r = client.post("/api/v1/twin/tests", headers=h, json={"kind": "PRODUCT", "productId": "prd_sun_a"})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["ai"]["mode"] == "MODEL"
    product_fit = _dim(data["result"], "PRODUCT_FIT")
    assert "트러블" not in product_fit["summary"]
    assert all(e["quote"] != "이 선크림은 완벽해요" for e in product_fit["evidence"])
    assert data["result"]["suggestion"] == "BUY"  # 모델이 HOLD 를 냈어도 제안은 코드가 정한다
    assert data["result"]["regretRisks"] == ["향은 직접 맡아 봐야 알아요."]
    assert "50%" not in (_dim(data["result"], "BENEFIT")["summary"] if any(
        d["key"] == "BENEFIT" for d in data["result"]["dimensions"]) else "")
