"""M4 후기와 검증, 대화: T-04~T-07 과 검색, 임베딩, Twin 에이전트. 실제 모델과 임베딩 API는 부르지 않는다."""

import hashlib
import json
from types import SimpleNamespace

import pytest

from conftest import bearer, user_token

MATCHED = "/api/v1/products/{}/reviews/matched"


def _matched(client, persona, product_id="prd_sun_a"):
    r = client.get(MATCHED.format(product_id), headers=bearer(user_token(client, persona)))
    assert r.status_code == 200, r.text
    return r.json()


def _review_texts():
    from db.models import Review
    from db.session import session_scope

    with session_scope() as db:
        return {rv.id: rv.text_original for rv in db.query(Review).all()}


# ---------------------------------------------------------------- T-06, T-07 맞춤 후기


def test_t06_consumer_a_and_b_get_different_first_review(client):
    a = _matched(client, "consumer_a")
    b = _matched(client, "consumer_b")
    assert a["items"] and b["items"]
    assert a["items"][0]["reviewId"] != b["items"][0]["reviewId"]
    assert 0 < len(a["items"]) <= 5 and a["totalCandidates"] >= len(a["items"])
    # 일치 조건은 후기에 적힌 것만. A는 건성·가벼운 제형·매일 겹쳐 바름, B는 지성·촉촉한 제형·겹쳐 바르지 않음
    first_a = {m["key"] for m in a["items"][0]["matched"]}
    first_b = {m["key"] for m in b["items"][0]["matched"]}
    assert {"skin_type", "layering_frequency"} <= first_a
    assert {"skin_type", "texture", "layering_frequency"} <= first_b
    assert a["insufficient"] is False
    assert a["ai"]["mode"] == "FALLBACK_RULE" and a["ai"]["traceId"]
    for item in a["items"]:
        assert item["dataLabel"] == "SAMPLE"
        for u in item["usedWith"]:
            assert isinstance(u["isInMyRoutine"], bool)
    # 내 루틴(수분크림, 트리트먼트)과 같이 쓴 후기에는 routine 조건이 붙는다
    assert any(m["key"] == "routine" for m in a["items"][0]["matched"])


def test_t07_key_quotes_are_in_original_text(client):
    texts = _review_texts()
    for persona in ("consumer_a", "consumer_b"):
        for pid in ("prd_sun_a", "prd_sun_b", "prd_moist_a"):
            data = _matched(client, persona, pid)
            for item in data["items"]:
                quote = item["keyQuote"]
                assert quote["verified"] is True and quote["text"]
                assert quote["text"] in item["originalText"] == texts[item["reviewId"]]
                # 번역 안 됨(규칙 대체)이면 번역문을 지어내지 않는다
                assert item["translatedText"] is None


def test_insufficient_when_few_reviews_match(fresh_client):
    """기준이 없는 Twin은 일치 조건이 2개 이상인 후기가 없다. 지어내서 채우지 않는다."""
    client = fresh_client
    from core.security import create_token
    from db.session import session_scope
    from services.accounts import create_user

    with session_scope() as db:
        user = create_user(db, email="m4-empty@example.test", display_name="새 사용자", password=None)
        uid = user.id
    h = bearer(create_token(uid, "USER", "user"))
    r = client.get(MATCHED.format("prd_sun_a"), headers=h)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["insufficient"] is True
    assert all(not item["matched"] for item in data["items"])
    assert client.get(MATCHED.format("prd_none"), headers=h).status_code == 404


def test_demo_matched_reviews_route(client):
    r = client.get("/api/v1/demo/reviews/matched", params={"productId": "prd_sun_a"})
    assert r.status_code == 200, r.text
    assert {"items", "insufficient"} <= set(r.json())
    assert r.json()["items"][0]["reviewId"] == _matched(client, "consumer_a")["items"][0]["reviewId"]
    assert client.get("/api/v1/demo/reviews/matched").status_code == 422


