"""Collect one anonymous, grounded response per Twin for the native launch survey."""

import logging
import re
from functools import partial

import cmo_llm
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from ai.guards import has_forbidden_expression, has_money_or_number, normalize_text
from cmo_evaluation import _assess_profile
from services.launch_survey_features import INGREDIENT_NAMES, LABELS


logger = logging.getLogger("app.launch_survey")

# Only explicit opposites count. An unlisted ingredient or unspecified trait is unknown.
OPPOSITES = {
    "texture:light": {"texture:rich"}, "texture:rich": {"texture:light"},
    "finish:matte": {"finish:dewy"}, "finish:dewy": {"finish:matte"},
    "scent:unscented": {"scent:scented", "scent:floral", "scent:herbal"},
    "scent:scented": {"scent:unscented"}, "scent:floral": {"scent:unscented"},
    "scent:herbal": {"scent:unscented"},
}
PRIVATE_OR_UNGROUNDED = re.compile(
    r"[@<>]|https?://|www\.|\b(?:usr|twn|agent|ingredient)[_:]|"
    r"(?:사용해\s*보니|써\s*(?:봤|보니)|직접\s*써|치료|완치|무조건|보장|검증된|임상|미백|여드름|"
    r"피부염|주름\s*개선|진정\s*효과|흡수력|알레르기|아토피|염증|지속력|보습력|항산화)", re.I)
PUBLIC_TRAITS = frozenset([*LABELS.values(), *INGREDIENT_NAMES.values()])
OVER_BUDGET = re.compile(r"예산(?:을|보다|이|에|에서)?\s*(?:초과|넘|벗어|비싸)|예산\s*밖")
WITHIN_BUDGET = re.compile(r"예산(?:을|에|과|이|에도|으로)?\s*(?:안|내|맞|적합|충분|알맞)|부담(?:이|스럽지)?\s*없")
NEGATED_EXCESS = re.compile(r"(?:초과하|넘|넘기|벗어나)지\s*않")
NEGATED_FIT = re.compile(r"(?:맞|들|충족하)지\s*않")
MISSING_NEGATION = re.compile(r"(?:들어\s*있지\s*않|포함(?:되지|되어\s*있지)\s*않|포함되지|없는\s*(?:점|제품|기획)|없어서|없으니)")


class _Statement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    fact: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=160)


class _Interview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rating: int | None = Field(ge=1, le=5)
    buyReason: _Statement | None
    hesitationReason: _Statement | None
    abstainReason: _Statement | None
    suggestedChange: _Statement | None


def _ground(label, relation, issue=None, strength=None):
    return {"label": label, "relation": relation, "issue": issue, "strength": strength}


def _ground_text(fact):
    return f"{fact['label']} · {fact['relation']}"


