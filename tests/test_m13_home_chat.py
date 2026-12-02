"""M13 내 Twin 홈의 질문 칸: 대화 에이전트의 find_products, recommend 도구와 규칙 대체(T-49). LLM_MODE=mock."""

import json

from conftest import bearer, user_token

CHAT = "/api/v1/twin/chat"
ASK = "아침에 쓸 20달러 이하 선크림 추천해 줘"


def _state(db, message: str):
    from ai.trace import Trace
    from ai.twin_agent import AgentState
    from db.models import User

    user = db.get(User, "usr_consumer_a")
    return AgentState(db=db, user=user, message=message, lang="ko", product_id=None, promotion_id=None,
                      trace=Trace(agent="twin_agent", owner_id=user.id))


def test_find_products_returns_seed_product_by_name(client):
    from ai.twin_agent import run_tool
    from db.models import Product
    from db.session import session_scope

    with session_scope() as db:
        product = db.get(Product, "prd_sun_a")
        state = _state(db, f"{product.name} 발라 봐도 될까?")
        out = run_tool(state, "find_products", {"query": product.name})
        assert "prd_sun_a" in [p["id"] for p in out["items"]]
        assert len(out["items"]) <= 5
        assert set(out["items"][0]) == {"id", "name", "brand", "category"}
        # 찾지 못하면 빈 목록(모델은 ID 를 짐작하지 않는다)
        assert run_tool(state, "find_products", {"query": "없는상품이름zzz"})["items"] == []


def test_recommend_tool_matches_recommendations_api(client):
    from ai.twin_agent import run_tool
    from db.session import session_scope

    h = bearer(user_token(client, "consumer_a"))
    r = client.post("/api/v1/recommendations", headers=h, json={"category": "SUNSCREEN", "question": ASK})
    assert r.status_code == 201, r.text
    api_order = [i["product"]["id"] for i in r.json()["items"]]
    with session_scope() as db:
        state = _state(db, ASK)
        out = run_tool(state, "recommend", {"category": "SUNSCREEN", "question": ASK})
        assert [i["productId"] for i in out["items"]] == api_order[:3]
        assert [i.product.id for i in state.recommendation.items] == api_order
        assert out["context"]["timeOfDay"] == "AM" and out["context"]["budgetUsd"] == 20
        assert out["context"]["budgetFromQuestion"] is True


def test_chat_recommends_with_question_context_in_mock(client):
    h = bearer(user_token(client, "consumer_a"))
    r = client.post(CHAT, headers=h, json={"message": ASK})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ai"]["mode"] == "FALLBACK_RULE"
    assert body["reply"].startswith("내 Twin 기준으로 골라 봤어요.")
    rec = body["recommendation"]
    assert rec is not None and rec["items"]
    assert rec["context"]["timeOfDay"]["value"] == "AM"
    assert rec["context"]["budgetUsd"] == {"value": 20, "source": "QUESTION"}
    # 20달러를 넘는 상품은 excluded 에 있고 목록에는 없다(가격은 코드가 비교한다)
    over = [e for e in rec["excluded"] if e["reason"].startswith("이번 예산")]
    assert over
    assert not {e["productId"] for e in over} & {i["product"]["id"] for i in rec["items"]}
    # 이어 묻기: 같은 대화
    r2 = client.post(CHAT, headers=h, json={"message": "고마워", "conversationId": body["conversationId"]})
    assert r2.status_code == 200 and r2.json()["conversationId"] == body["conversationId"]


def test_chat_recommends_for_find_request_in_mock(client):
    h = bearer(user_token(client, "consumer_a"))
    r = client.post(CHAT, headers=h, json={"message": "나랑 잘 맞는 선크림을 찾는다"})
    assert r.status_code == 200, r.text
    rec = r.json()["recommendation"]
    assert rec is not None and 1 <= len(rec["items"]) <= 5


def test_chat_without_recommend_request_has_no_recommendation(client):
    h = bearer(user_token(client, "consumer_a"))
    for message in ("안녕", "선크림 바르는 순서가 궁금해"):
        r = client.post(CHAT, headers=h, json={"message": message})
        assert r.status_code == 200, r.text
        assert r.json()["recommendation"] is None


def test_message_text_not_in_response_or_llm_calls(client):
    from sqlalchemy import select

    from db.models import LlmCall
    from db.session import session_scope

    message = "밤에 쓸 수분크림 골라 줘 비밀문장q7x"
    h = bearer(user_token(client, "consumer_a"))
    r = client.post(CHAT, headers=h, json={"message": message})
    assert r.status_code == 200, r.text
    assert r.json()["recommendation"] is not None
    assert "비밀문장q7x" not in r.text
    with session_scope() as db:
        rows = db.scalars(select(LlmCall)).all()
        dumped = json.dumps([{c.name: getattr(row, c.name) for c in LlmCall.__table__.columns} for row in rows],
                            ensure_ascii=False, default=str)
    assert "비밀문장q7x" not in dumped