def test_helpful_feedback_is_saved_and_used(fresh_client):
    client = fresh_client
    h = bearer(user_token(client, "consumer_b"))
    before = _matched(client, "consumer_b")["items"]
    second = before[1]["reviewId"]
    r = client.post(f"/api/v1/products/prd_sun_a/reviews/{second}/helpful", headers=h, json={"helpful": True})
    assert r.status_code == 204, r.text
    first = before[0]["reviewId"]
    assert client.post(f"/api/v1/products/prd_sun_a/reviews/{first}/helpful", headers=h,
                       json={"helpful": False}).status_code == 204
    assert client.post(f"/api/v1/products/prd_sun_b/reviews/{second}/helpful", headers=h,
                       json={"helpful": True}).status_code == 404
    from sqlalchemy import select

    from db.models import ReviewFeedback
    from db.session import session_scope

    with session_scope() as db:
        rows = db.scalars(select(ReviewFeedback).where(ReviewFeedback.user_id == "usr_consumer_b")).all()
        assert {(r.review_id, r.helpful) for r in rows} == {(second, True), (first, False)}
    after = _matched(client, "consumer_b")["items"]
    pos = {i["reviewId"]: n for n, i in enumerate(after)}
    if len(before[0]["matched"]) == len(before[1]["matched"]):  # 같은 일치 수 안에서 순서가 바뀐다
        assert pos[second] < pos.get(first, 99)


# ---------------------------------------------------------------- 모델 출력 걸러 내기 (T-07)


