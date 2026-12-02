"""M9-C: 전성분이 없는 콘셉트의 판정과 경쟁 조건 숫자의 단위·쓰임 대조.

기준: docs/작업지시/M9-조건-적용과-전후-비교.md M9-C, docs/03 4-4절, docs/06 11절, docs/05 3절·10절.
"""

import json
import re
from pathlib import Path

from conftest import admin_token, bearer

PII = re.compile(r"@|usr_|\"email\"|\"userId\"|\"displayName\"")
FULL = {
    "name": "가벼운 데일리 선크림",
    "category": "SUNSCREEN",
    "texture": "light",
    "finish": "natural",
    "scent": "floral",
    "fullIngredients": ("Water, Ethylhexyl Methoxycinnamate, Propanediol, Niacinamide, Butylene Glycol, Glycerin, "
                        "Diethylamino Hydroxybenzoyl Hexyl Benzoate, Panthenol, Carbomer, Arginine, 1,2-Hexanediol, "
                        "Tocopherol"),
    "keyIngredients": ["Glycerin"],
}
KEY_ONLY = {k: v for k, v in FULL.items() if k != "fullIngredients"}
OFFERS = Path(__file__).resolve().parents[1] / "eval" / "data" / "offers"


def _admin(client):
    return bearer(admin_token(client))


def _approved(client, h, concept):
    r = client.post("/api/v1/admin/launch-tests", headers=h, json={"concept": concept})
    assert r.status_code == 201, r.text
    r = client.post(f"/api/v1/admin/launch-tests/{r.json()['id']}/decision", headers=h,
                    json={"expectedVersion": 0, "stage": "PLAN", "action": "APPROVE"})
    assert r.status_code == 200, r.text
    return r.json()


def _people_rows(lt, concept):
    from db.session import session_scope
    from schemas.launch import LaunchPlan, ProductConcept
    from services import launch_tests
    from services.trends import twin_people

    with session_scope() as db:
        plan = LaunchPlan.model_validate(lt["plan"])
        people = twin_people(db, plan.segment)
        _, rows = launch_tests.simulate(db, ProductConcept.model_validate(concept), plan, people)
    return rows


def _person(*criteria):
    from db.models import TwinCriterion
    from services.trends import TwinPerson

    rows = [TwinCriterion(id=f"tc_{i}", key=c[0], value=c[1], required=c[2], condition=c[3] if len(c) > 3 else None,
                          weight=1, confirmed=True, active=True)
            for i, c in enumerate(criteria)]
    return TwinPerson(user_id="u_test", sample=True, criteria=rows)


def _simulate(concept, people):
    from db.session import session_scope
    from schemas.admin import SegmentFilter
    from schemas.launch import LaunchPlan, ProductConcept
    from services import launch_tests

    with session_scope() as db:
        plan = LaunchPlan(segment=SegmentFilter(category=concept["category"]), trend_items=[])
        return launch_tests.simulate(db, ProductConcept.model_validate(concept), plan, people)


# ---------------------------------------------------------------- 전성분이 없는 콘셉트


def test_key_only_judges_with_key_ingredients_and_counts_unknown(client):
    """주요 성분만 있으면 단계와 이유는 적은 성분만으로 판정한 것이다. 사람을 판단 불가로 돌리지 않는다.
    향료가 들어 있다고 볼 때 단계가 달라지는 사람만 ingredientUnknown 으로 센다."""
    only_avoid = _person(("avoid_ingredient", "Fragrance", True))
    with_texture = _person(("avoid_ingredient", "Fragrance", True), ("texture", "light", False))
    soft = _person(("avoid_ingredient", "Fragrance", False), ("texture", "light", False))   # 맞음이 보통으로 바뀐다
    # 향료가 있든 없든 별로인 사람은 별로이고 ingredientUnknown 에 들어가지 않는다
    low_anyway = _person(("avoid_ingredient", "Fragrance", False), ("texture", "rich", False),
                         ("scent", "none", False), ("finish", "matte", False))
    people = [only_avoid, with_texture, soft, low_anyway]
    result, rows = _simulate(KEY_ONLY, people)
    assert result.label_status == "KEY_ONLY" and result.ingredient_unknown == 3
    assert [r.level for r in rows] == ["HIGH", "HIGH", "HIGH", "LOW"]
    assert ("avoid_ingredient", "Fragrance") not in rows[3].unmet and ("texture", "rich") in rows[3].unmet
    assert {(r.key, r.value) for r in result.reasons} == set(rows[3].unmet)
    # 같은 성분을 전성분으로 적은 콘셉트와 단계, 이유가 같다. 전성분이 있으면 ingredientUnknown 은 0
    same_full = {**KEY_ONLY, "fullIngredients": ", ".join(KEY_ONLY["keyIngredients"])}
    full_result, full_rows = _simulate(same_full, people)
    assert full_result.label_status == "FULL" and full_result.ingredient_unknown == 0
    assert [v.model_dump() for v in full_result.verdicts] == [v.model_dump() for v in result.verdicts]
    assert [(r.level, r.unmet, r.mismatch) for r in full_rows] == [(r.level, r.unmet, r.mismatch) for r in rows]
    result, rows = _simulate(FULL, people)
    assert result.label_status == "FULL" and result.ingredient_unknown == 0
    assert [r.level for r in rows] == ["HIGH", "HIGH", "HIGH", "LOW"]


