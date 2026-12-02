from datetime import date, datetime, timezone
import json
from types import SimpleNamespace

import pytest

import cmo_llm
from schemas.admin import SegmentFilter
from schemas.launch import LaunchPlan, ProductConcept, TrendItem
from services import launch_survey
from services.trends import TwinPerson


def test_archive_counts_only_current_real_source_rows_in_observed_window(fresh_client):
    from db.models import Review
    from db.session import session_scope

    with session_scope() as db:
        def add(key, submitted, topics, source="KAGGLE", label="REAL"):
            db.add(Review(id=key, product_id="prod_kaggle_P482693", data_label=label, source=source,
                          reviewer_attrs={"submittedOn": submitted, "topics": topics,
                                          "sourceFile": "test.csv", "recordNumber": 1}))

        # The common catalog fixture supplies four hydration reviews on 2023-02-20.
        add("untagged", "2023-02-20", [])
        add("two-topics", "2023-02-19", ["hydration", "texture"])
        add("old", "2022-12-31", ["hydration"])
        add("retired", "2025-01-01", ["hydration"], source="KAGGLE_ARCHIVE")
        add("demo", "2024-01-01", ["hydration"], label="SAMPLE")
        add("future", "2027-01-01", ["hydration"])
        db.flush()
        period, meta = launch_survey._archive(db, "MOISTURIZER", date(2026, 1, 1), {"hydration", "texture"})
        assert (meta["dateFrom"], meta["dateTo"], meta["reviewCount"]) == ("2023-01-22", "2023-02-20", 6)
        assert sum(bucket["count"] for bucket in period["counts"]) == 5
        assert period["market"] is None and period["reason"] is None
        assert all(set(ref["topics"]).intersection({"hydration", "texture"}) for ref in meta["reviewExamples"])
        assert launch_survey._archive(db, "MOISTURIZER", date(2026, 1, 1), set())[0]["reason"] == "unsupported_tags"


def test_native_survey_respects_app_model_gateway_and_explicit_opt_out(monkeypatch):
    settings = SimpleNamespace(llm_mode="auto", openai_api_key=True, openai_model="app-model", openai_base_url=None)
    monkeypatch.setattr(launch_survey, "get_settings", lambda: settings)
    monkeypatch.delenv("CMO_LLM_MODEL", raising=False)
    assert launch_survey._configured_model() == "app-model"
    monkeypatch.setenv("CMO_LLM_MODEL", "")
    assert launch_survey._configured_model() is None
    monkeypatch.setenv("CMO_LLM_MODEL", "survey-model")
    assert launch_survey._configured_model() == "survey-model"
    settings.llm_mode = "mock"
    assert launch_survey._configured_model() is None
    settings.llm_mode, settings.openai_base_url = "model", "https://gateway.example/v1"
    assert launch_survey._configured_model() == "survey-model"
    settings.openai_api_key = None
    assert launch_survey._configured_model() is None


@pytest.mark.parametrize("reply_status", [200, 307, 503])
def test_native_transport_calls_configured_gateway_only(monkeypatch, reply_status):
    import httpx
    from core import config

    settings = SimpleNamespace(llm_mode="auto", openai_api_key="example-token", openai_key_header="x-api-key",
                               openai_base_url="https://gateway.example/team/v1", llm_timeout_seconds=3)
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    visited = []
    def handle(request):
        visited.append(str(request.url))
        assert request.headers["x-api-key"] == "example-token"
        body = json.loads(request.content)
        assert body["store"] is False and body["model"] == "team-model"
        if reply_status == 200:
            return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})
        return httpx.Response(reply_status, headers={"Location": "https://api.openai.com/v1/chat/completions"})
    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(handle), **kwargs))
    def call():
        return cmo_llm._native_object("team-model", "JSON", {}, response_format={"type": "json_object"})
    if reply_status == 200:
        assert call() == {}
    else:
        with pytest.raises(cmo_llm.ProviderError):
            call()
    assert visited == ["https://gateway.example/team/v1/chat/completions"]


