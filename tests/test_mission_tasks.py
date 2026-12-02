"""미션 작업 7개: 규칙 대체 등록, 프롬프트, 모델 출력에 거는 검증 장치 (docs/06 2·3·6절). DB 없이 돈다."""

import json

import pytest

from ai.client import run_task
from ai.fallback import registered_tasks
from ai.tasks import load_prompt
from ai.tasks.predict_choice import ChoiceMember, ChoiceOption, MemberCriterion, PredictChoiceInput, PredictChoiceOutput
from ai.tasks.revise_strategy import RejectedStrategy, ReviseStrategyInput, ReviseStrategyOutput
from ai.tasks.write_insights import InsightFact, WriteInsightsInput, WriteInsightsOutput
from ai.trace import Trace
from ai_fakes import FakeClient, llm  # noqa: F401

TASKS = ["plan_mission", "write_insights", "analyze_market", "generate_strategies", "predict_choice",
         "recommend_strategy", "revise_strategy"]


@pytest.mark.parametrize("task", TASKS)
def test_rule_and_prompt_exist(task):
    assert task in registered_tasks()
    prompt = load_prompt(task)
    assert "## 해야 할 일" in prompt and "## 하지 말 일" in prompt and "## 예시" in prompt


def _insights_input():
    return WriteInsightsInput(segment_text="US / SUNSCREEN / 첫 구매", denominator=118, facts=[
        InsightFact(key="FIT_ANXIETY", label="피부 적합 불안", value=41),
        InsightFact(key="ownsMoisturizer", label="수분크림 보유", value=83),
    ])


def test_write_insights_model_numbers_and_unknown_labels_dropped(llm):  # noqa: F811
    fake = FakeClient([json.dumps({"insights": [
        {"text": "고객의 35%가 피부 걱정을 한다.", "supportingLabels": ["FIT_ANXIETY"]},
        {"text": "피부에 맞을지 몰라 미루는 고객이 가장 많다.", "supportingLabels": ["FIT_ANXIETY", "madeUp"]},
        {"text": "이 선크림은 트러블이 생기지 않는다.", "supportingLabels": []},
    ]})])
    llm("model", client=fake)
    trace = Trace("test")
    out, ai = run_task("write_insights", _insights_input(), WriteInsightsOutput, trace=trace)
    assert ai.mode == "MODEL"
    texts = [i.text for i in out.insights]
    assert texts[0] == "피부에 맞을지 몰라 미루는 고객이 가장 많다."
    assert out.insights[0].supporting_labels == ["FIT_ANXIETY"]
    assert all(not any(ch.isdigit() for ch in t) for t in texts)
    assert not any("트러블이 생기지 않는다" in t for t in texts)
    assert any(s["type"] == "guard" for s in trace.steps)


def test_write_insights_rule_has_no_numbers():
    from ai.fallback import get_rule

    out = get_rule("write_insights")(_insights_input())
    assert out.insights and all(not any(ch.isdigit() for ch in i.text) for i in out.insights)


def _choice_input():
    member = ChoiceMember(label="향료를 피하는 사람", type="제품 중시",
                          criteria=[MemberCriterion(key="avoid_ingredient", value="Fragrance", required=True),
                                    MemberCriterion(key="benefit_pref", value="SAMPLE_CHOICE")],
                          routine=["MOISTURIZER"])
    return PredictChoiceInput(member=member, options=[
        ChoiceOption(key="A", composition="세트", promotion_type="BUNDLE_DISCOUNT", benefit_text="세트 할인",
                     price_usd=34, includes_categories=["SUNSCREEN", "MOISTURIZER"], blocked_by_required=True),
        ChoiceOption(key="B", composition="단품", promotion_type="SAMPLE_CHOICE", benefit_text="샘플", price_usd=18,
                     includes_categories=["SUNSCREEN"], samples_total=2, samples_ok=1),
    ])


def test_predict_choice_blocked_option_falls_back_to_rule(llm):  # noqa: F811
    llm("model", client=FakeClient(['{"optionKey": "A", "reason": "세트가 좋아서"}']))
    out, ai = run_task("predict_choice", _choice_input(), PredictChoiceOutput)
    assert out.option_key == "B"   # 기피 성분이 있는 A 는 고를 수 없다


def test_predict_choice_unknown_key_falls_back(llm):  # noqa: F811
    llm("model", client=FakeClient(['{"optionKey": "Z", "reason": "아무거나"}']))
    out, _ = run_task("predict_choice", _choice_input(), PredictChoiceOutput)
    assert out.option_key in ("B", "NONE")


def test_revise_strategy_model_number_not_in_reason_is_dropped(llm):  # noqa: F811
    llm("model", client=FakeClient([json.dumps({
        "constraints": [{"type": "STOCK_LIMIT", "value": 5000, "text": "재고"}],
        "revised": {"targetRule": {"signalCategories": ["FIT_ANXIETY"]}, "quantityCap": 5000,
                    "benefitText": "샘플 3개 증정", "composition": None},
        "changes": ["상한을 5000으로"],
    })]))
    inp = ReviseStrategyInput(rejected=RejectedStrategy(label="B", composition="A 선크림 단품",
                                                        promotion_type="SAMPLE_CHOICE", benefit_text="원하는 샘플 하나 증정"),
                              reason="샘플 재고가 부족해 전체 고객에게 줄 수 없다", by_category=[], market_notes=[])
    out, ai = run_task("revise_strategy", inp, ReviseStrategyOutput)
    assert ai.mode == "MODEL"
    assert out.constraints[0].value is None and out.revised.quantity_cap is None
    assert out.revised.benefit_text is None
    assert out.revised.target_rule.signal_categories == ["FIT_ANXIETY"]


def test_revise_strategy_rule_reads_stock_number():
    from ai.fallback import get_rule

    inp = ReviseStrategyInput(rejected=RejectedStrategy(label="B", composition="c", promotion_type="SAMPLE_CHOICE",
                                                        benefit_text="b"),
                              reason="샘플 재고가 1,500개뿐이다", by_category=[], market_notes=[])
    out = get_rule("revise_strategy")(inp)
    assert out.revised.quantity_cap == 1500
    assert out.revised.target_rule.signal_categories == ["FIT_ANXIETY", "COMBO_CONCERN", "ALREADY_OWNED"]


def test_plan_rule_without_category():
    from ai.fallback import get_rule
    from ai.tasks.plan_mission import PlanMissionInput

    out = get_rule("plan_mission")(PlanMissionInput(goal_text="매출을 올리는 전략", competitors=[]))
    assert out.plan.segment.category is None and out.plan.assumptions.monthly_first_time_buyers == 3000
    assert [s.step_no for s in out.plan.steps] == list(range(1, 10))
