"""상품 검색의 브랜드 필터와 쪽 넘기기. 기준: docs/09 T-51, docs/04 3절 GET /products, GET /products/brands."""

import math

from conftest import bearer, user_token

URL = "/api/v1/products"
CATEGORIES = ["MOISTURIZER", "SERUM", "TONER", "CLEANSER", "SUNSCREEN", "MASK", "EYE_CARE", "TREATMENT"]


def _get(client, h, path, **params):
    r = client.get(path, params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_t51_brands_login_required(client):
    assert client.get(f"{URL}/brands").status_code == 401


def test_t51_brand_filter_ignores_case(client):
    h = bearer(user_token(client))
    brands = _get(client, h, f"{URL}/brands")["items"]
    assert brands
    top = brands[0]["name"]
    for name in (top, top.lower(), top.upper()):
        body = _get(client, h, URL, brand=name, limit=100)
        assert body["total"] > 0
        assert {p["brand"].lower() for p in body["items"]} == {top.lower()}


def test_t51_category_brand_and_q_together(client):
    h = bearer(user_token(client))
    category = "MOISTURIZER"
    brand = _get(client, h, f"{URL}/brands", category=category)["items"][0]["name"]
    first = _get(client, h, URL, category=category, brand=brand, limit=1)["items"][0]
    word = first["name"].split()[0]
    body = _get(client, h, URL, category=category, brand=brand.lower(), q=word, limit=100)
    assert first["id"] in {p["id"] for p in body["items"]}
    assert all(p["category"] == category and p["brand"].lower() == brand.lower() for p in body["items"])
    assert body["total"] == len(body["items"])


def test_t51_pages_do_not_overlap_and_add_up(client):
    h = bearer(user_token(client))
    brand = next(b["name"] for b in _get(client, h, f"{URL}/brands")["items"] if 2 <= b["count"] <= 200)
    total = _get(client, h, URL, brand=brand, limit=1)["total"]
    size = math.ceil(total / 2)
    one = _get(client, h, URL, brand=brand, limit=size, offset=0)
    two = _get(client, h, URL, brand=brand, limit=size, offset=size)
    ids1, ids2 = [p["id"] for p in one["items"]], [p["id"] for p in two["items"]]
    assert one["total"] == two["total"] == total
    assert not set(ids1) & set(ids2)
    assert len(ids1) + len(ids2) == total
    # 같은 조건이면 쪽을 다시 불러도 순서가 같다
    assert [p["id"] for p in _get(client, h, URL, brand=brand, limit=size, offset=0)["items"]] == ids1


def test_t51_brand_counts_add_up_to_total(client):
    h = bearer(user_token(client))
    checked = 0
    for category in CATEGORIES:
        brands = _get(client, h, f"{URL}/brands", category=category)
        if not brands["items"] or brands["total"] > len(brands["items"]):
            continue  # 60개 안에 다 들어오는 조건만 본다
        total = _get(client, h, URL, category=category, limit=1)["total"]
        assert sum(b["count"] for b in brands["items"]) == total
        counts = [b["count"] for b in brands["items"]]
        assert counts == sorted(counts, reverse=True)
        checked += 1
    assert checked


def test_t51_unknown_brand_is_empty_200(client):
    h = bearer(user_token(client))
    body = _get(client, h, URL, brand="no-such-brand-zz")
    assert body["items"] == [] and body["total"] == 0
    brands = _get(client, h, f"{URL}/brands", q="no-such-product-zz")
    assert brands == {"items": [], "total": 0}