def survey_setup(monkeypatch, model):
    def no_archive(*_):
        return {"market": None, "category": "MASK", "reason": "missing_source", "counts": [],
                "tagLabels": {}, "knownTags": []}, {"reviewCount": 0, "dateTo": None}

    monkeypatch.setattr(launch_survey, "_archive", no_archive)
    monkeypatch.setattr(launch_survey, "_configured_model", lambda: "test-provider")
    monkeypatch.setattr(cmo_llm, "interview_twin", model)
    plan = LaunchPlan(segment=SegmentFilter(), trend_items=[
        TrendItem(key="avoid_ingredient", value="Parfum", selected=False, count=0)])
    concept = ProductConcept(name="private concept name", category="MASK", texture="light", full_ingredients="Water, Fragrance")
    return plan, concept


def criterion(key, value, condition=None):
    return SimpleNamespace(key=key, value=value, active=True, confirmed=True, required=True, condition=condition)


def test_zero_price_is_unset_for_both_survey_and_review_topics(monkeypatch):
    plan, concept = survey_setup(monkeypatch, None)
    concept.price_usd = 0
    survey = launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=[])
    assert survey["panel"]["metric"] == "concept_preference"
    assert "price" not in survey["trend"]["featureTags"]


@pytest.mark.parametrize("failed", [False, True])
def test_provider_receives_only_own_grounded_facts_and_records_actual_answer(monkeypatch, failed):
    calls = []
    def model(_model, *, concept, questions, grounds, rating_ceiling):
        calls.append(grounds)
        assert "private" not in str([concept, questions, grounds]) and "agentId" not in str(grounds)
        assert concept["category"] == "MASK" and set(concept["features"]) >= {"향료", "가벼운 제형"}
        assert grounds["hesitationReason"][0]["label"] == "향료"
        assert rating_ceiling == 2
        if failed:
            raise cmo_llm.ProviderError("private provider error")
        return {"rating": 2, "buyReason": None, "hesitationReason": {"fact": 0, "text": "향료가 있어 망설여요."},
                "abstainReason": None, "suggestedChange": {"fact": 0, "text": "향료를 뺀 기획이면 다시 볼게요."}}

    plan, concept = survey_setup(monkeypatch, model)
    avoid = criterion("avoid_ingredient", "Parfum")
    people = [TwinPerson(f"private-{i}", False, [avoid]) for i in range(5)]
    people.append(TwinPerson("sample", True, [avoid]))
    result = launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=people,
                                                 now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert len(calls) == 5
    assert result["panel"]["invitedCount"] == result["panel"]["validCount"] == 5
    assert result["panel"]["score"] == (0 if failed else 25)
    assert result["agentMode"] == ("profile_rules" if failed else "model")
    assert result["fallbackReason"] == ("provider_unavailable" if failed else None)
    assert result["insufficiencyReasons"] == ["TREND_SOURCE_MISSING"]
    assert result["totalScore"] is None and result["improvements"]
    assert "private" not in str(result) and "agentId" not in str(result)
    assert [r["ordinal"] for r in result["responses"]] == [1, 2, 3, 4, 5]
    for row in result["responses"]:
        assert row["mode"] == result["agentMode"] and row["verdict"] == "negative"
        assert row["buyReason"] is row["abstainReason"] is None
        if not failed:
            assert row["hesitationReason"] == "향료가 있어 망설여요."
            assert row["suggestedChange"] == "향료를 뺀 기획이면 다시 볼게요."
        assert row["evidence"]["hesitationReason"] == "향료 · 피하고 싶은 성분이 제품에 포함됨"


def test_mixed_panel_preserves_ai_abstention_and_replaces_only_bad_reply(monkeypatch):
    def model(_model, *, grounds, rating_ceiling, **_):
        if rating_ceiling is None:
            return {"rating": None, "buyReason": None, "hesitationReason": None, "suggestedChange": None,
                    "abstainReason": {"fact": 0, "text": "지금은 판단 근거가 부족해서 보류할게요."}}
        return {"rating": rating_ceiling, "buyReason": {"fact": 0, "text": "가벼운 제형. private@example.test"},
                "hesitationReason": None, "abstainReason": None, "suggestedChange": None}

    plan, concept = survey_setup(monkeypatch, model)
    people = [TwinPerson("private-a", False, []), TwinPerson("private-b", False, [criterion("texture", "light")])]
    survey = launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=people)
    assert survey["agentMode"] == "mixed" and survey["fallbackReason"] == "invalid_model_response"
    assert survey["panel"]["validCount"] == survey["panel"]["refusedCount"] == 1
    held = next(r for r in survey["responses"] if r["rating"] is None)
    assert held["mode"] == "model" and held["verdict"] == "abstained"
    assert held["abstainReason"] == "지금은 판단 근거가 부족해서 보류할게요."
    assert next(r for r in survey["responses"] if r["rating"] is not None)["mode"] == "profile_rules"
    assert "@example.test" not in str(survey)


