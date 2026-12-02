"""출시 시뮬레이션의 계획: 트렌드 항목 가운데 콘셉트와 관련된 것 고르기. 기준: docs/06 3절 `plan_launch_test`, 11절.

출력: { trendKeys: string[], note }
트렌드 항목과 그 사람 수는 코드가 센다. 모델은 입력에 있던 항목의 키(`key:value`)만 고르고 짧은 설명을 쓴다.
"""

from __future__ import annotations

import json

from pydantic import Field

from ai.guards import filter_sentences, wrap_data
from ai.tasks import TaskModel, load_prompt

TASK = "plan_launch_test"


class TrendOption(TaskModel):
    trend_key: str          # "avoid_ingredient:Fragrance"
    key: str
    value: str
    count: int


class PlanLaunchTestInput(TaskModel):
    concept_text: str = Field(max_length=6000)   # 콘셉트의 이름, 종류, 제형, 향, 마무리감, 전성분, 주요 성분
    has_ingredients: bool
    texture: str | None = None
    scent: str | None = None
    finish: str | None = None
    label: str = ""                              # 전성분 표기와 주요 성분을 이은 글
    goal_text: str | None = None
    options: list[TrendOption]


class PlanLaunchTestOutput(TaskModel):
    trend_keys: list[str]
    note: str = ""


def build_messages(inp: PlanLaunchTestInput) -> list[dict[str, str]]:
    options = json.dumps([o.model_dump(by_alias=True) for o in inp.options], ensure_ascii=False)
    data = wrap_data("신제품 콘셉트", inp.concept_text)
    if inp.goal_text:
        data += "\n\n" + wrap_data("관리자 메모", inp.goal_text)
    return [
        {"role": "system", "content": load_prompt(TASK)},
        {"role": "user", "content": data + "\n\n고를 수 있는 트렌드 항목: " + options},
    ]


def check_output(inp: PlanLaunchTestInput, out: PlanLaunchTestOutput, trace=None) -> PlanLaunchTestOutput:
    """입력에 없던 항목 키는 버리고, 숫자나 금지 표현이 든 문장은 버린다. 다 버려지면 규칙 결과를 쓴다."""
    from ai.rules.launch import plan_launch_test as rule_fn  # 순환 import 를 피한다

    known = {o.trend_key for o in inp.options}
    keys = [k for k in dict.fromkeys(out.trend_keys) if k in known]
    note, dropped_note = filter_sentences(out.note or "")
    if trace is not None:
        trace.guard("id_check", dropped=len(out.trend_keys) - len(keys), total=len(out.trend_keys))
        trace.guard("number_and_claim_filter", dropped=dropped_note, total=1 if out.note else 0)
    if not keys and inp.options:
        return rule_fn(inp)
    return PlanLaunchTestOutput(trend_keys=keys, note=note)
