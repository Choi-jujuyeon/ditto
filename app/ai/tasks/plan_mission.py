"""목표에서 미션 계획 세우기. 기준: docs/06 3절 `plan_mission`, 4절, docs/03 4-2절.

출력: { plan: MissionPlan, notes[] }
실행 틀(9단계)과 가정 값은 코드가 정한다. 모델은 대상, 볼 기록, 경쟁사, 전략 유형, 패널 조건을 고른다.
"""

from __future__ import annotations

import json

from pydantic import Field

from ai.guards import filter_sentences, has_money_or_number, keep_known_ids, wrap_data
from ai.tasks import TaskModel, load_prompt
from schemas.mission import MissionPlan

TASK = "plan_mission"


class CompetitorRef(TaskModel):
    id: str
    name: str


class PlanMissionInput(TaskModel):
    goal_text: str = Field(min_length=1, max_length=2000)
    competitors: list[CompetitorRef]
    default_monthly_first_time_buyers: int = 3000


class PlanMissionOutput(TaskModel):
    plan: MissionPlan
    notes: list[str]


def build_messages(inp: PlanMissionInput) -> list[dict[str, str]]:
    refs = json.dumps([c.model_dump(by_alias=True) for c in inp.competitors], ensure_ascii=False)
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": wrap_data("관리자 목표", inp.goal_text) + "\n\n고를 수 있는 경쟁사: " + refs},
    ]


def check_output(inp: PlanMissionInput, out: PlanMissionOutput, trace=None) -> PlanMissionOutput:
    """경쟁사 ID 확인, 실행 틀과 가정 값은 코드 값으로, 숫자가 든 문장은 버린다."""
    from ai.rules.mission import DEFAULT_STRATEGY_TYPES, fixed_plan_steps  # 순환 import 를 피한다

    plan = out.plan
    ids, dropped = keep_known_ids(plan.competitor_ids, lambda x: x, [c.id for c in inp.competitors])
    notes, dropped_notes = [], 0
    for note in out.notes:
        text, n = filter_sentences(note)
        dropped_notes += n
        if text:
            notes.append(text)
    if trace is not None:
        trace.guard("id_check", dropped=dropped, total=len(plan.competitor_ids))
        trace.guard("number_and_claim_filter", dropped=dropped_notes, total=len(out.notes))
    objective = plan.objective if plan.objective and not has_money_or_number(plan.objective) else inp.goal_text
    types = list(dict.fromkeys(plan.strategy_types))[:3] or list(DEFAULT_STRATEGY_TYPES)
    plan = plan.model_copy(update={
        "objective": objective,
        "competitor_ids": ids,
        "strategy_types": types,
        "assumptions": plan.assumptions.model_copy(
            update={"monthly_first_time_buyers": inp.default_monthly_first_time_buyers}),
        "steps": fixed_plan_steps(),
    })
    return PlanMissionOutput(plan=plan, notes=notes)