class _FakeChat:
    """chat.completions.parse/create 를 흉내 낸다. script 의 항목: dict(구조화 답) 또는 ("tool", name, args)."""

    def __init__(self, script, *, default=None):
        self.script = list(script)
        self.default = default
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse, create=self._create))

    def _next(self):
        return self.script.pop(0) if self.script else self.default

    def _parse(self, *, model, messages, response_format, timeout=None, **kw):
        self.calls.append(("parse", response_format.__name__))
        step = self._next()
        if not isinstance(step, dict):
            step = self.default
        raw = json.dumps(step, ensure_ascii=False)
        parsed = response_format.model_validate_json(raw)
        msg = SimpleNamespace(content=raw, parsed=parsed, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")])

    def _create(self, *, model, messages, tools=None, timeout=None, **kw):
        self.calls.append(("create", len(tools or [])))
        step = self._next()
        if isinstance(step, tuple) and step[0] in ("tool", "tools"):
            pairs = [(step[1], step[2])] if step[0] == "tool" else step[1]
            calls = [SimpleNamespace(id=f"call_{len(self.calls)}_{n}", type="function",
                                     function=SimpleNamespace(name=name, arguments=json.dumps(args)))
                     for n, (name, args) in enumerate(pairs)]
            msg = SimpleNamespace(content=None, tool_calls=calls, refusal=None)
        else:
            msg = SimpleNamespace(content="", tool_calls=None, refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")])


@pytest.fixture
def model_mode(monkeypatch):
    from ai import client as ai_client
    from core.config import get_settings

    def configure(fake):
        monkeypatch.setenv("LLM_MODE", "model")
        monkeypatch.setenv("OPENAI_MODEL", "fake-model-for-tests")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        get_settings.cache_clear()
        ai_client.set_openai_client(fake)

    yield configure
    ai_client.set_openai_client(None)
    monkeypatch.undo()
    get_settings.cache_clear()


def test_t07_model_quote_not_in_source_is_dropped(client, model_mode):
    fake_out = {"matches": [
        {"reviewId": "rev_sun_a_01", "matchedKeys": ["skin_type", "sensitivity"], "unmatchedKeys": [],
         "keyQuote": "이 선크림은 완벽해요"},
        {"reviewId": "rev_sun_a_13", "matchedKeys": ["skin_type"], "unmatchedKeys": [],
         "keyQuote": "아이크림 다음에 쓰기 무난했고 촉촉함은 보통이었어요."},
        {"reviewId": "rev_made_up", "matchedKeys": ["skin_type"], "unmatchedKeys": [], "keyQuote": "없는 후기"},
    ]}
    model_mode(_FakeChat([fake_out]))
    data = _matched(client, "consumer_a")
    texts = _review_texts()
    by_id = {i["reviewId"]: i for i in data["items"]}
    assert "rev_made_up" not in by_id
    for item in data["items"]:
        assert item["keyQuote"]["text"] != "이 선크림은 완벽해요"
        assert item["keyQuote"]["text"] in texts[item["reviewId"]]
        assert "sensitivity" not in {m["key"] for m in item["matched"]}  # 후기에 적히지 않은 특성은 넣지 않는다
    if "rev_sun_a_13" in by_id:
        assert by_id["rev_sun_a_13"]["keyQuote"]["text"] == "아이크림 다음에 쓰기 무난했고 촉촉함은 보통이었어요."


# ---------------------------------------------------------------- 검색: 임베딩이 없을 때와 있을 때


def _fake_vector(text: str, dim: int = 1536) -> list[float]:
    vec = [0.0] * dim
    for word in (text or "").split():
        vec[int(hashlib.sha1(word.encode()).hexdigest(), 16) % dim] += 1.0
    vec[0] += 0.01  # 영벡터를 피한다
    return vec


class _FakeEmbeddings:
    def __init__(self, fail=False):
        self.fail = fail
        self.batches = []
        self.embeddings = SimpleNamespace(create=self._create)

    def _create(self, *, model, input, timeout=None, **kw):
        if self.fail:
            raise RuntimeError("down")
        self.batches.append(len(input))
        return SimpleNamespace(data=[SimpleNamespace(index=i, embedding=_fake_vector(t)) for i, t in enumerate(input)])


@pytest.fixture
def embedding_mode(monkeypatch):
    from ai import embeddings
    from core.config import get_settings
    from services.reviews import clear_query_cache

    def configure(fake):
        monkeypatch.setenv("LLM_MODE", "auto")
        monkeypatch.setenv("OPENAI_EMBEDDING_MODEL", "fake-embedding-for-tests")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        get_settings.cache_clear()
        embeddings.set_embedding_client(fake)
        clear_query_cache()

    yield configure
    embeddings.set_embedding_client(None)
    clear_query_cache()
    monkeypatch.undo()
    get_settings.cache_clear()


def _search(product_id="prd_sun_a"):
    from db.session import session_scope
    from services.reviews import build_query, search_reviews

    attrs = {"skinType": "dry", "texturePref": "light", "layersDaily": True}
    with session_scope() as db:
        s = search_reviews(db, product_id, attrs=attrs, query=build_query(attrs, question="트리트먼트 위에 써도 돼?"),
                           routine_categories={"TREATMENT", "MOISTURIZER"})
        return s.mode, [r.id for r in s.reviews]


def test_search_keyword_path_without_embeddings(client):
    mode, ids = _search()
    assert mode == "KEYWORD"
    assert ids and len(ids) <= 25 and len(set(ids)) == len(ids)
    assert ids[0] == "rev_sun_a_01"  # 겹침 수가 가장 많은 후기


def test_search_vector_path_with_fake_embeddings_and_fill_once(fresh_client, embedding_mode):
    from sqlalchemy import func, select

    from db.models import Review
    from db.session import session_scope
    from services.review_embeddings import fill_missing_embeddings

    fake = _FakeEmbeddings()
    embedding_mode(fake)
    filled = fill_missing_embeddings(batch_size=50)
    with session_scope() as db:
        total = db.scalar(select(func.count()).select_from(Review).where(Review.source == "SEED"))
        embedded = db.scalar(select(func.count(Review.embedding)))
    assert filled == total == embedded
    assert fake.batches and max(fake.batches) <= 50  # 여러 건을 묶어 보낸다
    assert fill_missing_embeddings() == 0  # 다시 시작해도 이미 채운 것은 다시 만들지 않는다

    mode, ids = _search()
    assert mode == "VECTOR"
    assert ids and len(ids) <= 25 and len(set(ids)) == len(ids)
    # 같은 함수 뒤의 두 경로가 모두 맞춤 후기를 돌려준다
    data = _matched(fresh_client, "consumer_a")
    assert data["items"] and all(i["keyQuote"]["verified"] for i in data["items"])


def test_embedding_failure_falls_back_to_keyword(fresh_client, embedding_mode):
    from services.review_embeddings import fill_missing_embeddings, start_background_fill

    embedding_mode(_FakeEmbeddings(fail=True))
    assert fill_missing_embeddings() == 0
    thread = start_background_fill()
    if thread is not None:
        thread.join(timeout=10)
    mode, ids = _search()
    assert mode == "KEYWORD" and ids
    assert _matched(fresh_client, "consumer_b")["items"]


def test_embedding_skipped_in_mock_mode(client):
    from ai.embeddings import embed_texts, embedding_available
    from services.review_embeddings import start_background_fill

    assert embedding_available() is False
    assert embed_texts(["a"]) is None
    assert start_background_fill() is None


# ---------------------------------------------------------------- Twin 에이전트 대화


def _tool_steps(client, h, trace_id):
    r = client.get(f"/api/v1/traces/{trace_id}", headers=h)
    assert r.status_code == 200, r.text
    return [s["name"] for s in r.json()["steps"] if s["type"] == "tool"]


def test_chat_mock_calls_tools_in_fixed_order(client):
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/chat", headers=h, json={
        "message": "지금 쓰는 트리트먼트 위에 이 선크림 써도 돼?", "context": {"productId": "prd_sun_a"}})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ai"]["mode"] == "FALLBACK_RULE" and data["ai"]["task"] == "twin_chat"
    names = _tool_steps(client, h, data["ai"]["traceId"])
    assert names == ["get_twin", "get_routine", "get_product", "find_reviews", "check_label"]
    assert "같이 쓴 후기는 아직 없어요" in data["reply"]
    assert data["evidence"] and all(e["quoteVerified"] for e in data["evidence"])
    texts = _review_texts()
    for e in data["evidence"]:
        assert e["quote"] in texts[e["reviewId"]]
    assert data["conversationId"].startswith("cnv_")
    # 같은 대화를 이어 간다. 남의 대화는 404
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "향은 어때요?",
                                                          "conversationId": data["conversationId"]})
    assert r.status_code == 200 and r.json()["conversationId"] == data["conversationId"]
    other = bearer(user_token(client, "consumer_b"))
    assert client.post("/api/v1/twin/chat", headers=other, json={
        "message": "안녕", "conversationId": data["conversationId"]}).status_code == 404


