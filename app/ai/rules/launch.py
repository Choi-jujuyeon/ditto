"""출시 시뮬레이션의 규칙 대체. 기준: docs/06 3절 표의 "규칙 대체" 칸, 11절.

- plan_launch_test: 콘셉트의 표기와 겹치는 트렌드 항목을 모두 고른다. 입력의 항목은 콘셉트가 적은 속성
  (성분 표기, 제형, 향, 마무리감)의 항목만 들어온다.
- explain_launch_result: 코드가 놓은 후보의 순서(남은 이유를 푸는 것, 그다음 사람 수가 많은 이유를 푸는 것)대로 두 개.
- explain_launch_change: 적용한 변경, 가장 많이 풀린 이유, 가장 많이 남은 이유를 넣은 고정 문장.
문장은 고정 틀이고 숫자를 넣지 않는다. 근거는 "소비자가 기피로 적었다", "선호로 적었다"까지만 쓴다.
성분의 효능이나 피부 반응을 말하지 않는다. 반려 사유는 읽지 않는다(자료로만 모델에 넘긴다). 예외를 던지지 않는다.
"""

from __future__ import annotations

from ai.fallback import rule
from core.language import copy_text, request_language
from ai.tasks.explain_launch_change import ExplainLaunchChangeInput, ExplainLaunchChangeOutput
from ai.tasks.explain_launch_result import (
    CandidateFact,
    ExplainLaunchResultInput,
    ExplainLaunchResultOutput,
)
from ai.tasks.plan_launch_test import PlanLaunchTestInput, PlanLaunchTestOutput

RULE_PICKS = 2
FIELD_WORDS = {"texture": "제형", "scent": "향", "finish": "마무리감"}
VALUE_WORDS = {
    ("texture", "light"): "가벼운 제형", ("texture", "moist"): "촉촉한 제형", ("texture", "rich"): "진한 제형",
    ("scent", "none"): "무향", ("scent", "floral"): "꽃 향", ("scent", "herbal"): "허브 향",
    ("finish", "natural"): "자연스러운 마무리", ("finish", "matte"): "보송한 마무리", ("finish", "dewy"): "윤기 있는 마무리",
}
INGREDIENT_WORDS = {"fragrance": "향료", "alcohol": "알코올"}
UNKNOWN_INGREDIENT_SENTENCE = ("전성분 표기가 없어 적은 성분만으로 평가했습니다. "
                               "전성분에 기피 성분이 들어가면 일부 Twin의 결과가 달라집니다.")


def _josa(word: str, with_final: str, without_final: str) -> str:
    last = (word or "").rstrip(" )")[-1:]
    if "가" <= last <= "힣":
        return word + (with_final if (ord(last) - 0xAC00) % 28 else without_final)
    return word + (with_final if last.isdigit() and last in "013678" else without_final)


def ingredient_label(name: str) -> str:
    return INGREDIENT_WORDS.get(name.casefold(), name)


def value_label(key: str, value: str) -> str:
    if key in ("avoid_ingredient", "prefer_ingredient"):
        return ingredient_label(value)
    return VALUE_WORDS.get((key, value), value)


def reason_phrase(key: str, value: str) -> str:
    """이유 한 구절. 소비자가 적은 기준까지만 말한다."""
    if request_language.get() == "en":
        labels = {"avoid_ingredient": f"the label lists {value}, an ingredient customers avoid",
                  "prefer_ingredient": f"the formula does not list {value}, an ingredient customers prefer",
                  "budget_usd": "the price exceeds the customer’s stated budget"}
        return labels.get(key, f"the {key} differs from the stated preference ({value})")
    word = value_label(key, value)
    if key == "avoid_ingredient":
        return f"소비자가 기피로 적은 {word} 표기"
    if key == "prefer_ingredient":
        return f"소비자가 선호로 적은 {word}의 빠짐"
    if key in FIELD_WORDS:
        return f"소비자가 선호로 적은 {_josa(word, '과', '와')}의 차이"
    if key == "budget_usd":   # value 는 over 하나. 금액을 쓰지 않는다
        return "소비자가 적은 예산을 넘는 가격"
    return f"소비자가 적은 {word}"


def change_phrase(c: CandidateFact) -> str:
    if request_language.get() == "en":
        if c.op == "REMOVE":
            return f"remove {c.value} from the proposed formula"
        if c.op == "ADD":
            return f"add {c.value} to the proposed formula"
        return f"change the {c.field} to {c.value}"
    word = value_label(c.because_key if c.op != "SET" else c.field, c.value)
    if c.op == "REMOVE":
        return f"{word} 표기 빼기"
    if c.op == "ADD":
        return f"{_josa(word, '을', '를')} 주요 성분에 넣기"
    return f"{FIELD_WORDS.get(c.field, c.field)}을 {_josa(word, '으로', '로')} 바꾸기"


