"""출시 시뮬레이션. 기준: docs/05 10절, docs/06 11절, docs/03 3-9절·4-4절.

평가와 집계, 변경 후보 만들기는 코드가 한다. 모델은 계획에서 트렌드 항목을 고르는 일(plan_launch_test)과
후보의 id 가운데서 고르고 설명을 쓰는 일(explain_launch_result), 전후 비교의 설명을 쓰는 일(explain_launch_change)만 한다.
모델이 실패해도 규칙으로 처리하고 200이다.
- 전후 비교(LaunchComparison): 대안을 승인하거나 고치면 대상자를 한 번만 조회해 원안과 수정안을 같은 사람들에게
  평가하고 사람 단위로 맞춘다. 결과는 revised_result JSON 의 comparison 에 함께 둔다(테이블은 그대로).

- 평가: 콘셉트를 상품처럼 다뤄(concept_product) services/fit.py 의 judge 를 쓴다. 혜택, 루틴은 보지 않고
  제품 영역(product)의 칸만 본다. 콘셉트에 가격(priceUsd, 0보다 큼)이 있으면 judge 가 만든 예산(budget_usd) 칸도
  같은 무게로 센다(정가 ≤ 예산이면 일치, 넘으면 충돌. 프로모션은 넣지 않는다). 가격이 없거나 0 이면 예산 칸을
  세지 않는다. 기피 성분 대조는 fit.py 가 부르는 ai.guards.find_avoided_ingredients 그대로다.
  전성분 표기와 주요 성분을 이어 붙인 글을 라벨로 넘긴다.
- 전성분 표기가 없으면(labelStatus=KEY_ONLY) 단계와 이유는 적은 성분(주요 성분)만으로 판정한 것을 그대로 쓴다.
  주요 성분에서 확인되지 않은 기피 성분이 모두 들어 있다고 보고 한 번 더 판정해, 단계가 달라지는 사람 수만 센다.
  그 수가 ingredientUnknown(전성분에 기피 성분이 들어가면 결과가 달라지는 사람 수)이다. 사람을 CHECK 로 돌리지 않는다.
  주요 성분에 기피 성분이 있으면 지금처럼 충돌이다.
- 상황을 모르는 조건의 기준(judge 의 conditional.unknown)은 단계 계산에 세지 않는다(docs/06 12절).
- required 기준에 걸리면 LOW. 그 밖에는 fit.fit_level(일치 비율 0.75 이상·충돌 없음 HIGH, 0.4 이상 MEDIUM, 그 아래 LOW,
  칸이 없으면 CHECK).
- 이유(reasons): 별로(LOW)로 평가한 사람의 맞지 않은 기준(충돌, 또는 콘셉트가 그 값과 다름)을 key·value 마다
  사람 수로 센다. 한 사람이 여러 이유를 가질 수 있다. 예산을 넘은 것은 값이 사람마다 달라도 key=budget_usd,
  value=over 한 줄로 묶는다.
- 계획에서 뺀 트렌드 항목(selected=false)에 해당하는 기준은 대조하지 않는다.
- 응답에는 사람을 가리키는 값이 없다.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.guards import find_avoided_ingredients, ingredient_declarations
from ai.rules.launch import explanation_for
from ai.tasks.explain_launch_result import (
    CandidateFact,
    ExplainLaunchResultInput,
    ExplainLaunchResultOutput,
    ReasonFact,
)
from ai.tasks.explain_launch_change import (
    ChangeFact,
    ExplainLaunchChangeInput,
    ExplainLaunchChangeOutput,
    ReasonCountFact,
)
from ai.tasks.plan_launch_test import PlanLaunchTestInput, PlanLaunchTestOutput, TrendOption
from ai.trace import Trace
from cmo_evaluation import MIN_VALID
from cmo_inputs import PANEL_LIMIT
from core.config import get_settings
from core.errors import ApiError
from core.ids import new_id
from core.language import copy_text
from db.models import AgentTrace, AuditLog, LaunchTest, Product, User
from schemas.admin import SegmentFilter
from schemas.common import AiMeta
from schemas.launch import (
    ChangeBecause,
    ConceptChange,
    CreateLaunchTestRequest,
    LaunchComparison,
    LaunchDecisionEntry,
    LaunchDecisionRequest,
    LaunchPlan,
    LaunchProposal,
    LaunchReason,
    LaunchResult,
    LaunchTestList,
    LaunchTestListItem,
    LaunchTrace,
    LaunchTraceStage,
    LaunchWaiting,
    ProductConcept,
    ReasonCount,
    SkinTypeRow,
    TrendItem,
    Verdict,
)
from schemas.launch import LaunchTest as LaunchTestOut
from schemas.launch_survey import LaunchSurvey
from schemas.twin import TraceStep
from services.fit import MATCH, FitInputs, fit_level, judge
from services.launch_survey import evaluate_launch_survey
from services.reviews import TEXTURE_CLASS
from services.trends import TwinPerson, twin_counts, twin_people, value_counts

STAGE_OF = {"WAITING_PLAN": "PLAN", "WAITING_PROPOSAL": "PROPOSAL", "WAITING_CONFIRM": "CONFIRM"}
ALLOWED = {
    "WAITING_PLAN": ["APPROVE", "REVISE"],
    "WAITING_PROPOSAL": ["APPROVE", "REVISE", "REJECT"],
    "WAITING_CONFIRM": ["APPROVE", "REJECT"],
    "CONFIRMED": [],
}
LEVELS = ("HIGH", "MEDIUM", "LOW", "CHECK")
INGREDIENT_KEYS = ("avoid_ingredient", "prefer_ingredient")
FIELD_KEYS = ("texture", "scent", "finish")
TOP_PREFER = 10
MAX_ADD = 3
MAX_REASONS_TO_MODEL = 12
BUDGET_KEY = "budget_usd"
BUDGET_OVER = "over"   # 예산을 넘은 이유는 값이 사람마다 달라도 한 줄로 묶는다
NO_TARGET_NOTE = "대상 조건에 맞는 Twin이 없습니다. 대상을 고쳐 다시 승인해 주세요."
NO_TARGET_NOTE_EN = "No Twins match this audience. Adjust the audience and approve the plan again."
_UNSCENTED = ("none", "unscented", "무향")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str:
    return (value or _now()).astimezone(timezone.utc).isoformat()


def trend_key(key: str, value: str) -> str:
    return f"{key}:{value}"


# ---------------------------------------------------------------- 콘셉트를 상품처럼


def concept_label(concept: ProductConcept) -> str:
    parts = [concept.full_ingredients or "", *(concept.key_ingredients or [])]
    return ", ".join(p.strip() for p in parts if p and p.strip())


def label_status(concept: ProductConcept) -> str:
    """전성분 표기가 있으면 FULL, 주요 성분만 있으면 KEY_ONLY."""
    return "FULL" if (concept.full_ingredients or "").strip() else "KEY_ONLY"


def concept_product(concept: ProductConcept) -> Product:
    """judge 에 넘기는 얇은 변환. 세션에 넣지 않는다."""
    return Product(
        id="concept", brand=get_settings().own_brand, name=concept.name, category=concept.category,
        price_usd=Decimal(str(concept.price_usd or 0)), volume_ml=concept.volume_ml,
        texture=concept.texture or None, finish=concept.finish or None, scent=concept.scent or None,
        key_ingredients=list(concept.key_ingredients or []), full_ingredients=concept_label(concept),
        usage_note=None, set_items=None, source_url=None, data_label="HYPOTHETICAL",
    )


def has_price(concept: ProductConcept) -> bool:
    """가격을 대조하는지. concept_product 는 가격이 없으면 0 을 넣으므로 0 은 가격이 없는 것으로 본다."""
    return concept.has_price


def require_ingredients(concept: ProductConcept) -> None:
    if not (concept.full_ingredients or "").strip() and not [k for k in (concept.key_ingredients or []) if k.strip()]:
        raise ApiError(422, "VALIDATION_ERROR", "전성분 표기나 주요 성분 가운데 하나는 적어 주세요.")


# ---------------------------------------------------------------- 계획


def _concept_keys(concept: ProductConcept) -> list[str]:
    keys = list(INGREDIENT_KEYS) if concept_label(concept) else []
    return keys + [k for k in FIELD_KEYS if getattr(concept, k)]


def trend_options(concept: ProductConcept, people: list[TwinPerson]) -> list[TrendOption]:
    """콘셉트가 적은 속성(성분 표기, 제형, 향, 마무리감)의 트렌드 항목과 그 기준을 가진 사람 수."""
    out: list[TrendOption] = []
    for key in _concept_keys(concept):
        counts = value_counts(people, key)
        if key == "prefer_ingredient":
            counts = counts[:TOP_PREFER]
        out += [TrendOption(trend_key=trend_key(key, v), key=key, value=v, count=n) for v, n in counts]
    return out


def _concept_text(concept: ProductConcept) -> str:
    rows = [f"이름: {concept.name}", f"종류: {concept.category}"]
    for label, value in (("제형", concept.texture), ("향", concept.scent), ("마무리감", concept.finish)):
        if value:
            rows.append(f"{label}: {value}")
    if concept.full_ingredients:
        rows.append(f"전성분: {concept.full_ingredients}")
    if concept.key_ingredients:
        rows.append("주요 성분: " + ", ".join(concept.key_ingredients))
    return "\n".join(rows)


def make_plan(concept: ProductConcept, segment: SegmentFilter, people: list[TwinPerson], *, goal_text: str | None,
              trace: Trace | None, keep: dict[str, bool] | None = None, panel_only: bool = False
              ) -> tuple[LaunchPlan, AiMeta | None]:
    if panel_only:
        people = people[:PANEL_LIMIT]  # twin_people orders participants identically to the survey.
    options = trend_options(concept, people)
    meta = None
    if keep is None:
        inp = PlanLaunchTestInput(concept_text=_concept_text(concept)[:6000], has_ingredients=bool(concept_label(concept)),
                                  texture=concept.texture, scent=concept.scent, finish=concept.finish,
                                  label=concept_label(concept), goal_text=goal_text, options=options)
        out, meta = run_task("plan_launch_test", inp, PlanLaunchTestOutput, trace=trace)
        chosen = set(out.trend_keys)
        note = out.note or None
    else:
        chosen = {o.trend_key for o in options if keep.get(o.trend_key, True)}
        note = None
    items = [TrendItem(key=o.key, value=o.value, count=o.count, selected=o.trend_key in chosen) for o in options]
    if not people:
        note = copy_text(NO_TARGET_NOTE, NO_TARGET_NOTE_EN)
    return LaunchPlan(segment=segment, trend_items=items, note=note, survey_panel_only=panel_only,
                      eligible_survey_twins=min(PANEL_LIMIT, twin_counts(people).real)), meta


# ---------------------------------------------------------------- 시뮬레이션 (코드)


class Evaluated:
    """한 사람의 평가. unmet 은 별로(LOW)일 때만 채운 이유, mismatch 는 단계와 상관없이 맞지 않은 기준."""

    def __init__(self, person: TwinPerson, criteria: list, level: str, unmet: set[tuple[str, str]],
                 mismatch: set[tuple[str, str]] | None = None) -> None:
        self.person = person
        self.criteria = criteria
        self.level = level
        self.unmet = unmet
        self.mismatch = mismatch if mismatch is not None else set(unmet)


def _level_of(db: Session, product: Product, criteria: list, *, priced: bool = False) -> tuple[str, list]:
    """한 사람의 단계와 판정 항목(제품 영역, priced 면 예산 칸도). 상황을 모르는 조건의 기준(conditional.unknown)은
    세지 않는다. inputs=FitInputs() 라 프로모션이 없어 예산은 정가로 비교한다."""
    j = judge(db, product, criteria=criteria, routine=[], partners=[], inputs=FitInputs())
    unknown_ids = {n.criterion_id for n in j.conditional.unknown}
    items = [i for i in j.items if (i.area == "product" or (priced and i.key == BUDGET_KEY))
             and not (i.criterion_id and i.criterion_id in unknown_ids)]
    return ("LOW" if j.required_hit else fit_level(items)), items


def simulate(db: Session, concept: ProductConcept, plan: LaunchPlan,
             people: list[TwinPerson] | None = None) -> tuple[LaunchResult, list[Evaluated]]:
    if people is None:
        people = twin_people(db, plan.segment, research_brand=get_settings().own_brand,
                             research_panel_only=plan.survey_panel_only)
    if plan.survey_panel_only:
        people = people[:PANEL_LIMIT]
    product = concept_product(concept)
    status = label_status(concept)
    priced = has_price(concept)
    skipped = {(i.key, i.value.casefold()) for i in plan.trend_items if not i.selected}
    rows: list[Evaluated] = []
    ingredient_unknown = 0
    for p in people:
        criteria = [c for c in p.criteria if (c.key, str(c.value).casefold()) not in skipped]
        level, items = _level_of(db, product, criteria, priced=priced)
        by_id = {c.id: c for c in criteria}
        if status == "KEY_ONLY":
            # 주요 성분만 있으면 단계와 이유는 위의 판정(적은 성분만으로)을 쓴다. 확인되지 않은 기피 성분이 모두
            # 들어 있다고 볼 때 단계가 달라지는 사람만 센다(ingredientUnknown). 사람을 CHECK 로 돌리지 않는다
            unchecked = [str(by_id[i.criterion_id].value) for i in items
                         if i.key == "avoid_ingredient" and i.outcome == MATCH and i.criterion_id in by_id]
            if unchecked:
                present = concept_product(concept)
                present.full_ingredients = ", ".join([product.full_ingredients or "", *unchecked]).strip(", ")
                if _level_of(db, present, criteria, priced=priced)[0] != level:
                    ingredient_unknown += 1
        mismatch: set[tuple[str, str]] = set()
        for i in items:
            c = by_id.get(i.criterion_id or "")
            if i.outcome != MATCH and c is not None:
                mismatch.add((BUDGET_KEY, BUDGET_OVER) if c.key == BUDGET_KEY else (c.key, str(c.value)))
        unmet = set(mismatch) if level == "LOW" else set()
        rows.append(Evaluated(p, criteria, level, unmet, mismatch))

    evaluated = len(rows)
    levels = Counter(r.level for r in rows)
    reasons = Counter(u for r in rows for u in r.unmet)
    skin: dict[str, list[int]] = {}
    for r in rows:
        s = skin.setdefault(r.person.value("skin_type") or "unknown", [0, 0])
        s[0] += 1
        s[1] += r.level == "LOW"
    result = LaunchResult(
        evaluated=evaluated,
        twins=twin_counts(people),
        label_status=status,
        ingredient_unknown=ingredient_unknown,
        verdicts=[Verdict(level=lv, count=levels.get(lv, 0),
                          share=round(levels.get(lv, 0) / evaluated, 4) if evaluated else 0.0) for lv in LEVELS],
        reasons=[LaunchReason(key=k, value=v, count=n, ingredient=k in INGREDIENT_KEYS)
                 for (k, v), n in sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0][0] not in INGREDIENT_KEYS,
                                                                           kv[0]))],
        by_skin_type=[SkinTypeRow(skin_type=k, evaluated=v[0], low=v[1])
                      for k, v in sorted(skin.items(), key=lambda kv: (kv[0] == "unknown", -kv[1][0], kv[0]))],
    )
    return result, rows


def low_count(result: LaunchResult | dict | None) -> int | None:
    if result is None:
        return None
    if isinstance(result, dict):
        if "evaluated" not in result:
            return None
        result = LaunchResult.model_validate(result)
    return next((v.count for v in result.verdicts if v.level == "LOW"), 0)


# ---------------------------------------------------------------- 전후 비교 (코드)

RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}   # CHECK(판단 불가)는 단계에 넣지 않는다
MAX_COMPARE_TO_MODEL = 6


def _reason_counts(counter: Counter) -> list[ReasonCount]:
    """이유별 사람 수. 많은 순, 같으면 성분 이유 먼저(result.reasons 와 같은 순서)."""
    ordered = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0][0] not in INGREDIENT_KEYS, kv[0]))
    return [ReasonCount(key=k, value=v, count=n) for (k, v), n in ordered if n > 0]


def compare_rows(before: list[Evaluated], after: list[Evaluated]) -> dict[str, Any]:
    """같은 사람들(같은 순서)의 원안 평가와 수정안 평가를 사람 단위로 맞춘다.

    - improved / unchanged / worsened: 단계(별로 < 보통 < 맞음)가 오른, 그대로인, 내려간 사람.
      어느 한쪽이 판단 불가(CHECK)면 unknown 으로 센다.
    - resolved: 원안에서 별로였던 사람의 이유 가운데 수정안에서 맞지 않은 기준에서 사라진 것.
    - remaining: 수정안에서도 별로인 사람의 이유 가운데 원안에서도 맞지 않았던 것.
    - introduced: 수정안에서 별로인 사람의 이유 가운데 원안에서는 맞지 않은 기준이 아니던 것.
      remaining 과 introduced 를 더하면 수정안의 reasons 와 같다.
    """
    if len(before) != len(after) or any(b.person is not a.person for b, a in zip(before, after)):
        raise ValueError("원안과 수정안의 평가 대상이 다릅니다")
    moves = Counter()
    resolved: Counter = Counter()
    remaining: Counter = Counter()
    introduced: Counter = Counter()
    for b, a in zip(before, after):
        if b.level not in RANK or a.level not in RANK:
            moves["unknown"] += 1
        elif RANK[a.level] > RANK[b.level]:
            moves["improved"] += 1
        elif RANK[a.level] < RANK[b.level]:
            moves["worsened"] += 1
        else:
            moves["unchanged"] += 1
        resolved.update(u for u in b.unmet if u not in a.mismatch)
        remaining.update(u for u in a.unmet if u in b.mismatch)
        introduced.update(u for u in a.unmet if u not in b.mismatch)
    return {
        "compared": len(after),
        "improved": moves["improved"], "unchanged": moves["unchanged"], "worsened": moves["worsened"],
        "unknown": moves["unknown"],
        "low_before": sum(r.level == "LOW" for r in before), "low_after": sum(r.level == "LOW" for r in after),
        "resolved": _reason_counts(resolved), "remaining": _reason_counts(remaining),
        "introduced": _reason_counts(introduced),
    }


def make_comparison(concept: ProductConcept, changes: list[ConceptChange], before: list[Evaluated],
                    after: list[Evaluated], *, evaluated_before: int | None, trace: Trace) -> LaunchComparison:
    with trace.step("tool", "compare", input_summary=f"대상 {len(after)}명") as s:
        counts = compare_rows(before, after)
        s["outputSummary"] = (f"나아짐 {counts['improved']}명, 그대로 {counts['unchanged']}명, "
                              f"나빠짐 {counts['worsened']}명, 판단 불가 {counts['unknown']}명")
    top = MAX_COMPARE_TO_MODEL
    inp = ExplainLaunchChangeInput(
        concept_name=concept.name, compared=counts["compared"], improved=counts["improved"],
        unchanged=counts["unchanged"], worsened=counts["worsened"], unknown=counts["unknown"],
        low_before=counts["low_before"], low_after=counts["low_after"],
        resolved=[ReasonCountFact(key=r.key, value=r.value, count=r.count) for r in counts["resolved"][:top]],
        remaining=[ReasonCountFact(key=r.key, value=r.value, count=r.count) for r in counts["remaining"][:top]],
        introduced=[ReasonCountFact(key=r.key, value=r.value, count=r.count) for r in counts["introduced"][:top]],
        changes=[ChangeFact(field=c.field, op=c.op, value=c.value) for c in changes],
    )
    out, meta = run_task("explain_launch_change", inp, ExplainLaunchChangeOutput, trace=trace)
    differs = evaluated_before is not None and evaluated_before != counts["compared"]
    return LaunchComparison(**counts, evaluated_before=evaluated_before if differs else None,
                            explanation=out.explanation, explanation_mode=meta.mode)


def stored_comparison(revised_result: dict | None) -> LaunchComparison | None:
    data = (revised_result or {}).get("comparison")
    return LaunchComparison.model_validate(data) if data else None


# ---------------------------------------------------------------- 변경 후보 (코드)


def _same(key: str, a: str, b: str) -> bool:
    if key == "texture":
        return TEXTURE_CLASS.get(a, a) == TEXTURE_CLASS.get(b, b)
    if key == "scent" and (a.casefold() in _UNSCENTED or b.casefold() in _UNSCENTED):
        return a.casefold() in _UNSCENTED and b.casefold() in _UNSCENTED
    return a.casefold() == b.casefold()


def _change(op: str, field: str, value: str, reason: LaunchReason) -> ConceptChange:
    return ConceptChange(id=f"{op}:{field}:{value}", field=field, op=op, value=value,
                         because=ChangeBecause(key=reason.key, value=reason.value, count=reason.count))


def build_candidates(concept: ProductConcept, result: LaunchResult, rows: list[Evaluated],
                     exclude: set[str], prefer: set[tuple[str, str]] | None = None) -> list[ConceptChange]:
    """기피 기준과 충돌한 표기 빼기(REMOVE), 선호 성분 가운데 콘셉트에 없는 것 넣기(ADD, 많은 순 셋까지),
    제형·향·마무리감을 선호가 가장 많은 값으로 바꾸기(SET). 후보마다 풀려는 이유와 그 사람 수를 붙인다.
    prefer(비교에서 남은 이유)가 있으면 그 이유를 푸는 후보를 먼저 놓는다. 그 안에서는 사람 수가 많은 순."""
    out: list[ConceptChange] = []
    full = concept.full_ingredients or ""
    keys = ", ".join(concept.key_ingredients or [])
    for r in result.reasons:
        if r.key != "avoid_ingredient" or r.count <= 0:
            continue
        if label_status(concept) == "FULL" and find_avoided_ingredients([r.value], full):
            out.append(_change("REMOVE", "fullIngredients", r.value, r))   # 주요 성분만 있으면 만들지 않는다
        elif find_avoided_ingredients([r.value], keys):
            out.append(_change("REMOVE", "keyIngredients", r.value, r))
    adds = [r for r in result.reasons if r.key == "prefer_ingredient" and r.count > 0
            and not find_avoided_ingredients([r.value], concept_label(concept))]
    out += [_change("ADD", "keyIngredients", r.value, r) for r in adds[:MAX_ADD]]
    reason_of = {(r.key, r.value): r for r in result.reasons}
    for key in FIELD_KEYS:
        current = getattr(concept, key)
        if not current:
            continue
        prefs = Counter(str(c.value) for row in rows for c in row.criteria if c.key == key)
        if not prefs:
            continue
        top = sorted(prefs.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        reason = reason_of.get((key, top))
        if _same(key, top, current) or reason is None or reason.count <= 0:
            continue
        out.append(_change("SET", key, top, reason))
    out = [c for c in out if c.id not in exclude]
    first = prefer or set()
    return sorted(out, key=lambda c: ((c.because.key, c.because.value) not in first, -c.because.count, c.id))


def apply_changes(concept: ProductConcept, changes: list[ConceptChange]) -> ProductConcept:
    data = concept.model_copy(deep=True)
    for ch in changes:
        if ch.op == "REMOVE" and ch.field in ("fullIngredients", "keyIngredients"):
            if data.full_ingredients and find_avoided_ingredients([ch.value], data.full_ingredients):
                parts = ingredient_declarations(data.full_ingredients)
                data.full_ingredients = ", ".join(p.strip() for p in parts if p.strip() and
                                                 not find_avoided_ingredients([ch.value], p)) or None
            if data.key_ingredients:
                data.key_ingredients = [k for k in data.key_ingredients if not find_avoided_ingredients([ch.value], k)]
            continue
        if ch.field == "fullIngredients":
            parts = [p.strip() for p in ingredient_declarations(data.full_ingredients or "") if p.strip()]
            if ch.op == "ADD" and not find_avoided_ingredients([ch.value], data.full_ingredients or ""):
                parts.append(ch.value)
            data.full_ingredients = ", ".join(parts) or None
        elif ch.field == "keyIngredients":
            items = list(data.key_ingredients or [])
            if ch.op in ("ADD", "SET") and not any(k.casefold() == ch.value.casefold() for k in items):
                items.append(ch.value)
            data.key_ingredients = items
        else:
            setattr(data, _snake(ch.field), None if ch.op == "REMOVE" else ch.value)
    return data


def _snake(field: str) -> str:
    return re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), field)


# ---------------------------------------------------------------- 근거와 대안


def propose(db: Session, concept: ProductConcept, result: LaunchResult, rows: list[Evaluated], *, round_: int,
            exclude: set[str], note: str | None, trace: Trace,
            prefer: set[tuple[str, str]] | None = None) -> tuple[dict[str, Any], AiMeta]:
    summary = f"제외 {len(exclude)}개" + (f", 남은 이유 {len(prefer)}개 먼저" if prefer else "")
    with trace.step("tool", "build_candidates", input_summary=summary) as s:
        cands = build_candidates(concept, result, rows, exclude, prefer)
        s["outputSummary"] = f"후보 {len(cands)}개"
    by_id = {c.id: c for c in cands}
    inp = ExplainLaunchResultInput(
        concept_name=concept.name, evaluated=result.evaluated, low=low_count(result) or 0,
        reasons=[ReasonFact(key=r.key, value=r.value, count=r.count, ingredient=r.ingredient)
                 for r in result.reasons[:MAX_REASONS_TO_MODEL]],
        candidates=[CandidateFact(id=c.id, field=c.field, op=c.op, value=c.value, because_key=c.because.key,
                                  because_value=c.because.value, because_count=c.because.count) for c in cands],
        round=round_, reject_note=note,
        label_status=result.label_status, ingredient_unknown=result.ingredient_unknown,
    )
    out, meta = run_task("explain_launch_result", inp, ExplainLaunchResultOutput, trace=trace)
    ids = [i for i in dict.fromkeys(out.change_ids) if i in by_id]
    explanation = out.explanation if cands else explanation_for(inp, [])
    trace.add_step("tool", "pick_changes", input_summary=f"후보 {len(cands)}개",
                   output_summary="고른 변경 " + (", ".join(ids) or "없음"))
    proposal = LaunchProposal(round=round_, explanation=explanation, changes=[by_id[i] for i in ids])
    return {**proposal.model_dump(by_alias=True, mode="json"),
            "previousChangeIds": sorted(exclude | set(ids))}, meta


# ---------------------------------------------------------------- 응답


def _ai(lt: LaunchTest) -> AiMeta:
    task = "explain_launch_result" if lt.proposal else "plan_launch_test"
    return AiMeta(task=task, mode=lt.ai_mode or "FALLBACK_RULE", model=None, latency_ms=0, trace_id=lt.trace_id)


def out(lt: LaunchTest) -> LaunchTestOut:
    original = lt.result or {}
    revised = lt.revised_result or {}
    return LaunchTestOut(
        id=lt.id, title=lt.title or "", concept=ProductConcept.model_validate(lt.concept),
        plan=LaunchPlan.model_validate(lt.plan), status=lt.status,
        result=LaunchResult.model_validate(original) if "evaluated" in original else None,
        proposal=LaunchProposal.model_validate(lt.proposal) if lt.proposal else None,
        revised_concept=ProductConcept.model_validate(lt.revised_concept) if lt.revised_concept else None,
        revised_result=LaunchResult.model_validate(revised) if "evaluated" in revised else None,
        comparison=stored_comparison(revised),
        survey=original.get("survey"), revised_survey=revised.get("survey"),
        decisions=[LaunchDecisionEntry.model_validate(d) for d in (lt.decisions or [])],
        allowed_actions=list(ALLOWED.get(lt.status or "", [])), ai=_ai(lt), data_label=lt.data_label or "HYPOTHETICAL",
        created_at=_iso(lt.created_at),
    )


def _brand_scope():
    return LaunchTest.plan["researchBrand"].as_string() == get_settings().own_brand


def _get(db: Session, launch_id: str, *, for_update: bool = False) -> LaunchTest:
    query = select(LaunchTest).where(LaunchTest.id == launch_id, _brand_scope())
    lt = db.scalar(query.with_for_update() if for_update else query)
    if lt is None:
        raise ApiError(404, "NOT_FOUND", "출시 시뮬레이션을 찾을 수 없습니다.")
    return lt


def get(db: Session, launch_id: str) -> LaunchTestOut:
    return out(_get(db, launch_id))


def list_tests(db: Session) -> LaunchTestList:
    rows = db.scalars(select(LaunchTest).where(_brand_scope()).order_by(LaunchTest.created_at.desc(), LaunchTest.id)).all()
    return LaunchTestList(items=[
        LaunchTestListItem(id=lt.id, title=lt.title or "", status=lt.status, created_at=_iso(lt.created_at),
                           evaluated=(lt.result or {}).get("evaluated"), low_count=low_count(lt.result),
                           revised_low_count=low_count(lt.revised_result))
        for lt in rows
    ])


def waiting(db: Session) -> list[LaunchWaiting]:
    rows = db.scalars(select(LaunchTest).where(LaunchTest.status != "CONFIRMED", _brand_scope())
                      .order_by(LaunchTest.created_at.desc(), LaunchTest.id)).all()
    return [LaunchWaiting(id=lt.id, title=lt.title or "", status=lt.status) for lt in rows]


def trace_of(db: Session, launch_id: str) -> LaunchTrace:
    _get(db, launch_id)
    rows = db.scalars(select(AgentTrace).where(AgentTrace.owner_id == launch_id)
                      .order_by(AgentTrace.started_at, AgentTrace.id)).all()
    return LaunchTrace(traces=[
        LaunchTraceStage(stage=(t.agent or "").removeprefix("launch_test."),
                         steps=[TraceStep.model_validate(s) for s in (t.steps or [])])
        for t in rows
    ])


# ---------------------------------------------------------------- 만들기와 결정


def _trace(launch_id: str, stage: str) -> Trace:
    return Trace(agent=f"launch_test.{stage}", owner_id=launch_id)


def _people(db: Session, segment: SegmentFilter, trace: Trace, panel_only: bool) -> list[TwinPerson]:
    with trace.step("tool", "load_twins", input_summary=segment.model_dump_json(by_alias=True, exclude_none=True)) as s:
        people = twin_people(db, segment, research_brand=get_settings().own_brand, research_panel_only=panel_only)
        counts = twin_counts(people)
        s["outputSummary"] = f"대상 Twin {len(people)}명(실제 {counts.real}, 샘플 {counts.sample})"
    return people


def _fit_counts(plan: LaunchPlan, people: list[TwinPerson]) -> TwinCounts:
    """적합도 평가 대상(simulate 가 보는 사람들)의 실제·샘플 수."""
    return twin_counts(people[:PANEL_LIMIT] if plan.survey_panel_only else people)


def _simulate_logged(db: Session, concept: ProductConcept, plan: LaunchPlan, people: list[TwinPerson],
                     trace: Trace, name: str = "simulate") -> tuple[LaunchResult, list[Evaluated]]:
    started = time.perf_counter()
    result, rows = simulate(db, concept, plan, people)
    trace.add_step("tool", name, input_summary=f"대상 {len(rows)}명",
                   output_summary=f"평가 {result.evaluated}명, 별로 {low_count(result)}명",
                   ms=int((time.perf_counter() - started) * 1000))
    return result, rows


def _survey(db: Session, concept: ProductConcept, plan: LaunchPlan, people: list[TwinPerson], trace: Trace) -> dict:
    with trace.step("tool", "brand_research_survey", input_summary=concept.category) as step:
        report = LaunchSurvey.model_validate(evaluate_launch_survey(
            db, concept, plan, brand=get_settings().own_brand, people=[p for p in people if not p.sample],
        ))
        step["outputSummary"] = (f"조사 동의 Twin 유효 응답 {report.panel.valid_count}건, "
                                 f"보유 후기 {report.sources.review_count}건, "
                                 f"종합 점수 {report.total_score if report.total_score is not None else '산출 보류'}")
    return report.model_dump(by_alias=True, mode="json")


def create(db: Session, admin: User, body: CreateLaunchTestRequest) -> LaunchTestOut:
    concept = body.concept
    require_ingredients(concept)
    launch_id = new_id("lt")
    trace = _trace(launch_id, "PLAN")
    segment = SegmentFilter(category=concept.category)
    people = _people(db, segment, trace, body.surveyPanelOnly)
    # 동의한 실제 Twin 이 MIN_VALID 명 미만이면 패널 전용을 버리고 샘플 포함 방식으로 내려간다(docs/05 10절)
    fallback = body.surveyPanelOnly and twin_counts(people).real < MIN_VALID
    if fallback:
        people = _people(db, segment, trace, False)
        body = body.model_copy(update={"surveyPanelOnly": False})
    plan, meta = make_plan(concept, segment, people, goal_text=body.goalText, trace=trace,
                           panel_only=body.surveyPanelOnly)
    plan = plan.model_copy(update={"sample_fallback": fallback, "fit_twins": _fit_counts(plan, people)})
    trace.finish()
    lt = LaunchTest(id=launch_id, admin_id=admin.id, title=concept.name, status="WAITING_PLAN",
                    concept=concept.model_dump(by_alias=True, mode="json"),
                    plan={**plan.model_dump(by_alias=True, mode="json"), "researchBrand": get_settings().own_brand},
                    decisions=[],
                    ai_mode=meta.mode if meta else "FALLBACK_RULE", trace_id=trace.id, data_label="HYPOTHETICAL")
    db.add(lt)
    db.flush()
    db.refresh(lt)
    return out(lt)


def _record(db: Session, lt: LaunchTest, admin: User, body: LaunchDecisionRequest, fingerprint: str) -> None:
    note = (body.note or "").strip() or None
    entry = {"stage": body.stage, "action": body.action, "at": _iso(_now()), "fingerprint": fingerprint}
    if note:
        entry["note"] = note
    lt.decisions = [*(lt.decisions or []), entry]
    detail: dict[str, Any] = {"stage": body.stage, "action": body.action, "status": lt.status}
    if note:
        detail["note"] = note
    db.add(AuditLog(id=new_id("aud"), actor_id=admin.id, action="LAUNCH_TEST_DECISION", entity="launch_test",
                    entity_id=lt.id, detail=detail))


def decide(db: Session, admin: User, launch_id: str, body: LaunchDecisionRequest) -> LaunchTestOut:
    lt = _get(db, launch_id, for_update=True)
    status = lt.status or ""
    decisions = lt.decisions or []
    payload = json.dumps([admin.id, body.model_dump(mode="json")], sort_keys=True, separators=(",", ":"))
    fingerprint = hashlib.sha256(payload.encode()).hexdigest()
    if body.expectedVersion != len(decisions):
        if body.expectedVersion < len(decisions) and decisions[body.expectedVersion].get("fingerprint") == fingerprint:
            return out(lt)
        raise ApiError(409, "CONFLICT", copy_text("변경된 최신안을 확인한 뒤 다시 결정해 주세요.",
                                                "Review the updated proposal before deciding."),
                       details={"status": status, "version": len(decisions), "allowedActions": ALLOWED.get(status, [])})
    if STAGE_OF.get(status) != body.stage or body.action not in ALLOWED.get(status, []):
        raise ApiError(409, "CONFLICT", "지금 상태에서는 받을 수 없는 결정입니다.",
                       details={"status": status, "allowedActions": ALLOWED.get(status, [])})
    note = (body.note or "").strip() or None
    if body.action == "REJECT" and not note:
        raise ApiError(422, "VALIDATION_ERROR", "반려 사유를 적어 주세요.")
    if body.stage == "PLAN" and body.action == "REVISE" and body.plan is None:
        raise ApiError(422, "VALIDATION_ERROR", "고친 계획(plan)을 보내 주세요.")
    if body.stage == "PROPOSAL" and body.action == "REVISE" and body.changes is None:
        raise ApiError(422, "VALIDATION_ERROR", "고친 변경(changes)을 보내 주세요.")

    concept = ProductConcept.model_validate(lt.concept)
    plan = LaunchPlan.model_validate(lt.plan)
    sample_fallback = plan.sample_fallback  # PLAN REVISE 가 계획을 새로 만들어도 유지한다
    brand = get_settings().own_brand
    trace = _trace(lt.id, body.stage)
    meta: AiMeta | None = None

    if body.stage == "PLAN":
        if body.action == "REVISE":
            keep = {trend_key(i.key, i.value): i.selected for i in body.plan.trend_items}
            people = _people(db, body.plan.segment, trace, plan.survey_panel_only)
            plan, _ = make_plan(concept, body.plan.segment, people, goal_text=None, trace=trace, keep=keep,
                                panel_only=plan.survey_panel_only)
        else:
            people = _people(db, plan.segment, trace, plan.survey_panel_only)
            plan = plan.model_copy(update={"eligible_survey_twins": min(PANEL_LIMIT, twin_counts(people).real)})
        plan = plan.model_copy(update={"sample_fallback": sample_fallback, "fit_twins": _fit_counts(plan, people)})
        survey = _survey(db, concept, plan, people, trace)
        if not people:
            plan = plan.model_copy(update={"note": copy_text(NO_TARGET_NOTE, NO_TARGET_NOTE_EN)})
            lt.result = {"survey": survey}
        else:
            result, rows = _simulate_logged(db, concept, plan, people, trace)
            lt.result = {**result.model_dump(by_alias=True, mode="json"), "survey": survey}
            lt.proposal, meta = propose(db, concept, result, rows, round_=1, exclude=set(), note=None, trace=trace)
            lt.status = "WAITING_PROPOSAL"
        lt.plan = {**plan.model_dump(by_alias=True, mode="json"), "researchBrand": brand}

    elif body.stage == "PROPOSAL" and body.action in ("APPROVE", "REVISE"):
        proposal = LaunchProposal.model_validate(lt.proposal)
        changes = proposal.changes if body.action == "APPROVE" else list(body.changes or [])
        if body.action == "REVISE":
            lt.proposal = {**lt.proposal, "changes": [c.model_dump(by_alias=True, mode="json") for c in changes]}
        revised = apply_changes(concept, changes)
        # 대상자를 한 번만 조회해 원안과 수정안을 같은 사람들에게 평가한다. 원안은 저장된 결과를 쓰지 않고 다시 평가한다
        people = _people(db, plan.segment, trace, plan.survey_panel_only)
        _, before_rows = _simulate_logged(db, concept, plan, people, trace)
        revised_result, after_rows = _simulate_logged(db, revised, plan, people, trace, "simulate_revised")
        comparison = make_comparison(revised, changes, before_rows, after_rows,
                                     evaluated_before=(lt.result or {}).get("evaluated"), trace=trace)
        lt.revised_concept = revised.model_dump(by_alias=True, mode="json")
        lt.revised_result = {**revised_result.model_dump(by_alias=True, mode="json"),
                             "comparison": comparison.model_dump(by_alias=True, mode="json"),
                             "survey": _survey(db, revised, plan, people, trace)}
        lt.status = "WAITING_CONFIRM"

    elif body.action == "REJECT":   # PROPOSAL 또는 CONFIRM 의 반려: 앞에서 낸 변경을 빼고 다시 고른다
        previous = lt.proposal or {}
        exclude = set(previous.get("previousChangeIds") or []) | {c.get("id") for c in previous.get("changes") or []}
        # 비교 뒤의 반려(CONFIRM): 수정안에서도 남은 이유를 푸는 후보를 먼저 놓는다
        compared = stored_comparison(lt.revised_result) if body.stage == "CONFIRM" else None
        prefer = {(r.key, r.value) for r in compared.remaining} if compared else None
        people = _people(db, plan.segment, trace, plan.survey_panel_only)
        result, rows = _simulate_logged(db, concept, plan, people, trace)
        lt.proposal, meta = propose(db, concept, result, rows, round_=int(previous.get("round") or 1) + 1,
                                    exclude=exclude, note=note, trace=trace, prefer=prefer)
        lt.revised_concept = None
        lt.revised_result = None
        lt.status = "WAITING_PROPOSAL"

    else:   # CONFIRM 의 APPROVE
        lt.status = "CONFIRMED"

    trace.finish()
    lt.trace_id = trace.id
    if meta is not None:
        lt.ai_mode = meta.mode
    _record(db, lt, admin, body, fingerprint)
    db.flush()
    return out(lt)


def preview(db: Session, concept: ProductConcept) -> LaunchResult:
    """점검용 공개 경로. 저장하지 않고 모델도 부르지 않는다. 기본 대상과 트렌드 항목 전부로 평가한다."""
    require_ingredients(concept)
    segment = SegmentFilter(category=concept.category)
    people = twin_people(db, segment, samples_only=True)
    plan, _ = make_plan(concept, segment, people, goal_text=None, trace=None, keep={})
    result, _ = simulate(db, concept, plan, people)
    return result
