"""M7 소비자 정리: T-38, T-39 와 잘 맞았던 제품으로 Twin 만들기. LLM_MODE=mock(규칙 대체), 마지막 테스트만 가짜 모델."""

import json

from ai_fakes import FakeClient, llm  # noqa: F401
from conftest import bearer, user_token

LIKED = ["prd_sun_a", "prd_moist_b"]


def _new_user_token(email: str) -> str:
    from core.security import create_token
    from db.session import session_scope
    from services.accounts import create_user

    with session_scope() as db:
        user = create_user(db, email=email, display_name="새 사용자", password=None)
        user_id = user.id
    return create_token(user_id, "USER", "user")


def _sunscreen_pick(client, h):
    r = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"})
    assert r.status_code == 201, r.text
    data = r.json()
    item = next((i for i in data["items"] if i["product"]["id"] == "prd_sun_d"), None)
    excluded = {e["productId"] for e in data["excluded"]}
    return data, item, excluded


# ---------------------------------------------------------------- T-38


def test_t38_liked_products_infer_fragrance_and_confirm_changes_pick(fresh_client):
    client = fresh_client
    h = bearer(_new_user_token("t38@example.test"))
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"likedProductIds": LIKED})
    assert r.status_code == 201, r.text
    data = r.json()

    avoid = [c for c in data["twin"]["criteria"] if c["key"] == "avoid_ingredient"]
    assert len(avoid) == 1
    avoid = avoid[0]
    assert avoid["value"] == "Fragrance"
    assert avoid["origin"] == "AI_INFERRED" and avoid["confirmed"] is False and avoid["required"] is False
    assert "Sun" in avoid["sourceUtterance"] or "향료" in avoid["sourceUtterance"]
    # skin_type 은 제품에서 만들지 않고 묻는다
    assert not [c for c in data["twin"]["criteria"] if c["key"] == "skin_type"]
    assert data["followUpQuestion"]

    report = data["report"]
    assert report and report["summary"]
    finding = next(f for f in report["findings"] if f["criterionId"] == avoid["id"])
    assert finding["text"]
    assert {b["productId"] for b in finding["basis"]} == set(LIKED)
    assert all(b["field"] == "ingredient" for b in finding["basis"])
    # 모든 짐작이 Twin의 기준과 이어진다
    ids = {c["id"] for c in data["twin"]["criteria"]}
    assert all(f["criterionId"] in ids for f in report["findings"])

    # 확인 전: 짐작은 순위에 쓰이지 않는다
    before, item_before, excluded_before = _sunscreen_pick(client, h)
    assert "prd_sun_d" not in excluded_before
    assert item_before is not None
    assert not [r for r in item_before["expectedDownsides"] if "향료" in r]

    r = client.patch(f"/api/v1/twin/criteria/{avoid['id']}", headers=h, json={"confirmed": True})
    assert r.status_code == 200, r.text

    # 확인 뒤: 향료 표기 상품이 걸린다
    after, item_after, excluded_after = _sunscreen_pick(client, h)
    # required 가 아닌 짐작이라 제외하지 않고 순위가 내려간다(지금은 다섯 개 밖으로 밀린다)
    assert "prd_sun_d" not in excluded_after
    if item_after is not None:
        assert item_after["counts"]["conflicts"] > item_before["counts"]["conflicts"]
        assert item_after["rank"] > item_before["rank"]
        assert [r for r in item_after["expectedDownsides"] if "향료" in r]
    assert item_after is None or item_after["rank"] > item_before["rank"]


def test_t38_unknown_product_is_422_and_no_twin(fresh_client):
    client = fresh_client
    h = bearer(_new_user_token("t38-422@example.test"))
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"likedProductIds": ["prd_sun_a", "prd_nope"]})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get("/api/v1/twin", headers=h).status_code == 404
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"likedProductIds": ["a", "b", "c", "d"]})
    assert r.status_code == 422


# ---------------------------------------------------------------- T-39


def test_t39_approve_without_reason_leaves_accept_signal(fresh_client):
    from sqlalchemy import select

    from db.models import Signal
    from db.session import session_scope

    client = fresh_client
    h = bearer(user_token(client))
    rec = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN"}).json()
    pid = rec["items"][0]["product"]["id"]
    r = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=h,
                    json={"productId": pid, "action": "APPROVE"})
    assert r.status_code == 200, r.text
    sig = r.json()["signal"]
    assert sig["kind"] == "ACCEPT" and sig["category"] == "OTHER" and sig["classifiedBy"] == "RULE"
    assert r.json()["proposedCriteria"] == [] and r.json()["changedCriteria"] == []

    with session_scope() as db:
        rows = list(db.scalars(select(Signal).where(Signal.recommendation_id == rec["id"])))
        assert len(rows) == 1
        row = rows[0]
        assert row.id == sig["id"] and row.kind == "ACCEPT" and row.product_id == pid
        assert row.source == "RECOMMENDATION_FEEDBACK"


# ---------------------------------------------------------------- 지시서의 추가 항목


def test_bootstrap_without_liked_products_works_as_before(fresh_client):
    client = fresh_client
    token = _new_user_token("legacy@example.test")
    h = bearer(token)
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"texture": "light", "avoidIngredients": ["Fragrance"]})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["report"] is None
    crit = {c["key"]: c for c in data["twin"]["criteria"]}
    assert crit["texture"]["origin"] == "USER_STATED" and crit["texture"]["confirmed"] is True
    assert crit["avoid_ingredient"]["required"] is True
    assert data["ai"]["task"] == "next_question"
    assert client.get("/api/v1/routine", headers=h).json()["items"] == []


