from conftest import bearer, user_token


def test_archival_reviews_are_scoped_to_their_own_product_and_skin_type(client):
    prefix = "/api/v1/products/"
    headers = bearer(user_token(client))
    current = client.get(prefix + "prod_us_wb50/sources", headers=headers).json()
    assert current["items"] == []
    archive_id = current["productEvidence"]["historical_product_id"]
    assert archive_id == "prod_kaggle_P482693"
    url = prefix + archive_id + "/sources"
    archive = client.get(url, headers=headers).json()
    assert archive["productEvidence"]["price_as_of"] == "2023-03"
    assert len(archive["items"]) == archive["total"] == 4
    filtered = client.get(url, headers=headers, params={"skinType": "combination"}).json()["items"]
    assert filtered and len(filtered) < len(archive["items"])
    assert {item["id"] for item in filtered} == {
        item["id"] for item in archive["items"] if item["skinType"] == "combination"
    }
    assert all(item["recordNumber"] > 0 and item["sourceFile"] in item["sourceUrl"] for item in filtered)
    assert all(item["submittedOn"] < "2023-04" and 1 <= item["rating"] <= 5 for item in filtered)
    assert client.get(url, headers=headers, params={"skinType": "unknown"}).status_code == 422
    assert client.get(url).status_code == 401
    assert client.get(prefix + "nonexistent/sources", headers=headers).status_code == 404


def test_metadata_pagination_and_excluded_products(client):
    headers = bearer(user_token(client))
    url = "/api/v1/products/prod_kaggle_P482693/sources"
    first = client.get(url, headers=headers, params={"limit": 2}).json()
    next_page = client.get(url, headers=headers, params={"limit": 2, "offset": 2}).json()
    assert first["total"] == next_page["total"] == 4
    assert {r["id"] for r in first["items"]}.isdisjoint(r["id"] for r in next_page["items"])
    assert all(r["originalText"] is None for r in first["items"])
    for product_id in ("prod_us_narsPunjab", "prod_us_tirtir21mini"):
        assert client.get(f"/api/v1/products/{product_id}/sources", headers=headers).status_code == 404
    filtered = client.get("/api/v1/products", headers=headers, params={"q":"Glycerin","limit":1}).json()
    assert len(filtered["items"]) == 1 and filtered["total"] >= 2
    assert client.get("/api/v1/products", headers=headers, params={"limit":101}).status_code == 422

def test_metadata_only_is_not_quote_evidence_and_private_body_is(client, private_catalog):
    from db.seed import load_kaggle_catalog
    from db.session import session_scope
    archive = "prod_kaggle_P482693"
    headers = bearer(user_token(client))
    url = f"/api/v1/products/{archive}/reviews/matched"
    assert client.get(url, headers=headers).json()["items"] == []
    private_catalog([("kg_test_1", "The cream felt light on my skin.")])
    with session_scope() as db:
        load_kaggle_catalog(db)
    items = client.get(url, headers=headers).json()["items"]
    assert [i["reviewId"] for i in items] == ["kg_test_1"]
    assert items[0]["keyQuote"]["verified"] and items[0]["keyQuote"]["text"] in items[0]["originalText"]
    private_catalog([("kg_test_2", "I used the cream at night.")])
    with session_scope() as db:
        load_kaggle_catalog(db)
    items = client.get(url, headers=headers).json()["items"]
    assert [i["reviewId"] for i in items] == ["kg_test_2"]