def test_chat_mock_proposes_change_to_inferred_benefit(fresh_client):
    client = fresh_client
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/chat", headers=h, json={
        "message": "크림은 집에 남았어요. 파우치가 마음에 든 거예요", "context": {"productId": "prd_set_sun_moist"}})
    assert r.status_code == 200, r.text
    data = r.json()
    names = _tool_steps(client, h, data["ai"]["traceId"])
    assert len(names) <= 6 and names[-1] == "propose_criterion"
    assert names[:5] == ["get_twin", "get_routine", "get_product", "find_reviews", "check_label"]
    change = next(c for c in data["changedCriteria"] if c["before"]["key"] == "benefit_pref")
    assert change["before"]["value"] == "BUNDLE_DISCOUNT" and change["after"]["value"] == "COLLAB_GIFT"
    assert change["after"]["confirmed"] is False
    assert "특정 굿즈 선호" in data["reply"]


def test_chat_english_reply_without_product(client):
    h = bearer(user_token(client, "consumer_b"))
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "Can you help me with my skincare?"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["followUpQuestion"] and not any("가" <= ch <= "힣" for ch in data["reply"])
    assert data["recommendation"] is None
    # 종류를 말하며 골라 달라고 하면 규칙 대체도 추천을 돌린다(T-49). 답은 영어 고정 문장
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "Can you help me pick a sunscreen?"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["recommendation"] is not None and not any("가" <= ch <= "힣" for ch in data["reply"])


