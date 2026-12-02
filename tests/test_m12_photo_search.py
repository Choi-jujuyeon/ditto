"""사진으로 찾기. 기준: docs/09 T-48, docs/04 3절 POST /products/identify, docs/06 3절 read_product_photo."""

import base64

from ai_fakes import llm  # noqa: F401
from conftest import bearer, user_token

URL = "/api/v1/products/identify"
# 1x1 PNG. 글자가 없는 사진이다
PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63f8ffff3f0005fe02fea7d6a4a00000000049454e44ae426082"
)).decode()


def _fake_reader(monkeypatch, brand, name, words=()):
    from ai.tasks.read_product_photo import ReadProductPhotoOutput
    from schemas.common import AiMeta
    from services import photo_search

    seen = {}

    def fake_run_task(task, inp, output_model, **kwargs):
        seen["task"], seen["mime"] = task, inp.mime_type
        out = ReadProductPhotoOutput(brand=brand, name=name, words=list(words))
        return out, AiMeta(task=task, mode="MODEL", model="fake", latency_ms=1)

    monkeypatch.setattr(photo_search, "run_task", fake_run_task)
    return seen


def test_t48_login_required(client):
    r = client.post(URL, json={"imageBase64": PNG, "mimeType": "image/png"})
    assert r.status_code == 401


def test_t48_bad_or_large_photo_is_422(client):
    h = bearer(user_token(client))
    big = base64.b64encode(b"\0" * (3 * 1024 * 1024 + 1)).decode()
    for body in (
        {"imageBase64": "이건 base64 가 아니다", "mimeType": "image/png"},
        {"imageBase64": "data:image/png;base64," + PNG, "mimeType": "image/png"},
        {"imageBase64": big, "mimeType": "image/jpeg"},
        {"imageBase64": "", "mimeType": "image/png"},
        {"imageBase64": PNG, "mimeType": "image/gif"},
    ):
        r = client.post(URL, headers=h, json=body)
        assert r.status_code == 422, r.text
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"
        assert PNG not in r.text


def test_t48_mock_reads_nothing_and_is_200(client):
    from sqlalchemy import select

    from db.models import LlmCall
    from db.session import session_scope

    h = bearer(user_token(client))
    r = client.post(URL, headers=h, json={"imageBase64": PNG, "mimeType": "image/png"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["read"] == {"brand": None, "name": None}
    assert body["candidates"] == []
    assert body["ai"]["task"] == "read_product_photo" and body["ai"]["mode"] == "FALLBACK_RULE"
    assert PNG not in r.text
    with session_scope() as db:
        rows = db.scalars(select(LlmCall).where(LlmCall.task == "read_product_photo")).all()
        assert rows
        for row in rows:
            values = " ".join(str(getattr(row, c.name)) for c in LlmCall.__table__.columns)
            assert PNG not in values and "base64" not in values


def _catalog_pick(client, h):
    """시드 카탈로그에서 이름 일부로 5개 안쪽이 찾히는 상품 하나."""
    items = client.get("/api/v1/products?limit=100", headers=h).json()["items"]
    for item in items:
        if not item["brand"] or not item["name"]:
            continue
        words = item["name"].split()
        part = " ".join(words[:-1]) if len(words) > 2 else item["name"]
        found = client.get("/api/v1/products", headers=h, params={"q": part, "limit": 100}).json()
        if 0 < found["total"] <= 5:
            return item, part
    raise AssertionError("카탈로그에서 고를 상품이 없습니다")


def test_t48_read_name_finds_catalog_product(client, monkeypatch):
    h = bearer(user_token(client))
    item, part = _catalog_pick(client, h)
    seen = _fake_reader(monkeypatch, item["brand"], part)
    r = client.post(URL, headers=h, json={"imageBase64": PNG, "mimeType": "image/png"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert seen == {"task": "read_product_photo", "mime": "image/png"}
    assert body["read"] == {"brand": item["brand"], "name": part}
    ids = [c["id"] for c in body["candidates"]]
    assert item["id"] in ids
    assert len(ids) == len(set(ids)) <= 5
    # 후보는 GET /products 와 같은 모양
    assert set(body["candidates"][0]) == set(item)


def test_t48_unknown_name_gives_no_candidates(client, monkeypatch):
    h = bearer(user_token(client))
    _fake_reader(monkeypatch, "Zqxv Nonexistent Brand", "Qwpz Imaginary Serum 9000", ["Qwpz9000"])
    r = client.post(URL, headers=h, json={"imageBase64": PNG, "mimeType": "image/webp"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["read"] == {"brand": "Zqxv Nonexistent Brand", "name": "Qwpz Imaginary Serum 9000"}
    assert body["candidates"] == []
    assert PNG not in r.text


def test_t48_vision_model_setting_only_for_photo_task(llm, monkeypatch):
    """OPENAI_VISION_MODEL 은 read_product_photo 의 모델 호출에만 쓴다. 사진은 content 부분 목록으로 간다."""
    from ai.client import run_task
    from ai.tasks.read_product_photo import ReadProductPhotoInput, ReadProductPhotoOutput
    from ai.tasks.translate import TranslateInput, TranslateOutput
    from ai_fakes import FakeClient

    fake = FakeClient(['{"brand": " LANEIGE ", "name": "Water Sleeping Mask", "words": ["a", "a", ""]}',
                       '{"translated": "안녕"}'])
    monkeypatch.setenv("OPENAI_VISION_MODEL", "vision-model")
    llm("model", client=fake, model="base-model")
    out, ai = run_task("read_product_photo", ReadProductPhotoInput(image_base64=PNG, mime_type="image/png"),
                       ReadProductPhotoOutput)
    assert ai.mode == "MODEL" and ai.model == "vision-model"
    assert (out.brand, out.name, out.words) == ("LANEIGE", "Water Sleeping Mask", ["a"])
    parts = fake.calls[0]["messages"][1]["content"]
    assert parts[1] == {"type": "image_url", "image_url": {"url": "data:image/png;base64," + PNG}}
    _, ai2 = run_task("translate", TranslateInput(text="hi", target_lang="ko"), TranslateOutput)
    assert ai2.model == "base-model"
    assert [c["model"] for c in fake.calls] == ["vision-model", "base-model"]