def test_unknown_condition_criterion_is_not_counted(client):
    """상황을 모르는 조건의 기준(보습제에 "아침에는")은 단계 계산에 들어가지 않는다(docs/06 12절)."""
    concept = {**FULL, "category": "MOISTURIZER"}
    plain = _person(("texture", "rich", False), ("finish", "natural", False))
    conditional = _person(("texture", "rich", False, "아침에는"), ("finish", "natural", False))
    _, rows = _simulate(concept, [plain, conditional])
    assert rows[0].level == "MEDIUM"           # 제형 다름 + 마무리감 맞음: 1/2
    assert rows[1].level == "HIGH"             # 모르는 조건의 제형은 빼고 마무리감만: 1/1
    assert ("texture", "rich") not in rows[1].mismatch


def test_key_only_fragrance_in_key_ingredients_is_conflict(client):
    person = _person(("avoid_ingredient", "Fragrance", True), ("texture", "light", False))
    concept = {**KEY_ONLY, "keyIngredients": ["Glycerin", "Fragrance"]}
    result, rows = _simulate(concept, [person])
    assert rows[0].level == "LOW" and ("avoid_ingredient", "Fragrance") in rows[0].unmet
    assert result.ingredient_unknown == 0 and result.label_status == "KEY_ONLY"
    # 주요 성분만 있으면 전성분에서 빼는 후보는 만들지 않는다. 주요 성분에서 빼는 후보는 만든다
    from schemas.launch import ProductConcept
    from services.launch_tests import build_candidates

    ids = [c.id for c in build_candidates(ProductConcept.model_validate(concept), result, rows, set())]
    assert "REMOVE:keyIngredients:Fragrance" in ids
    assert not any(i.startswith("REMOVE:fullIngredients") for i in ids)


def _unknown_bounds(rows, key_ingredients):
    """ingredientUnknown 을 따로 센다(서비스의 두 번째 판정을 쓰지 않는다).
    반드시 달라지는 사람: required 기피 성분이 주요 성분에 없고 아직 별로가 아닌 사람(별로가 된다).
    달라질 수 있는 사람: 주요 성분에 없는 기피 성분을 가졌고 아직 별로가 아닌 사람."""
    from ai.guards import find_avoided_ingredients

    label = ", ".join(key_ingredients)
    must = may = 0
    for r in rows:
        unchecked = [c for c in r.criteria if c.key == "avoid_ingredient"
                     and not find_avoided_ingredients([str(c.value)], label)]
        if unchecked and r.level != "LOW":
            may += 1
            must += any(c.required for c in unchecked)
    return must, may


def _flipped_unknown(lt, concept):
    """같은 판정 항목에서 주요 성분에 없던 기피 성분(일치)을 충돌로 바꿔 단계를 다시 낸다."""
    import dataclasses

    from db.session import session_scope
    from schemas.launch import LaunchPlan, ProductConcept
    from services import launch_tests
    from services.fit import CONFLICT, MATCH, fit_level
    from services.trends import twin_people

    with session_scope() as db:
        plan = LaunchPlan.model_validate(lt["plan"])
        skipped = {(i.key, i.value.casefold()) for i in plan.trend_items if not i.selected}
        product = launch_tests.concept_product(ProductConcept.model_validate(concept))
        n = 0
        for p in twin_people(db, plan.segment):
            criteria = [c for c in p.criteria if (c.key, str(c.value).casefold()) not in skipped]
            level, items = launch_tests._level_of(db, product, criteria)
            by_id = {c.id: c for c in criteria}
            hit = [i for i in items if i.key == "avoid_ingredient" and i.outcome == MATCH and i.criterion_id in by_id]
            flipped = [dataclasses.replace(i, outcome=CONFLICT) if i in hit else i for i in items]
            after = "LOW" if level == "LOW" or any(by_id[i.criterion_id].required for i in hit) else fit_level(flipped)
            n += after != level
    return n