def test_chat_model_tool_calls_capped_at_six_and_guarded(fresh_client, model_mode):
    client = fresh_client
    script = [("tool", "get_twin", {}), ("tool", "get_routine", {}),
              ("tool", "get_product", {"product_id": "prd_sun_a"}),
              ("tool", "find_reviews", {"product_id": "prd_sun_a", "situation": None}),
              ("tool", "check_label", {"product_id": "prd_sun_a"}),
              # 여섯째 요청에서 도구 둘을 부르려 해도 6번째까지만 실행한다
              ("tools", [("calc_offer", {"product_id": "prd_sun_a", "promotion_id": None}), ("get_twin", {})]),
              ("tool", "get_twin", {})]
    final = {"reply": "가벼운 제형이라 잘 맞아요. 트러블이 생기지 않아요. 지금 12달러예요. "
                      "후기에 \"이 선크림은 완벽해요\"라는 말이 있어요. 트리트먼트와 같이 쓴 후기는 아직 없어요.",
             "followUpQuestion": "트리트먼트는 매일 쓰세요? 향은 괜찮으세요?",
             "evidenceReviewIds": ["rev_sun_a_01", "rev_made_up"]}
    fake = _FakeChat(script, default=final)
    model_mode(fake)
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "트리트먼트 위에 써도 돼?",
                                                          "context": {"productId": "prd_sun_a"}})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ai"]["mode"] == "MODEL"
    names = _tool_steps(client, h, data["ai"]["traceId"])
    assert names == ["get_twin", "get_routine", "get_product", "find_reviews", "check_label", "calc_offer"]
    assert sum(1 for kind, _ in fake.calls if kind == "create") == 6
    reply = data["reply"]
    assert "트러블" not in reply and "12달러" not in reply and "완벽해요" not in reply
    assert "같이 쓴 후기는 아직 없어요" in reply
    assert "18달러" in reply  # 금액은 calc_offer 의 코드 문장
    assert data["followUpQuestion"] == "트리트먼트는 매일 쓰세요?"
    assert [e["reviewId"] for e in data["evidence"]] == ["rev_sun_a_01"]


def test_chat_model_failure_falls_back_with_tools_so_far(fresh_client, model_mode):
    client = fresh_client
    fake = _FakeChat([("tool", "get_twin", {})], default=None)  # 두 번째 요청에서 실패

    def broken(**kw):
        raise RuntimeError("boom")

    calls = {"n": 0}
    original = fake.chat.completions.create

    def create(**kw):
        calls["n"] += 1
        return original(**kw) if calls["n"] == 1 else broken(**kw)

    fake.chat.completions.create = create
    model_mode(fake)
    h = bearer(user_token(client))
    r = client.post("/api/v1/twin/chat", headers=h, json={"message": "이거 괜찮아요?",
                                                          "context": {"productId": "prd_sun_d"}})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ai"]["mode"] == "FALLBACK_RULE"
    names = _tool_steps(client, h, data["ai"]["traceId"])
    assert names == ["get_twin", "get_routine", "get_product", "find_reviews", "check_label"]
    assert "향료" in data["reply"]


# ---------------------------------------------------------------- T-04, T-05 검증


def _session(client, h, kind="CALIBRATION", count=4):
    r = client.post("/api/v1/twin/validation/sessions", headers=h, json={"kind": kind, "count": count})
    return r