def explanation_for(inp: ExplainLaunchResultInput, ids: list[str]) -> str:
    chosen = [c for c in inp.candidates if c.id in ids]
    parts: list[str] = []
    if request_language.get() == "en":
        if inp.reasons:
            top = inp.reasons[0]
            parts.append(f"The most common concern was that {reason_phrase(top.key, top.value)}.")
        if chosen:
            parts.append("Suggested changes: " + "; ".join(change_phrase(c) for c in chosen) + ".")
            parts.append("This simulation reflects preferences people saved in their Twins.")
        else:
            parts.append("There are no more suggested changes. Edit the audience or concept to run a new test.")
        if inp.ingredient_unknown:
            parts.append("Only the listed ingredients were assessed. The full label may reveal other ingredients people avoid.")
        return " ".join(parts)
    if inp.reasons:
        top = inp.reasons[0]
        parts.append(f"별로로 평가한 Twin에서 가장 많이 걸린 이유는 {reason_phrase(top.key, top.value)}입니다.")
    if chosen:
        parts.append("대안은 " + ", ".join(change_phrase(c) for c in chosen) + "입니다.")
        parts.append("근거는 소비자가 Twin에 기피나 선호로 적은 기준이고, 결과는 가상 평가입니다.")
    else:
        parts.append("남은 변경 후보가 없습니다. 대상이나 콘셉트를 직접 고쳐 새 테스트로 다시 돌려 보세요.")
    if inp.ingredient_unknown > 0:
        parts.append(UNKNOWN_INGREDIENT_SENTENCE)
    return " ".join(parts)


@rule
def plan_launch_test(inp: PlanLaunchTestInput) -> PlanLaunchTestOutput:
    keys = [o.trend_key for o in inp.options]
    note = ("콘셉트에 적힌 성분 표기, 제형, 향, 마무리감과 겹치는 트렌드 항목을 모두 골랐습니다."
            if keys else "콘셉트와 겹치는 트렌드 항목이 없습니다.")
    return PlanLaunchTestOutput(trend_keys=keys, note=copy_text(note,
        "Selected the trends that match the concept’s ingredients, texture, scent, or finish."
        if keys else "None of the available trends match this concept."))


@rule
def explain_launch_result(inp: ExplainLaunchResultInput) -> ExplainLaunchResultOutput:
    ids = [c.id for c in inp.candidates[:RULE_PICKS]]   # 후보는 코드가 이미 순서대로 놓았다
    return ExplainLaunchResultOutput(explanation=explanation_for(inp, ids), change_ids=ids)


_VERB_END = {"바꾸": "바꾼", "빼": "뺀", "넣": "넣은"}


def change_label(field: str, op: str, value: str) -> tuple[str, str]:
    """적용한 변경 한 구절(전후 비교용)의 목적어와 동사 줄기. 성분이면 성분 이름, 제형·향·마무리감이면 그 값의 말."""
    if field in FIELD_WORDS:
        name = _josa(FIELD_WORDS[field], "을", "를")
        if op == "REMOVE":
            return name, "빼"
        return f"{name} {_josa(VALUE_WORDS.get((field, value), value), '으로', '로')}", "바꾸"
    word = ingredient_label(value)
    if op == "REMOVE":
        return f"{word} 표기를", "빼"
    return _josa(word, "을", "를"), "넣"


def changes_phrase(changes: list) -> str:
    """"향을 무향으로 바꾸고 향료 표기를 뺀"처럼 이어 쓴다. 변경이 없으면 빈 글."""
    labels = [change_label(c.field, c.op, c.value) for c in changes[:3]]
    if not labels:
        return ""
    head = [f"{obj} {verb}고" for obj, verb in labels[:-1]]
    obj, verb = labels[-1]
    return " ".join([*head, f"{obj} {_VERB_END[verb]}"])


@rule
def explain_launch_change(inp: ExplainLaunchChangeInput) -> ExplainLaunchChangeOutput:
    if request_language.get() == "en":
        parts = []
        for changes, prefix in ((inp.resolved, "Most common concern addressed"),
                                (inp.remaining, "Most common concern still present"),
                                (inp.introduced, "Most common new concern")):
            if changes:
                top = changes[0]
                parts.append(f"{prefix}: {reason_phrase(top.key, top.value)}.")
        if not parts:
            parts.append("No changes in the recorded concerns were found.")
        parts.append("These are simulated responses.")
        return ExplainLaunchChangeOutput(explanation=" ".join(parts))
    phrase = changes_phrase(inp.changes)
    head = f"{phrase} 수정안에서" if phrase else "수정안에서"
    parts: list[str] = []
    if inp.resolved:
        top = inp.resolved[0]
        parts.append(f"{head} 가장 많이 풀린 이유는 {reason_phrase(top.key, top.value)}입니다.")
    else:
        parts.append(f"{head} 풀린 이유는 없습니다.")
    if inp.remaining:
        top = inp.remaining[0]
        parts.append(f"수정안에서도 별로인 Twin에게 가장 많이 남은 이유는 {reason_phrase(top.key, top.value)}입니다.")
    elif inp.introduced:
        top = inp.introduced[0]
        parts.append(f"수정안에서 새로 생긴 이유는 {reason_phrase(top.key, top.value)}입니다.")
    else:
        parts.append("수정안에서 별로로 남은 이유는 없습니다.")
    parts.append("결과는 가상 평가입니다.")
    return ExplainLaunchChangeOutput(explanation=" ".join(parts))
