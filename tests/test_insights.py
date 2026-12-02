"""T-13, T-14, T-16: Consumer Insight 집계와 가명 (docs/09, docs/05 2절)."""

import json
import re

import pytest

from conftest import admin_token, bearer

EXPECTED_REASONS = [
    ("FIT_ANXIETY", 41), ("ALREADY_OWNED", 29), ("PRICE", 19), ("MIN_ORDER_SHIPPING", 17), ("OTHER", 12),
]


@pytest.fixture(scope="module")
def admin_headers(client):
    return bearer(admin_token(client))


def _summary(client, headers, query=""):
    r = client.get("/api/v1/admin/insights/summary" + query, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_t13_no_filter_is_312(client, admin_headers):
    body = _summary(client, admin_headers)
    assert body["denominator"] == 312
    assert sum(c["count"] for c in body["byCategory"]) <= body["denominator"]
    assert body["insights"] == []
    assert "ai" not in body
    assert body["dataLabels"] == {"real": 0, "sample": 312}
    assert body["classifiedBy"] == {"model": 0, "rule": 312, "admin": 0}
    assert body["segment"] == {
        "country": None, "category": None, "firstTimeBuyer": None, "ownsCategory": None, "signalCategories": None,
    }


def test_t13_sunscreen_first_time_is_118(client, admin_headers):
    body = _summary(client, admin_headers, "?category=SUNSCREEN&firstTimeBuyer=true")
    assert body["denominator"] == 118
    assert [(c["category"], c["count"]) for c in body["byCategory"]] == EXPECTED_REASONS
    assert [c["count"] for c in body["byCategory"]] == [41, 29, 19, 17, 12]
    first = body["byCategory"][0]
    assert first["share"] == round(41 / 118, 4)
    assert 1 <= len(first["sampleQuotes"]) <= 3
    assert body["routine"] == {"ownsMoisturizer": 83, "layersBeforeSunscreen": 71}
    mentions = {m["competitorId"]: (m["name"], m["count"]) for m in body["competitorMentions"]}
    assert mentions == {"cmp_ulta": ("Ulta Beauty", 19), "cmp_amazon": ("Amazon", 15), "cmp_sokoglam": ("Soko Glam", 9)}
    assert [m["count"] for m in body["competitorMentions"]] == [19, 15, 9]
    assert body["segment"]["category"] == "SUNSCREEN" and body["segment"]["firstTimeBuyer"] is True
    weekly = body["weeklyDelta"]
    assert {w["category"] for w in weekly} >= {c for c, _ in EXPECTED_REASONS}
    assert all(w["thisWeek"] >= 0 and w["lastWeek"] >= 0 for w in weekly)


def test_t13_public_demo_insights(client):
    r = client.get("/api/v1/demo/admin/insights")
    assert r.status_code == 200
    body = r.json()
    assert body["denominator"] == 118
    assert [c["count"] for c in body["byCategory"]] == [41, 29, 19, 17, 12]


def test_category_alone_does_not_narrow(client, admin_headers):
    # 08 문서의 "312명 → 118명": category 만으로는 분모가 바뀌지 않는다
    assert _summary(client, admin_headers, "?country=US&category=SUNSCREEN")["denominator"] == 312
    not_first = _summary(client, admin_headers, "?category=SUNSCREEN&firstTimeBuyer=false")["denominator"]
    assert not_first == 312 - 118


@pytest.mark.parametrize("query", ["?ownsCategory=SET", "?country=KR", "?category=SET&firstTimeBuyer=true"])
def test_t14_no_matching_records_is_zero(client, admin_headers, query):
    body = _summary(client, admin_headers, query)
    assert body["denominator"] == 0
    assert body["byCategory"] == []
    assert body["competitorMentions"] == []
    assert body["weeklyDelta"] == []
    assert body["insights"] == []
    assert body["routine"] == {"ownsMoisturizer": 0, "layersBeforeSunscreen": 0}
    assert body["dataLabels"] == {"real": 0, "sample": 0}
    r = client.get("/api/v1/admin/insights/signals" + query, headers=admin_headers)
    assert r.json() == {"items": [], "total": 0}


def test_signals_list(client, admin_headers):
    r = client.get("/api/v1/admin/insights/signals?category=SUNSCREEN&firstTimeBuyer=true&signalCategory=PRICE",
                   headers=admin_headers)
    body = r.json()
    assert body["total"] == 19 and len(body["items"]) == 19
    item = body["items"][0]
    assert re.fullmatch(r"U-\d{4}", item["userAlias"])
    assert item["category"] == "PRICE" and item["classifiedBy"] == "RULE" and item["dataLabel"] == "SAMPLE"
    times = [i["createdAt"] for i in body["items"]]
    assert times == sorted(times, reverse=True)
    page = client.get("/api/v1/admin/insights/signals?size=5&page=2", headers=admin_headers).json()
    assert page["total"] == 312 and len(page["items"]) == 5


def _all_signal_pages(client, headers, query=""):
    texts, page = [], 1
    while True:
        sep = "&" if query else "?"
        r = client.get(f"/api/v1/admin/insights/signals{query}{sep}size=100&page={page}", headers=headers)
        assert r.status_code == 200
        texts.append(r.text)
        if not r.json()["items"]:
            return texts
        page += 1


def test_t16_admin_responses_have_alias_only(client, admin_headers):
    from db.models import User
    from db.session import session_scope

    with session_scope() as db:
        emails = [u.email for u in db.query(User).all()]
    assert len(emails) == 315

    texts = [
        client.get("/api/v1/admin/insights/summary", headers=admin_headers).text,
        client.get("/api/v1/admin/insights/summary?category=SUNSCREEN&firstTimeBuyer=true", headers=admin_headers).text,
        client.get("/api/v1/admin/insights/summary?ownsCategory=MOISTURIZER", headers=admin_headers).text,
        client.get("/api/v1/demo/admin/insights").text,
        *_all_signal_pages(client, admin_headers),
        *_all_signal_pages(client, admin_headers, "?category=SUNSCREEN&firstTimeBuyer=true"),
    ]
    joined = "\n".join(texts)
    assert "usr_" not in joined
    assert "@" not in joined
    for email in emails:
        assert email not in joined
    # 가명이 실제로 들어 있다
    assert "U-0001" in joined or "U-0" in joined
    for t in texts:
        json.loads(t)