def test_t04_prediction_saved_first_and_hidden_until_answer(fresh_client):
    client = fresh_client
    h = bearer(user_token(client))
    r = _session(client, h)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["session"]["kind"] == "CALIBRATION" and data["session"]["total"] == 4
    assert data["session"]["twinVersion"] >= 1
    raw = json.dumps(data, ensure_ascii=False)
    assert "predicted" not in raw.lower() and "reason" not in raw.lower()  # 답하기 전에는 예상을 내보내지 않는다

    from db.models import ValidationItem
    from db.session import session_scope

    with session_scope() as db:
        for item in data["items"]:
            row = db.get(ValidationItem, item["id"])
            assert row.predicted_at is not None and row.predicted_option and row.predicted_mode == "FALLBACK_RULE"
            assert row.actual_option is None

    first = data["items"][0]
    keys = [o["key"] for o in first["options"]]
    assert client.post(f"/api/v1/twin/validation/items/{first['id']}/answer", headers=h,
                       json={"optionKey": "Z"}).status_code == 422
    r = client.post(f"/api/v1/twin/validation/items/{first['id']}/answer", headers=h, json={"optionKey": keys[0]})
    assert r.status_code == 200, r.text
    ans = r.json()
    from datetime import datetime

    def at(s):
        return datetime.fromisoformat(s.replace("Z", "+00:00"))

    assert at(ans["answeredAt"]) > at(ans["predictedAt"])
    assert ans["predictedOptionKey"] in keys and ans["predictedReason"]
    assert ans["match"] == (ans["predictedOptionKey"] == keys[0])
    assert ans["session"]["answered"] == 1 and ans["session"]["total"] == 4
    # 같은 문항에 두 번 답하면 409
    assert client.post(f"/api/v1/twin/validation/items/{first['id']}/answer", headers=h,
                       json={"optionKey": keys[0]}).status_code == 409
    # 남의 문항은 404
    other = bearer(user_token(client, "consumer_b"))
    assert client.post(f"/api/v1/twin/validation/items/{data['items'][1]['id']}/answer", headers=other,
                       json={"optionKey": "A"}).status_code == 404

    # 나머지를 예상과 다르게 답해 불일치 이유를 받는다
    mismatched = None
    for item in data["items"][1:]:
        with session_scope() as db:
            predicted = db.get(ValidationItem, item["id"]).predicted_option
        pick = next(o["key"] for o in item["options"] if o["key"] != predicted)
        r = client.post(f"/api/v1/twin/validation/items/{item['id']}/answer", headers=h, json={"optionKey": pick})
        assert r.status_code == 200 and r.json()["match"] is False
        mismatched = item
    assert r.json()["session"]["answered"] == 4
    r = client.post(f"/api/v1/twin/validation/items/{mismatched['id']}/mismatch-reason", headers=h,
                    json={"text": "파우치가 마음에 들어서 골랐어요"})
    assert r.status_code == 200, r.text
    fix = r.json()
    suggested = fix["proposedCriteria"] + [c["after"] for c in fix["changedCriteria"]]
    assert suggested and all(c["origin"] == "VALIDATION" and c["confirmed"] is False for c in suggested)
    if ans["match"]:
        assert client.post(f"/api/v1/twin/validation/items/{first['id']}/mismatch-reason", headers=h,
                           json={"text": "그냥"}).status_code == 409

    summary = client.get("/api/v1/twin/validation/summary", headers=h).json()
    assert summary["calibration"]["total"] == 4
    assert summary["calibration"]["match"] == (1 if ans["match"] else 0)
    assert summary["sessions"][0]["id"] == data["session"]["id"] and summary["sessions"][0]["completedAt"]
    assert summary["byVersion"][0]["kind"] == "CALIBRATION"
    twin = client.get("/api/v1/twin", headers=h).json()
    assert twin["validation"]["calibration"]["total"] == 4


def test_t05_holdout_never_overlaps_calibration(fresh_client):
    client = fresh_client
    h = bearer(user_token(client, "consumer_b"))
    cal = _session(client, h, "CALIBRATION", 8).json()
    from db.models import ValidationItem, ValidationQuestion
    from db.session import session_scope

    def question_ids(session_items):
        with session_scope() as db:
            return {db.get(ValidationItem, i["id"]).question_id for i in session_items}

    cal_q = question_ids(cal["items"])
    seen_holdout = set()
    for _ in range(2):
        r = _session(client, h, "HOLDOUT", 4)
        assert r.status_code == 201, r.text
        hold_q = question_ids(r.json()["items"])
        assert not hold_q & cal_q and not hold_q & seen_holdout
        with session_scope() as db:
            assert all(db.get(ValidationQuestion, q).pool == "HOLDOUT" for q in hold_q)
        seen_holdout |= hold_q
    # 재검증 문항을 다 쓰면 409
    assert _session(client, h, "HOLDOUT", 4).status_code == 409
    assert client.get("/api/v1/twin/validation/summary", headers=h).json()["holdout"]["total"] == 0
