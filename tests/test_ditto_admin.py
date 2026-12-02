"""디자인(Ditto) 관리자 화면의 집계: GET /admin/ditto/overview."""


def _admin(client):
    token = client.post("/api/v1/admin/auth/demo-login", json={}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_overview_needs_admin(client):
    assert client.get("/api/v1/admin/ditto/overview").status_code == 401


def test_overview_counts_match_trends(client):
    h = _admin(client)
    o = client.get("/api/v1/admin/ditto/overview", headers=h).json()
    t = client.get("/api/v1/admin/trends", headers=h).json()
    assert o["twins"] == t["twins"]
    total = o["twins"]["real"] + o["twins"]["sample"]
    assert [(s["name"], s["count"]) for s in o["prefer"]] == [(s["name"], s["count"]) for s in t["preferIngredients"][:5]]
    assert all(s["share"] == round(s["count"] * 100 / total) for s in o["prefer"] + o["avoid"])
    assert [r["skinType"] for r in o["bySkinType"]] == ["dry", "combination", "oily", "normal"]
    assert all(len(r["prefer"]) == len(o["prefer"]) for r in o["bySkinType"])
    assert [i["key"] for i in o["ideas"]] == ["a", "b", "c"]
    assert o["ideas"][0]["prefer"][0] == o["prefer"][0]["name"]
    # 사람을 가리키는 값이 없다
    assert "usr_" not in str(o) and "@" not in str(o)
