"""미션의 고정 실행 틀 9단계. 기준: docs/06 4-1절, docs/01 5절.

틀은 고정한다. 시연 중에 단계가 빠지거나 순서가 바뀌지 않게 하기 위해서다.
"""

from dataclasses import dataclass

from core.language import copy_text


@dataclass(frozen=True)
class StepDef:
    no: int
    key: str
    title: str
    tools: tuple[str, ...]
    actions: tuple[str, ...]     # 받는 결정
    task: str | None             # 화면의 ai 표시에 쓰는 대표 모델 작업


    @property
    def localized_title(self) -> str:
        return copy_text(self.title, _EN_TITLES[self.key])


_EN_TITLES = {
    "PLAN": "Goal and work plan", "CONSUMER_INSIGHT": "Hold reasons and routines",
    "MARKET_ANALYSIS": "Competitor prices and promotions", "PANEL_AND_CANDIDATES": "Panel and strategy options",
    "SIMULATION": "Simulated choices", "COST_AND_DIFFERENTIATION": "Costs, stock and differentiation",
    "REVISION": "Revision and repeat simulation", "FINAL_EXPERIMENT": "Final experiment proposal",
    "ROLLOUT_FEEDBACK": "Rollout and feedback",
}


STEP_DEFS: tuple[StepDef, ...] = (
    StepDef(1, "PLAN", "목표 분석과 업무 계획", ("plan_mission",), ("APPROVE", "REVISE"), "plan_mission"),
    StepDef(2, "CONSUMER_INSIGHT", "보류 사유와 루틴 집계", ("aggregate_records", "write_insights"), ("ACK",),
            "write_insights"),
    StepDef(3, "MARKET_ANALYSIS", "경쟁사 가격과 프로모션 비교", ("compare_retailers", "analyze_market"), ("ACK",),
            "analyze_market"),
    StepDef(4, "PANEL_AND_CANDIDATES", "패널과 전략 후보 구성", ("build_panel", "generate_strategies", "calc_offer"),
            ("APPROVE", "REVISE"), "generate_strategies"),
    StepDef(5, "SIMULATION", "가상 실험", ("run_panel",), ("ACK",), "predict_choice"),
    StepDef(6, "COST_AND_DIFFERENTIATION", "비용, 재고, 차별화 분석",
            ("calc_offer", "estimate_demand", "recommend_strategy"), ("APPROVE", "REJECT"), "recommend_strategy"),
    StepDef(7, "REVISION", "반려 사유 반영과 재실험", ("revise_strategy", "calc_offer", "estimate_demand", "run_panel"),
            ("APPROVE", "REJECT"), "revise_strategy"),
    StepDef(8, "FINAL_EXPERIMENT", "최종 실험안", ("count_eligible",), ("APPROVE", "REVISE", "REJECT"), None),
    StepDef(9, "ROLLOUT_FEEDBACK", "사용자 화면 반영과 반응 수집", ("create_experiment",), ("ACK",), None),
)
STEP_BY_NO = {s.no: s for s in STEP_DEFS}
ACK_STEPS = frozenset(s.no for s in STEP_DEFS if s.actions == ("ACK",))