def _assessment(brief, agent, labels):
    default, ceiling = _assess_profile(brief, agent)
    features = set(brief["featureTags"])
    required, avoided = set(agent["requiredTags"]), set(agent["avoidedTags"])
    desired = required | set(agent["preferredTags"])
    preferred = desired - avoided
    buy = [_ground(labels[t], "무향으로 기획했고 제공된 전성분에 기피 성분인 향료 표기가 없음"
                   if t == "formula:unscented" else "기획 특성과 확인된 선호가 일치", strength=t)
           for t in sorted(features & preferred)]
    hesitate = []
    price, budget = brief["price"], agent["budget"]
    if price is not None and budget is not None:
        if price["amount"] > budget["amount"]:
            hesitate.append(_ground("예산", "제안 가격이 예산 초과", ["budget_exceeded", "price"]))
        else:
            buy.append(_ground("예산", "제안 가격이 예산 이내"))
    elif budget is not None:
        hesitate.append(_ground("가격", "예산과 비교할 제품 가격 미정", ["missing_information", "price"]))
    for tag in sorted(features & (avoided - desired)):
        hesitate.append(_ground(labels[tag], "피하고 싶은 성분이 제품에 포함됨", ["preference_conflict", tag]))
    for tag in sorted(preferred - features):
        if OPPOSITES.get(tag, set()) & features:
            hesitate.append(_ground(labels[tag], "선호와 반대되는 제품 특성이 명시됨", ["different_preference", tag]))
            limit = 2 if tag in required else 3
            ceiling = min(ceiling, limit) if ceiling else limit
            default["rating"] = min(default["rating"] or limit, limit)
        elif tag in required:
            hesitate.append(_ground(labels[tag], "기획에서 필수 조건 충족 여부 미확인", ["missing_information", tag]))
        elif tag in LABELS and not any(t.startswith(tag.split(":")[0] + ":") for t in features):
            hesitate.append(_ground(labels[tag], "선호 조건과 비교할 제품 정보가 미정", ["missing_information", tag]))
    for label in agent["conditionalLabels"]:
        hesitate.append(_ground(label, "적용 상황에 따라 달라지는 조건으로 기획만으로 판단 어려움",
                                ["conditional_criterion", label]))
    if hesitate:
        default["issue"] = hesitate[0]["issue"]
    insufficient = _ground("판단 근거", "기획과 확인된 선호의 비교만으로 결론을 내리기 어려움")
    facts = {"buyReason": buy, "hesitationReason": hesitate, "abstainReason": [*hesitate, insufficient],
             "suggestedChange": hesitate}
    return default, ceiling, facts


def _rule_response(default, facts):
    def first(field):
        return next(iter(facts[field]), None)

    positive, issue = first("buyReason"), first("hesitationReason")
    hesitation = change = None
    if issue:
        label = issue["label"]
        hesitation = f"{label} · {issue['relation']}"
        kind = issue["issue"][0]
        if kind == "budget_exceeded":
            change = "제안 가격을 낮춘 안을 검토하세요."
        elif kind == "preference_conflict":
            change = f"‘{label}’ 제외 시안을 비교하세요."
        elif kind == "different_preference":
            change = f"선호 조건인 ‘{label}’에 맞춘 시안을 비교하세요."
        else:
            change = f"기획에서 ‘{label}’ 조건을 확인할 정보를 보완하세요."
    abstain = first("abstainReason") if default["rating"] is None else None
    cited = {"buyReason": positive, "hesitationReason": issue, "suggestedChange": issue, "abstainReason": abstain}
    return {**default, "mode": "profile_rules",
            "buyReason": _ground_text(positive) if positive else None, "hesitationReason": hesitation,
            "suggestedChange": change, "abstainReason": _ground_text(abstain) if abstain else None,
            "evidence": {key: _ground_text(fact) for key, fact in cited.items() if fact}}


def _disagrees_with_fact(text, fact, field):
    # A valid fact index cannot justify an opposite claim, unrelated trait, or unsupported efficacy.
    label = fact["label"]
    if any(t in text and t not in label and t not in fact["relation"] for t in PUBLIC_TRAITS):
        return True
    if field == "suggestedChange":
        return bool(re.search(r"가격을?\s*(?:올리|인상)", text) and fact["issue"] == ["budget_exceeded", "price"])
    if field == "buyReason" and re.search(r"(?:구매하기\s*어렵|구매하지\s*않|선호하지\s*않|부적합|구매가\s*망설)", text):
        return True
    issue = fact["issue"]
    if issue == ["budget_exceeded", "price"]:
        return bool(NEGATED_EXCESS.search(text) or (WITHIN_BUDGET.search(text) and not NEGATED_FIT.search(text)))
    if label == "예산" and field == "buyReason":
        return bool(NEGATED_FIT.search(text) or (OVER_BUDGET.search(text) and not NEGATED_EXCESS.search(text)))
    if issue and issue[0] == "preference_conflict":
        return bool(MISSING_NEGATION.search(text) or re.search(r"(?<!비)선호(?:해|하는|합니다)|마음에\s*들", text))
    return False