def test_supported_conditions_applied_without_revealing_them(monkeypatch):
    plan, concept = survey_setup(monkeypatch, None)
    monkeypatch.setattr(launch_survey, "_configured_model", lambda: None)
    concept.category = "SUNSCREEN"
    def response(condition):
        twin = TwinPerson("private", False, [criterion("avoid_ingredient", "Parfum", condition)])
        return launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=[twin])["responses"][0]
    assert response("아침")["verdict"] == "negative"
    assert response("밤")["hesitationReason"] is None
    unknown = response("private conditional text")
    assert unknown["verdict"] == "abstained" and "성분" in unknown["abstainReason"]
    assert "private" not in str(unknown)


@pytest.mark.parametrize("invented", [
    "예산 안이라 부담이 없어요.",
    "예산을 초과하지 않아 충분해요.",
    "예산을 넘지만 미백 효과도 기대해요.",
    "예산을 넘지만 레티놀을 원해서 고려해요.",
])
def test_citation_cannot_reverse_budget_or_add_unsupported_claim(monkeypatch, invented):
    def model(_model, **_):
        return {"rating": 2, "buyReason": None, "hesitationReason": {"fact": 0, "text": invented},
                "suggestedChange": {"fact": 0, "text": "예산을 고려해 판매가를 낮춰 주세요."}, "abstainReason": None}
    plan, concept = survey_setup(monkeypatch, model)
    concept.price_usd = 40
    person = TwinPerson("test-user", False, [criterion("budget_usd", 12)])
    survey = launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=[person])
    row = survey["responses"][0]
    assert survey["fallbackReason"] == "invalid_model_response" and row["mode"] == "profile_rules"
    assert row["rating"] <= 2 and row["evidence"]["hesitationReason"] == "예산 · 제안 가격이 예산 초과"
    assert invented not in str(survey)


def test_invalid_answer_retried_once_with_field_and_rule_only(monkeypatch, caplog):
    calls = []
    def model(_model, *, rating_ceiling, feedback=None, **_):
        calls.append(feedback)
        return {"rating": rating_ceiling, "buyReason": {"fact": 0, "text":
                "가벼운 제형. private@example.test" if feedback is None else "가벼운 제형을 선호해서 관심이 가요."},
                "hesitationReason": None, "abstainReason": None, "suggestedChange": None}

    plan, concept = survey_setup(monkeypatch, model)
    person = TwinPerson("private", False, [criterion("texture", "light")])
    survey = launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=[person])
    assert calls == [None, {"field": "buyReason", "rule": "unsafe_or_unsupported_text"}]
    assert "private@" not in caplog.text and "private@" not in str(survey)
    assert survey["agentMode"] == "model" and survey["responses"][0]["buyReason"] == "가벼운 제형을 선호해서 관심이 가요."


@pytest.mark.parametrize("scent, full, avoid, match", [
    ("unscented", "Water, Glycerin", "Parfum", True),
    ("unscented", "Water, Parfum", "Fragrance", False),
    ("unscented", None, "Fragrance", False),
    (None, "Water, Glycerin", "Fragrance", False),
    ("unscented", "Water, Glycerin", "Retinol", False),
])
def test_fragrance_avoidance_match_requires_both_label_and_consistent_full_formula(monkeypatch, scent, full, avoid, match):
    plan, concept = survey_setup(monkeypatch, None)
    monkeypatch.setattr(launch_survey, "_configured_model", lambda: None)
    concept.scent, concept.full_ingredients, concept.key_ingredients = scent, full, ["Glycerin"]
    person = TwinPerson("private", False, [criterion("texture", "light"), criterion("avoid_ingredient", avoid)])
    row = launch_survey.evaluate_launch_survey(None, concept, plan, brand="test", people=[person])["responses"][0]
    assert ("무향 표기" in row["buyReason"]) is match
    assert (row["rating"] >= 4) is match
    if full == "Water, Parfum":
        assert "향료" in row["hesitationReason"]