def test_key_only_seed_counts_and_full_unchanged(fresh_client):
    h = _admin(fresh_client)
    key_lt = _approved(fresh_client, h, KEY_ONLY)
    same_lt = _approved(fresh_client, h, {**KEY_ONLY, "fullIngredients": ", ".join(KEY_ONLY["keyIngredients"])})
    full_lt = _approved(fresh_client, h, FULL)
    key, same, full = key_lt["result"], same_lt["result"], full_lt["result"]
    assert key["labelStatus"] == "KEY_ONLY" and same["labelStatus"] == full["labelStatus"] == "FULL"
    assert same["ingredientUnknown"] == full["ingredientUnknown"] == 0
    assert key["evaluated"] == full["evaluated"] > 0
    # 단계와 이유는 같은 성분을 전성분으로 적은 콘셉트와 같다(판단 불가로 돌리지 않는다)
    assert key["verdicts"] == same["verdicts"] and key["reasons"] == same["reasons"]
    # ingredientUnknown: 전성분에 기피 성분이 들어가면 결과가 달라지는 사람 수
    rows = _people_rows(key_lt, KEY_ONLY)
    must, may = _unknown_bounds(rows, KEY_ONLY["keyIngredients"])
    assert 0 < must <= key["ingredientUnknown"] <= may
    assert key["ingredientUnknown"] == _flipped_unknown(key_lt, KEY_ONLY)
    assert sum(v["count"] for v in key["verdicts"]) == key["evaluated"]
    assert "전성분 표기가 없어 적은 성분만으로 평가했습니다" in key_lt["proposal"]["explanation"]
    assert "전성분 표기가 없어" not in full_lt["proposal"]["explanation"]
    assert not PII.search(json.dumps(key_lt, ensure_ascii=False))
    # 저장한 결과를 다시 읽어도 두 칸이 그대로다
    got = fresh_client.get(f"/api/v1/admin/launch-tests/{key_lt['id']}", headers=h).json()
    assert got["result"]["labelStatus"] == "KEY_ONLY" and got["result"]["ingredientUnknown"] == key["ingredientUnknown"]


def test_stored_result_without_label_fields_reads_as_full():
    from schemas.launch import LaunchResult

    old = {"evaluated": 1, "twins": {"real": 0, "sample": 1}, "verdicts": [], "reasons": [], "bySkinType": []}
    r = LaunchResult.model_validate(old)
    assert r.label_status == "FULL" and r.ingredient_unknown == 0


# ---------------------------------------------------------------- 경쟁 조건 숫자의 단위와 쓰임


def test_offer_number_needs_unit_and_use():
    from ai.tasks.extract_competitor_offer import verify_offer

    raw = "Spring sale: 15% off orders over $50."
    quote = "15% off orders over $50."
    right = verify_offer({"discount_pct": 15, "min_order_usd": 50},
                         {"discount_pct": quote, "min_order_usd": quote}, raw)
    assert right == {"discount_pct": True, "min_order_usd": True}
    wrong = verify_offer({"discount_pct": 50, "min_order_usd": 15},
                         {"discount_pct": quote, "min_order_usd": quote}, raw)
    assert wrong == {"discount_pct": False, "min_order_usd": False}
    # 무료 배송 기준은 배송을 뜻하는 말이 있어야 한다
    assert verify_offer({"free_shipping_threshold_usd": 50}, {"free_shipping_threshold_usd": quote}, raw) == {
        "free_shipping_threshold_usd": False}
    ship = "Free shipping on orders over $50."
    assert verify_offer({"free_shipping_threshold_usd": 50}, {"free_shipping_threshold_usd": ship}, ship) == {
        "free_shipping_threshold_usd": True}
    # 한국어 단위
    ko = "5만 원이 아니라 50달러 이상 주문하면 10퍼센트 할인"
    assert verify_offer({"min_order_usd": 50, "discount_pct": 10}, {"min_order_usd": ko, "discount_pct": ko}, ko) == {
        "min_order_usd": True, "discount_pct": True}