class _InvalidAnswer(cmo_llm.InvalidProviderResponse):
    """Only local field/rule identifiers may be logged or sent with a retry."""

    def __init__(self, field, rule):
        super().__init__(rule)
        self.field, self.rule = field, rule


def _checked_statement(value, facts, field):
    if not facts:
        if value is not None:
            raise _InvalidAnswer(field, "must_be_null")
        return None, None
    if value is None:
        raise _InvalidAnswer(field, "statement_required")
    index, text = value.fact, value.text.strip()
    if not 0 <= index < len(facts):
        raise _InvalidAnswer(field, "invalid_fact_index")
    if (not text or not text.isprintable() or PRIVATE_OR_UNGROUNDED.search(text)
            or has_money_or_number(text) or has_forbidden_expression(text)):
        raise _InvalidAnswer(field, "unsafe_or_unsupported_text")
    if normalize_text(facts[index]["label"]).replace(" ", "") not in normalize_text(text).replace(" ", ""):
        raise _InvalidAnswer(field, "label_missing")
    if _disagrees_with_fact(text, facts[index], field):
        raise _InvalidAnswer(field, "fact_mismatch")
    return text, facts[index]


def _interview(model, brief, questions, facts, ceiling, feedback=None):
    public_facts = {key: [{"index": i, "label": f["label"], "relation": f["relation"]} for i, f in enumerate(rows)]
                    for key, rows in facts.items()}
    concept = {"category": brief["category"], "features": list(brief["featureLabels"].values()),
               "price": brief["price"], "volumeMl": brief["volumeMl"]}
    reply = cmo_llm.interview_twin(model, concept=concept, questions=questions,
                                   grounds=public_facts, rating_ceiling=ceiling,
                                   **({"feedback": feedback} if feedback else {}))
    try:
        interview = _Interview.model_validate(reply)
    except ValidationError:
        raise _InvalidAnswer("answer", "invalid_schema") from None
    rating = interview.rating
    if rating is not None and (ceiling is None or rating > ceiling):
        raise _InvalidAnswer("rating", "rating_out_of_bounds")
    answer = {"mode": "model", "rating": rating, "strength": None, "issue": None, "evidence": {}}
    for field, allowed in facts.items():
        if field == "abstainReason" and rating is not None:
            allowed = []
        answer[field], fact = _checked_statement(getattr(interview, field), allowed, field)
        if fact:
            answer["evidence"][field] = _ground_text(fact)
        if fact and field == "buyReason":
            answer["strength"] = fact["strength"]
        if fact and field == "hesitationReason":
            answer["issue"] = fact["issue"]
    return answer


def _respond(model, brief, agent, questions, *, labels):
    default, ceiling, facts = _assessment(brief, agent, labels)
    if not model:
        return _rule_response(default, facts)
    feedback = None
    for attempt in range(1, 3):
        try:
            return _interview(model, brief, questions, facts, ceiling, feedback)
        except cmo_llm.InvalidProviderResponse as exc:
            fallback = "invalid_model_response"
            field, rule = (exc.field, exc.rule) if isinstance(exc, _InvalidAnswer) else ("answer", "invalid_schema")
            feedback = {"field": field, "rule": rule}
            logger.warning("Twin interview validation attempt=%d field=%s rule=%s", attempt, field, rule)
        except cmo_llm.ProviderError:
            fallback = "provider_unavailable"
            break
    return {**_rule_response(default, facts), "fallback": fallback}


def native_respondent(labels):
    return partial(_respond, labels=labels)


def public_response(ordinal, answer):
    rating = answer["rating"]
    verdict = "abstained" if rating is None else ("positive" if rating >= 4 else "mixed" if rating == 3 else "negative")
    return {"ordinal": ordinal, "verdict": verdict, **{field: answer[field] for field in (
        "rating", "mode", "buyReason", "hesitationReason", "abstainReason", "suggestedChange", "evidence")}}
