"""M9-A 조건이 붙은 기준의 적용. 기준: docs/06 12절, docs/04 9절. LLM_MODE=mock(규칙 대체)."""

import pytest

from conftest import bearer, user_token


def _new_user(email: str, *, first_time: list[str] | None = None) -> tuple[str, str]:
    from core.security import create_token
    from db.models import Twin
    from db.session import session_scope
    from services.accounts import create_user
    from core.ids import new_id

    with session_scope() as db:
        user = create_user(db, email=email, display_name="새 사용자", password=None)
        if first_time is not None:
            user.first_time_categories = first_time
        twin = Twin(id=new_id("twn"), user_id=user.id, status="DRAFT", summary="", version=1)
        db.add(twin)
        db.flush()
        user_id, twin_id = user.id, twin.id
    return create_token(user_id, "USER", "user"), twin_id


def _add_criterion(twin_id: str, key: str, value, *, condition: str | None, required: bool = False) -> str:
    from db.models import Twin
    from db.session import session_scope
    from services.twin import _new_criterion

    with session_scope() as db:
        twin = db.get(Twin, twin_id)
        c = _new_criterion(twin, key, value, origin="USER_STATED", confirmed=True, required=required,
                           condition=condition)
        db.add(c)
        db.flush()
        return c.id


def _pick(client, h, category: str, **extra) -> dict:
    r = client.post("/api/v1/recommendations", headers=h, json={"category": category, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _item(data: dict, product_id: str) -> dict | None:
    return next((i for i in data["items"] if i["product"]["id"] == product_id), None)


def _ids(notes: list[dict]) -> set[str]:
    return {n["criterionId"] for n in notes}


# ---------------------------------------------------------------- 낱말 표 (코드만)


@pytest.mark.parametrize("text, frame", [
    ("아침에는", ("time_of_day", "AM")),
    ("외출 전에 바를 때", ("time_of_day", "AM")),
    ("in the morning", ("time_of_day", "AM")),
    ("밤에는", ("time_of_day", "PM")),
    ("자기 전에", ("time_of_day", "PM")),
    ("before bed", ("time_of_day", "PM")),
    ("처음 쓰는 선크림이면", ("first_time", "true")),
    ("if I'm trying a new brand", ("first_time", "true")),
    ("여름에는", ("season", "summer")),
    ("추울 때", ("season", "winter")),
    ("아침저녁 모두", None),
    ("가격이 낮으면", None),
    ("기분이 좋을 때", None),
    ("", None),
])
def test_parse_condition_word_table(text, frame):
    from services.conditions import parse_condition

    assert parse_condition(text) == frame


def test_question_words_and_sources():
    from services.conditions import build_context

    ctx = build_context("MOISTURIZER", question="자기 전에 바를 크림 골라 줘")
    assert (ctx.time_of_day, ctx.time_source) == ("PM", "QUESTION")
    ctx = build_context("SUNSCREEN")
    assert (ctx.time_of_day, ctx.time_source) == ("AM", "CATEGORY")
    ctx = build_context("SUNSCREEN", time_of_day="PM", question="아침에 쓸 거예요")
    assert (ctx.time_of_day, ctx.time_source) == ("PM", "REQUEST")
    ctx = build_context("MOISTURIZER", question="여름에 쓸 크림")
    assert (ctx.season, ctx.season_source, ctx.time_of_day) == ("summer", "QUESTION", None)
    assert build_context("MOISTURIZER").time_of_day is None


def test_first_time_is_decided_per_product_kind():
    from services.conditions import build_context

    ctx = build_context("SUNSCREEN", first_time_categories=["SUNSCREEN"])
    assert ctx.first_time_for({"SUNSCREEN"}, set()) == "true"
    assert ctx.first_time_for({"MOISTURIZER"}, {"MOISTURIZER"}) == "false"
    assert ctx.first_time_for({"SERUM"}, set()) is None


@pytest.mark.parametrize("value, mapped", [
    ("가볍게 발리는", "light"),
    ("산뜻한", "light"),
    ("묽은", "light"),
    ("thin", "light"),
    ("lightweight", "light"),
    ("촉촉한", "moist"),
    ("꾸덕한", "rich"),
    ("리치한", "rich"),
    ("heavy", "rich"),
    ("가볍지 않은", None),
    ("not too light", None),
])
def test_texture_vocabulary(value, mapped):
    from ai.tasks.extract_criteria import vocab_value

    assert vocab_value("texture", value) == mapped


@pytest.mark.parametrize("key, value, mapped", [
    ("finish", "보송한", "matte"),
    ("finish", "윤광", "dewy"),
    ("finish", "satin", "natural"),
    ("scent", "향이 없는", "none"),
    ("scent", "꽃향", "floral"),
    ("scent", "허브향", "herbal"),
])
def test_finish_and_scent_vocabulary(key, value, mapped):
    from ai.tasks.extract_criteria import vocab_value

    assert vocab_value(key, value) == mapped


# ---------------------------------------------------------------- 추천 (API)


def test_morning_texture_applies_in_morning_and_is_skipped_at_night(fresh_client):
    client = fresh_client
    token, twin_id = _new_user("m9-am@example.test")
    h = bearer(token)
    cid = _add_criterion(twin_id, "texture", "light", condition="아침에는")

    am = _pick(client, h, "SUNSCREEN", context={"timeOfDay": "AM"})
    assert am["context"]["timeOfDay"] == {"value": "AM", "source": "REQUEST"}
    assert _ids(am["conditional"]["applied"]) == {cid}
    assert not am["conditional"]["skipped"] and not am["conditional"]["unknown"]
    assert am.get("contextQuestion") is None
    light = _item(am, "prd_sun_a")
    assert light is not None and light["counts"]["matched"] >= 1
    assert any("아침에" in r for r in light["reasons"])
    note = am["conditional"]["applied"][0]
    assert note["label"] == "아침에 가벼운 제형" and note["reason"]

    pm = _pick(client, h, "SUNSCREEN", context={"timeOfDay": "PM"})
    assert pm["context"]["timeOfDay"] == {"value": "PM", "source": "REQUEST"}
    assert _ids(pm["conditional"]["skipped"]) == {cid}
    assert not pm["conditional"]["applied"] and not pm["conditional"]["unknown"]
    light_pm = _item(pm, "prd_sun_a")
    assert light_pm is not None
    assert light_pm["counts"] == {"matched": 0, "conflicts": 0, "total": 0}
    assert not any("가벼운" in r for r in light_pm["reasons"])


def test_unknown_time_gives_question_and_category_default_needs_none(fresh_client):
    client = fresh_client
    token, twin_id = _new_user("m9-unknown@example.test")
    h = bearer(token)
    cid = _add_criterion(twin_id, "texture", "light", condition="아침에는")

    cream = _pick(client, h, "MOISTURIZER")
    assert cream["context"].get("timeOfDay") is None
    assert _ids(cream["conditional"]["unknown"]) == {cid}
    q = cream["contextQuestion"]
    assert q["slot"] == "time_of_day" and q["text"]
    assert [o["value"] for o in q["options"]] == ["AM", "PM"]
    for i in cream["items"]:
        assert i["counts"]["matched"] == 0 and i["counts"]["conflicts"] == 0

    night = _pick(client, h, "MOISTURIZER", question="자기 전에 바를 크림 골라 줘")
    assert night["context"]["timeOfDay"] == {"value": "PM", "source": "QUESTION"}
    assert _ids(night["conditional"]["skipped"]) == {cid}
    assert night.get("contextQuestion") is None

    sun = _pick(client, h, "SUNSCREEN")
    assert sun["context"]["timeOfDay"] == {"value": "AM", "source": "CATEGORY"}
    assert _ids(sun["conditional"]["applied"]) == {cid}
    assert sun.get("contextQuestion") is None


def test_required_conditional_avoid_excludes_only_when_applied(fresh_client):
    client = fresh_client
    token, twin_id = _new_user("m9-avoid@example.test")
    h = bearer(token)
    am_id = _add_criterion(twin_id, "avoid_ingredient", "Fragrance", condition="아침에는", required=True)

    applied = _pick(client, h, "SUNSCREEN")   # 선크림이라 아침
    assert "prd_sun_d" in {e["productId"] for e in applied["excluded"]}
    assert _ids(applied["conditional"]["applied"]) == {am_id}

    skipped = _pick(client, h, "SUNSCREEN", context={"timeOfDay": "PM"})
    assert "prd_sun_d" not in {e["productId"] for e in skipped["excluded"]}
    assert _ids(skipped["conditional"]["skipped"]) == {am_id}

    # 계절을 모르는 조건: 제외하지 않고 unknown 에 두고 계절을 묻는다
    token2, twin2 = _new_user("m9-avoid-season@example.test")
    h2 = bearer(token2)
    summer_id = _add_criterion(twin2, "avoid_ingredient", "Fragrance", condition="여름에는", required=True)
    unknown = _pick(client, h2, "SUNSCREEN")
    assert "prd_sun_d" not in {e["productId"] for e in unknown["excluded"]}
    assert _ids(unknown["conditional"]["unknown"]) == {summer_id}
    assert unknown["contextQuestion"]["slot"] == "season"
    sun_d = _item(unknown, "prd_sun_d")
    if sun_d is not None:
        assert sun_d["counts"]["conflicts"] == 0

    summer = _pick(client, h2, "SUNSCREEN", context={"season": "summer"})
    assert "prd_sun_d" in {e["productId"] for e in summer["excluded"]}
    assert summer["context"]["season"] == {"value": "summer", "source": "REQUEST"}


def test_first_time_condition_follows_first_time_categories(fresh_client):
    client = fresh_client
    token, twin_id = _new_user("m9-first@example.test", first_time=["SUNSCREEN"])
    h = bearer(token)
    cid = _add_criterion(twin_id, "avoid_ingredient", "Fragrance", condition="처음 쓰는 제품이면", required=True)
    first = _pick(client, h, "SUNSCREEN")
    assert _ids(first["conditional"]["applied"]) == {cid}
    assert "prd_sun_d" in {e["productId"] for e in first["excluded"]}
    cream = _pick(client, h, "MOISTURIZER")
    assert _ids(cream["conditional"]["unknown"]) == {cid}
    assert cream.get("contextQuestion") is None   # first_time 은 묻지 않는다


@pytest.mark.parametrize("persona", ["consumer_a", "consumer_b"])
def test_users_without_conditions_get_the_same_pick_in_any_context(client, persona):
    h = bearer(user_token(client, persona))

    def view(data):
        return ([(i["rank"], i["product"]["id"], i["counts"], i["fit"], i["reasons"]) for i in data["items"]],
                data["excluded"], data["holdSuggested"])

    base = _pick(client, h, "SUNSCREEN")
    assert base["conditional"] == {"applied": [], "skipped": [], "unknown": []}
    assert base.get("contextQuestion") is None
    for extra in ({"context": {"timeOfDay": "PM"}}, {"context": {"timeOfDay": "AM", "season": "winter"}},
                  {"question": "자기 전에 바를 거예요"}):
        assert view(_pick(client, h, "SUNSCREEN", **extra)) == view(base)


def test_judge_without_context_uses_category_default(fresh_client):
    from db.models import Product, TwinCriterion
    from db.session import session_scope
    from services.fit import judge

    with session_scope() as db:
        product = db.get(Product, "prd_sun_a")
        c = TwinCriterion(id="crt_m9_test", key="texture", value="light", condition="아침에", required=False,
                          weight=1.0, confirmed=True, active=True)
        j = judge(db, product, criteria=[c], routine=[], partners=[])
        assert [n.criterion_id for n in j.conditional.applied] == ["crt_m9_test"]
        assert j.counts()[0] == 1
        night = TwinCriterion(id="crt_m9_night", key="texture", value="light", condition="밤에", required=False,
                              weight=1.0, confirmed=True, active=True)
        j = judge(db, product, criteria=[night], routine=[], partners=[])
        assert [n.criterion_id for n in j.conditional.skipped] == ["crt_m9_night"]
        assert j.counts() == (0, 0, 0)


# ---------------------------------------------------------------- 이번 한 번의 조건: 예산과 후기 질의


@pytest.mark.parametrize("text, budget", [
    ("오늘은 20달러 이하로 선크림 골라 줘", 20.0),
    ("under $15", 15.0),
    ("USD 30", 30.0),
    ("20 dollars max", 20.0),
    ("25불 안으로", 25.0),
    ("$20 USD", 20.0),
    ("2개 사면 할인되는 걸로", None),
    ("50mL짜리", None),
    ("$15에서 $25 사이", None),
    ("20달러나 30달러", None),
    ("", None),
])
def test_read_budget_needs_one_currency_marked_number(text, budget):
    from services.conditions import read_budget

    assert read_budget(text) == budget


def _twin_criteria(client, h) -> list:
    r = client.get("/api/v1/twin", headers=h)
    assert r.status_code == 200, r.text
    return sorted((c["id"], c["key"], str(c["value"]), c["confirmed"], c["condition"]) for c in r.json()["criteria"])


def test_budget_in_question_excludes_over_budget_products_for_this_request_only(fresh_client):
    client = fresh_client
    token, twin_id = _new_user("m9-budget-q@example.test")
    h = bearer(token)
    _add_criterion(twin_id, "texture", "light", condition=None)
    before = _twin_criteria(client, h)

    data = _pick(client, h, "SUNSCREEN", question="오늘은 20달러 이하로 선크림 골라 줘")
    assert data["context"]["budgetUsd"] == {"value": 20.0, "source": "QUESTION"}
    over = {e["productId"]: e["reason"] for e in data["excluded"]}
    # prd_sun_d 는 22달러(증정만), 세트는 15% 할인을 적용해도 20달러를 넘는다
    assert over.get("prd_sun_d") == "이번 예산 20달러를 넘어요."
    assert over.get("prd_set_sun_moist") == "이번 예산 20달러를 넘어요."
    ids = {i["product"]["id"] for i in data["items"]}
    assert not ids & {"prd_sun_d", "prd_set_sun_moist"}
    assert {"prd_sun_a", "prd_sun_e"} <= ids   # 18달러의 30% 할인, 14달러의 1+1
    assert _twin_criteria(client, h) == before   # Twin 의 기준은 그대로

    # 요청의 값이 질문보다 앞선다
    req = _pick(client, h, "SUNSCREEN", question="오늘은 20달러 이하로", context={"budgetUsd": 14.5})
    assert req["context"]["budgetUsd"] == {"value": 14.5, "source": "REQUEST"}
    assert "prd_sun_c" in {e["productId"] for e in req["excluded"]}   # 15달러, 증정만
    assert _twin_criteria(client, h) == before

    # 질문이 없으면 예산이 없고 빼는 상품도 없다
    plain = _pick(client, h, "SUNSCREEN")
    assert plain["context"].get("budgetUsd") is None and plain["excluded"] == []


def test_unknown_price_is_kept_with_a_note_and_empty_result_holds(fresh_client):
    client = fresh_client
    token, _ = _new_user("m9-budget-none@example.test")
    h = bearer(token)
    sun = _pick(client, h, "SUNSCREEN", context={"budgetUsd": 1})
    for i in sun["items"]:
        assert i["product"]["priceUsd"] is None or i["product"]["id"].startswith("prod_kaggle_")
        assert i["expectedDownsides"][0] == "가격을 확인하지 못했어요."
    assert sun["holdSuggested"] is True
    if not sun["items"]:
        assert "예산" in sun["holdReason"]


def test_question_goes_to_review_search_only_when_given(client):
    from services import recommend as reco

    seen = []
    real = reco.find_evidence

    def spy(*args, **kwargs):
        seen.append(kwargs.get("question"))
        return real(*args, **kwargs)

    h = bearer(user_token(client, "consumer_a"))
    reco.find_evidence = spy
    try:
        _pick(client, h, "SUNSCREEN")
        assert seen and all(q is None for q in seen)
        seen.clear()
        _pick(client, h, "SUNSCREEN", question="아침 보습제 위에 쓸 선크림")
        assert seen and all(q == "아침 보습제 위에 쓸 선크림" for q in seen)
    finally:
        reco.find_evidence = real