def _old_ok(value, quote, raw):
    from ai.guards import quote_in_source
    from ai.tasks.extract_competitor_offer import number_in_quote

    return quote_in_source(quote, raw) and number_in_quote(value, quote)


def _snake_key(name: str) -> str:
    return re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), name)


def test_offer_gold_values_verifiable_with_some_sentence():
    """평가 자료 6건의 정답 값마다, 지금까지 확인되던 원문 줄 가운데 새 규칙으로도 확인되는 줄이 있다."""
    from ai.tasks.extract_competitor_offer import NUMBER_FIELDS, verify_offer

    files = sorted(OFFERS.glob("*.json"))
    assert len(files) == 6
    checked = 0
    for f in files:
        raw = f.with_suffix(".txt").read_text(encoding="utf-8")
        sentences = [s.strip() for s in raw.splitlines() if s.strip()]
        for exp in json.loads(f.read_text(encoding="utf-8"))["expected"]:
            for name, value in exp.items():
                field = _snake_key(name)
                if field not in NUMBER_FIELDS:
                    continue
                old = [s for s in sentences if _old_ok(value, s, raw)]
                assert old, (f.name, field)
                new = [s for s in old if verify_offer({field: value}, {field: s}, raw)[field]]
                assert new, (f.name, field, value, old)
                checked += 1
    assert checked == 16


def test_offer_rule_extraction_no_new_unverified(client):
    """규칙 모드로 6건을 뽑았을 때 정답과 같은 값의 칸 가운데 새로 확인되지 않는 칸이 없다."""
    from ai.fallback import get_rule
    from ai.tasks.extract_competitor_offer import NUMBER_FIELDS, ExtractCompetitorOfferInput, verify_offer

    rule = get_rule("extract_competitor_offer")
    for f in sorted(OFFERS.glob("*.json")):
        raw = f.with_suffix(".txt").read_text(encoding="utf-8")
        gold = {(_snake_key(k), float(v)) for e in json.loads(f.read_text(encoding="utf-8"))["expected"]
                for k, v in e.items() if k != "offerType"}
        out = rule(ExtractCompetitorOfferInput(competitor_name=f.stem, raw_text=raw))
        for o in out.offers:
            values = o.model_dump()
            quotes = {k: v for k, v in o.quotes.model_dump().items() if v}
            verified = verify_offer(values, quotes, raw)
            for field in NUMBER_FIELDS:
                value = values.get(field)
                if value is None or (field, float(value)) not in gold or not quotes.get(field):
                    continue
                if _old_ok(value, quotes[field], raw):
                    assert verified[field], (f.name, field, value, quotes[field])


def test_seed_sokoglam_offers_stay_verified(client):
    import json as _json

    from ai.tasks.extract_competitor_offer import verify_offer

    seed = _json.loads((Path(__file__).resolve().parents[1] / "app" / "seed" / "competitors.json")
                       .read_text(encoding="utf-8"))
    raw = (OFFERS / "sokoglam.txt").read_text(encoding="utf-8")
    for o in seed["competitor_offers"]:
        if o["competitor_id"] != "cmp_sokoglam":
            continue
        for field, quote in o["source_quotes"].items():
            value_field = field if field in o else "min_order_usd"   # gift 인용은 최소 구매액의 근거다
            value = o[value_field]
            got = verify_offer({value_field: value}, {value_field: quote}, raw)
            assert got[value_field], (o["id"], field)


def test_extract_endpoint_unit_check(client):
    h = _admin(client)
    raw = "Spring sale\n15% off orders over $50. Free shipping on orders over $35."
    r = client.post("/api/v1/admin/competitor-offers/extract", headers=h,
                    json={"competitorId": "cmp_sokoglam", "rawText": raw, "isHypothetical": True})
    assert r.status_code == 200, r.text
    body = r.json()
    for d in body["drafts"]:
        for field, ok in d["quotesVerified"].items():
            camel = re.sub(r"_([a-z])", lambda m: m.group(1).upper(), field)
            if camel == "discountPct":
                assert ok == (d["discountPct"] == 15)
            if camel == "minOrderUsd":
                assert ok == (d["minOrderUsd"] == 50)
    assert not PII.search(json.dumps(body, ensure_ascii=False))