def test_liked_products_without_common_label_gives_empty_findings(fresh_client):
    client = fresh_client
    h = bearer(_new_user_token("nocommon@example.test"))
    # 제형, 향, 마무리가 모두 다르고 prd_sun_d 에는 향료가 있다. 주요 성분도 겹치지 않는다
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"likedProductIds": ["prd_sun_d", "prd_sun_b"]})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["report"]["findings"] == []
    assert data["report"]["summary"]
    assert not [c for c in data["twin"]["criteria"] if c["origin"] == "AI_INFERRED"]


def test_liked_products_go_to_routine_once_and_note_is_inferred(fresh_client):
    client = fresh_client
    h = bearer(_new_user_token("routine-liked@example.test"))
    r = client.post("/api/v1/routine/items", headers=h,
                    json={"productId": "prd_sun_a", "category": "SUNSCREEN", "slot": "AM"})
    assert r.status_code in (200, 201), r.text
    r = client.post("/api/v1/twin/bootstrap", headers=h,
                    json={"likedProductIds": LIKED, "likedNote": "가벼운 제형이라 좋았어요."})
    assert r.status_code == 201, r.text
    data = r.json()
    items = client.get("/api/v1/routine", headers=h).json()["items"]
    by_product = {}
    for i in items:
        by_product.setdefault(i["product"]["id"], []).append(i)
    assert len(by_product["prd_sun_a"]) == 1 and by_product["prd_sun_a"][0]["slot"] == "AM"
    moist = by_product["prd_moist_b"]
    assert len(moist) == 1 and moist[0]["status"] == "IN_USE" and moist[0]["slot"] == "BOTH"
    # 한 줄 메모에서 뽑은 값은 확인 전 짐작
    texture = [c for c in data["twin"]["criteria"] if c["key"] == "texture"]
    assert texture and all(c["origin"] == "AI_INFERRED" and not c["confirmed"] for c in texture)


def test_single_product_uses_its_labels_without_prefer_ingredient(fresh_client):
    client = fresh_client
    h = bearer(_new_user_token("single@example.test"))
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"likedProductIds": ["prd_sun_a"]})
    assert r.status_code == 201, r.text
    data = r.json()
    keys = {c["key"]: c["value"] for c in data["twin"]["criteria"] if c["origin"] == "AI_INFERRED"}
    assert keys.get("texture") == "light" and keys.get("scent") == "none" and keys.get("finish") == "natural"
    assert keys.get("avoid_ingredient") == "Fragrance"
    assert "prefer_ingredient" not in keys
    assert len(data["report"]["findings"]) == 4


def test_shared_key_ingredient_becomes_prefer_ingredient():
    from types import SimpleNamespace

    from services.twin import guess_from_products

    def product(pid, keys, label="Water, Glycerin"):
        return SimpleNamespace(id=pid, name=pid, texture=None, scent=None, finish=None,
                               key_ingredients=keys, full_ingredients=label)

    guesses = guess_from_products([
        product("p1", ["Niacinamide", "Panthenol", "Fragrance/Parfum", "Squalane"]),
        product("p2", ["panthenol", "Niacinamide", "Fragrance/Parfum", "Squalane"]),
    ])
    prefer = [g for g in guesses if g.key == "prefer_ingredient"]
    # 두 개까지, 향료는 선호 성분으로 만들지 않는다
    assert [g.value for g in prefer] == ["Niacinamide", "Panthenol"]
    assert [b[2] for b in prefer[1].basis] == ["Panthenol", "panthenol"]
    assert [g.key for g in guesses if g.key == "avoid_ingredient"] == ["avoid_ingredient"]


# llm 고정값은 끝날 때 기록 함수를 메모리로 되돌리므로 이 모듈의 마지막에 둔다
def test_model_report_with_numbers_or_assertions_falls_back_to_rule(fresh_client, llm):
    client = fresh_client
    h = bearer(_new_user_token("model-report@example.test"))
    report = {
        "summary": "고르신 제품 2개 모두 향료가 없어요.",
        "texts": [
            {"key": "f1", "text": "향 없는 제품을 고르시는 편 같아요."},
            {"key": "f2", "text": "향료가 없어서 피부에 안전해요."},
            {"key": "f9", "text": "입력에 없는 짐작이에요."},
        ],
    }
    question = {"question": "피부 타입이 어느 쪽에 가까워요?", "targetKey": "skin_type"}
    llm("model", client=FakeClient([json.dumps(report, ensure_ascii=False), json.dumps(question, ensure_ascii=False)]))
    r = client.post("/api/v1/twin/bootstrap", headers=h, json={"likedProductIds": LIKED})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["ai"]["mode"] == "MODEL"
    out = data["report"]
    crit = {c["id"]: c for c in data["twin"]["criteria"]}
    texts = {crit[f["criterionId"]]["key"]: f["text"] for f in out["findings"]}
    assert texts["scent"] == "향 없는 제품을 고르시는 편 같아요."              # 모델 문장을 그대로 쓴다
    assert texts["avoid_ingredient"] == "향료가 없는 제품을 고르시는 편 같아요."   # 단정 → 규칙 문장
    assert "2" not in out["summary"] and out["summary"] == "고르신 제품들의 표기에서 공통점을 찾았어요. 맞는지 알려 주세요."
    assert len(out["findings"]) == 2
