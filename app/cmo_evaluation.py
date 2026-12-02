"""Run a single-concept survey against frozen, consented agent and review data."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

from cmo_inputs import PANEL_LIMIT, TAG_LABELS, evaluation_trend


POLICY_VERSION = "cmo-score-v2"
SURVEY_TEMPLATE_VERSION = "cmo-agent-survey-v2"
MIN_VALID = 5
TREND_SHORTFALL = {
    "missing_source": "TREND_SOURCE_MISSING",
    "incomplete_window": "TREND_WINDOW_INCOMPLETE",
    "unsupported_tags": "TREND_TAGS_UNSUPPORTED",
    "no_tagged_reviews": "NO_TAGGED_REVIEWS",
}
METRIC_LABEL = {"purchase_intent": "구매 고려 의향", "concept_preference": "콘셉트 선호도"}


def _round_half_up(value, places=1):
    """Round exact fractions, including signed changes, only on display."""
    scale = 10 ** places
    magnitude = abs(value) * scale
    rounded = (2 * magnitude.numerator + magnitude.denominator) // (2 * magnitude.denominator)
    return (rounded if value >= 0 else -rounded) / scale


def _panel_score(ratings):
    if len(ratings) < MIN_VALID:
        return None
    return 25 * (Fraction(sum(ratings), len(ratings)) - 1)


def _metric(brief):
    return "purchase_intent" if brief.get("price") is not None else "concept_preference"


def _budget_issue(price, budget):
    if not price or not budget or price["currency"] != budget["currency"]:
        return None
    if "amount" in price:
        lower = upper = price["amount"]
    else:
        lower, upper = price["minAmount"], price["maxAmount"]
    if budget["amount"] < lower:
        return ["budget_exceeded", "price"]
    if budget["amount"] < upper:
        return ["conditional_price", "price"]
    return None


def _questions(metric, topic):
    if metric == "purchase_intent":
        prompt = "제시된 가격과 기획 설명을 고려할 때 이 제품을 구매할 의향은 어느 정도인가요?"
    else:
        prompt = "가격이 정해지지 않은 상태에서 이 제품 콘셉트가 취향에 얼마나 맞나요?"
    change = "기획에서 무엇을 바꾸거나 더 확인하면 판단하는 데 도움이 될까요?"
    references = []
    if topic:
        change += f" {topic} 관련 사항을 포함해 자유롭게 답해주세요."
        references = ["ev-trend-question"]
    return [
        {"questionId": "base-intent", "kind": metric, "prompt": prompt + " (1 매우 낮음 ~ 5 매우 높음, 또는 판단 보류)", "trendEvidenceIds": []},
        {"questionId": "reason", "kind": "supplemental", "prompt": "내가 평소 중요하게 보는 조건 중 어떤 점이 이 판단에 가장 영향을 주었나요?", "trendEvidenceIds": []},
        {"questionId": "change", "kind": "supplemental", "prompt": change + " 없다면 없다고 답해주세요.", "trendEvidenceIds": references},
    ]


def _assess_profile(brief, agent):
    """Return the profile vote and the highest rating supported by its evidence."""
    features = set(brief["featureTags"])
    desired = set(agent.get("preferredTags", []))
    required = set(agent.get("requiredTags", []))
    avoided = set(agent.get("avoidedTags", []))
    # An unresolved like/dislike for the same trait supports neither conclusion.
    ambiguous = (desired | required) & avoided
    weights = {tag: 1 for tag in desired - ambiguous}
    weights.update({tag: 2 for tag in required - ambiguous})
    matches = features & weights.keys()
    conflicts = sorted((features & avoided) - ambiguous)
    unknown = sorted(required - features - ambiguous)
    strength = min(matches, key=lambda tag: (-weights[tag], tag)) if matches else None
    issue = _budget_issue(brief.get("price"), agent.get("budget"))
    over_budget = issue == ["budget_exceeded", "price"]
    conditional_price = issue == ["conditional_price", "price"]
    if issue is None and conflicts:
        issue = ["preference_conflict", conflicts[0]]
    elif issue is None and unknown:
        issue = ["missing_information", unknown[0]]
    if not (matches or conflicts or over_budget):
        return {"rating": None, "strength": None, "issue": issue}, None

    # Unspecified product traits supply no signed evidence. They remain in the
    # denominator so a single matching trait cannot settle a multi-trait profile.
    negative_weight = 2 * len(conflicts)
    support = sum(weights[tag] for tag in matches) - negative_weight
    total_weight = sum(weights.values()) + negative_weight
    rating = int(_round_half_up(3 + 2 * Fraction(support, total_weight), 0)) if total_weight else 3
    # Strong approval needs corroboration. An unassessed additional product
    # trait or an unspecified requirement limits confidence in a lone match.
    if over_budget or (conflicts and not matches):
        ceiling = 2
    elif conflicts or (len(matches) == 1 and (unknown or len(features) > 1)):
        ceiling = 3
    elif len(matches) == 1 or conditional_price or unknown:
        ceiling = 4
    else:
        ceiling = 5
    return {"rating": min(rating, ceiling), "strength": strength, "issue": issue}, ceiling


def _profile_response(brief, agent):
    answer, _ = _assess_profile(brief, agent)
    return answer


def _model_response(model, brief, agent, questions):
    from cmo_llm import survey_agent

    default, ceiling = _assess_profile(brief, agent)
    profile = {key: agent.get(key) for key in ("preferredTags", "requiredTags", "avoidedTags", "budget", "audienceTags")}
    # The generative worker gets a private profile without any identity, market
    # measure, observed popularity, other agents' votes, or former rating.
    reply = survey_agent(model, brief=brief, profile=profile, questions=[
        {"questionId": q["questionId"], "prompt": q["prompt"]} for q in questions
    ])
    rating = reply["rating"]
    if rating is not None and (type(rating) is not int or not 1 <= rating <= 5):
        raise ValueError("Invalid survey rating")
    if ceiling is None:
        rating = None
    elif rating is not None:
        rating = min(rating, ceiling)
    offered = set(brief["featureTags"])
    desired = set(agent.get("preferredTags", [])) | set(agent.get("requiredTags", []))
    avoided = set(agent.get("avoidedTags", []))
    strength = reply["strengthTag"]
    if strength not in (desired & offered) - avoided:
        strength = None
    concern, kind = reply["concernTag"], reply["changeType"]
    issue = default["issue"]
    if issue is None:
        if kind == "missing_information" and concern in desired - offered - avoided:
            issue = [kind, concern]
    # Retests and findings use only grounded fields. The model's unconstrained
    # reason and requested change have no evidence references and are discarded.
    return {"rating": rating, "strength": strength, "issue": issue}


def _asked_agents(agents, brief, questions, model, respondent=None):
    # Selection by market/target and consent happens before the input is frozen.
    ids = [agent["agentId"] for agent in agents]
    if len(ids) > PANEL_LIMIT or len(set(ids)) != len(ids):
        raise ValueError("Invalid frozen survey cohort")
    def interview(agent):
        if respondent:
            return respondent(model, brief, agent, questions)
        if model:
            return _model_response(model, brief, agent, questions)
        return _profile_response(brief, agent)

    if model and agents:
        with ThreadPoolExecutor(max_workers=min(len(agents), 4)) as executor:
            responses = list(executor.map(interview, agents))
    else:
        responses = [interview(agent) for agent in agents]
    return dict(zip(ids, responses))


def _evidence(identifier, source, snapshot, time, measure, numerator, denominator):
    return {"evidenceId": identifier, "source": source, "snapshotId": snapshot, "observedAt": time,
            "measure": measure, "numerator": numerator, "denominator": denominator}


def _finding(text, evidence_id):
    return {"text": text, "evidenceIds": [evidence_id]}


def _issue_text(kind, tag, labels):
    name = labels.get(tag, tag)
    if kind == "budget_exceeded":
        return ("예산을 넘는 가격", "다른 조건을 유지하고 제안 가격만 조정한 뒤, 같은 예산대에서 다시 평가해 보세요.")
    if kind == "conditional_price":
        return ("가격대 중 일부만 예산에 맞음", "최종 판매가에 따라 구매 판단이 달라질 수 있습니다. 제안 가격을 좁히거나 확정한 뒤 새 평가로 확인해보세요.")
    if kind == "preference_conflict":
        return (f"제안한 특성 ‘{name}’에 대한 비선호", f"‘{name}’의 강도나 제품 적용 여부를 바꾼 시안을 만들고 같은 대상에게 다시 물어보세요.")
    if kind == "different_preference":
        return (f"선호하는 ‘{name}’과 제안한 특성이 다름", f"‘{name}’을 적용한 시안을 비교해 보세요.")
    if kind == "conditional_criterion":
        return (f"‘{name}’ 조건의 적용 상황 미확인", f"‘{name}’이 적용되는 상황을 확인해 보세요.")
    return (f"‘{name}’ 관련 정보 부족", f"‘{name}’을 원하는 에이전트가 판단할 수 있도록 목표나 사용 조건을 기획에 명시한 뒤 다시 물어보세요.")


def _panel_findings(answers, metric, labels, snapshot_id, time):
    evidence, explanations, improvements = [], [], []
    valid = [answer for answer in answers.values() if answer["rating"] is not None]
    if valid:
        high = sum(answer["rating"] >= 4 for answer in valid)
        label = METRIC_LABEL[metric]
        evidence.append(_evidence("ev-panel-high", "agent_survey", snapshot_id, time,
                                  f"가상 {label} 4~5점 / 1~5점 유효 응답", high, len(valid)))
        explanations.append(_finding(f"가상 에이전트의 유효 응답 {len(valid)}개 중 {high}개가 {label}을 4~5점으로 평가했습니다.", "ev-panel-high"))

    strengths = Counter(answer["strength"] for answer in valid if answer["strength"])
    if strengths:
        tag = min(strengths, key=lambda item: (-strengths[item], item))
        label = labels.get(tag, tag)
        evidence.append(_evidence("ev-strength", "agent_survey", snapshot_id, time,
                                  f"‘{label}’을 자신의 선호와 맞는 특성으로 꼽은 에이전트 / 유효 응답", strengths[tag], len(valid)))
        explanations.append(_finding(f"{strengths[tag]}개의 응답에서 ‘{label}’이 선호와 맞는 특성으로 꼽혔습니다.", "ev-strength"))

    issues = Counter(tuple(answer["issue"]) for answer in answers.values() if answer["issue"])
    for index, ((kind, tag), count) in enumerate(sorted(issues.items(), key=lambda item: (-item[1], item[0]))[:3], 1):
        label, action = _issue_text(kind, tag, labels)
        identifier = f"ev-change-{index}"
        evidence.append(_evidence(identifier, "agent_survey", snapshot_id, time, f"{label} / 초대한 가상 에이전트", count, len(answers)))
        improvements.append(_finding(f"가상 에이전트 {len(answers)}명 중 {count}명의 응답에서 ‘{label}’ 문제가 나타났습니다. {action}", identifier))
    if valid and not improvements:
        if strengths:
            improvements.append(_finding(f"다음 시안에서도 ‘{label}’은 유지하고, 다른 한 가지 조건만 바꿔 선호가 유지되는지 비교해보세요.", "ev-strength"))
        else:
            improvements.append(_finding("구체적인 보완 조건이 관측되지 않았습니다. 동일한 설문을 다른 타깃에서도 확인해보세요.", "ev-panel-high"))
    return evidence, explanations, improvements


def _comparison(baseline, brief, source, answers, labels):
    report, private = baseline["report"], baseline["privateResult"]
    snapshot = report["snapshots"]
    old_brief = snapshot["brief"]
    result = {"baselineEvaluationId": baseline["evaluationId"], "reason": None, "matchedValidCount": 0,
              "beforePanelScore": None, "afterPanelScore": None, "deltaPanelScore": None, "concerns": []}
    if _metric(brief) != _metric(old_brief):
        result["reason"] = "metric_changed"
    elif brief.get("price") != old_brief.get("price"):
        result["reason"] = "price_changed"
    elif any(brief[field] != old_brief[field] for field in ("market", "category", "targetAudience")):
        result["reason"] = "audience_changed"
    elif (snapshot["panelSnapshotId"] != source["panelSnapshotId"]
          or snapshot["trendSnapshotId"] != source["trendSnapshotId"]):
        result["reason"] = "snapshot_changed"
    if result["reason"]:
        return result
    old_answers = private["answers"]
    paired = [(old_answers[key], current) for key, current in answers.items()
              if key in old_answers and current["rating"] is not None and old_answers[key]["rating"] is not None]
    result["matchedValidCount"] = len(paired)
    if len(paired) < MIN_VALID:
        result["reason"] = "insufficient_pairs"
        return result
    before = _panel_score([prior["rating"] for prior, _ in paired])
    after = _panel_score([current["rating"] for _, current in paired])
    before_issues = Counter(tuple(prior["issue"]) for prior, _ in paired if prior["issue"])
    after_issues = Counter(tuple(current["issue"]) for _, current in paired if current["issue"])
    for kind, tag in sorted(before_issues.keys() | after_issues.keys()):
        text, _ = _issue_text(kind, tag, labels)
        result["concerns"].append({"issue": text, "beforeCount": before_issues[(kind, tag)],
                                   "afterCount": after_issues[(kind, tag)]})
    result.update(beforePanelScore=_round_half_up(before), afterPanelScore=_round_half_up(after),
                  deltaPanelScore=_round_half_up(after - before))
    return result


def evaluate(brief, source, *, finished_at, baseline=None, archive_brief=None, respondent=None):
    """Return public evaluation fields and a private response ledger for matched retests."""
    frozen_trend = source["trend"]
    labels = {**TAG_LABELS, **frozen_trend.get("tagLabels", {})}
    # The historical catalog records topic mentions, separate from directional panel preferences.
    trend = evaluation_trend(frozen_trend, archive_brief if archive_brief is not None else brief)
    trend_snapshot = source.get("trendSnapshotId")
    panel_snapshot = source.get("panelSnapshotId")
    metric = _metric(brief)
    evidence, explanations = [], []
    topic = None
    # Select a neutral follow-up topic from the fixed category, independent of
    # the brief's own tags, so unchanged market inputs produce the same questions.
    if not frozen_trend.get("reason") and trend_snapshot:
        observed = Counter()
        denominator = 0
        for bucket in frozen_trend["counts"]:
            denominator += bucket["count"]
            for tag in set(bucket["tags"]):
                observed[tag] += bucket["count"]
        if denominator and observed:
            tag = min(observed, key=lambda item: (-observed[item], item))
            topic = labels.get(tag, tag)
            evidence.append(_evidence("ev-trend-question", "internal_trend", trend_snapshot, source["asOf"],
                                      f"중립 보충 질문의 주제 ‘{topic}’ 언급 / 유효 태깅 후기", observed[tag], denominator))

    questions = _questions(metric, topic)
    answers = _asked_agents(source["agents"], brief, questions, source.get("model"), respondent)
    ratings = [answer["rating"] for answer in answers.values() if answer["rating"] is not None]
    panel_score = _panel_score(ratings)
    panel = {"metric": metric, "questions": questions, "invitedCount": len(answers), "validCount": len(ratings),
             "refusedCount": len(answers) - len(ratings), "invalidOrMissingCount": 0,
             "ratingHistogram": [ratings.count(stars) for stars in range(1, 6)],
             "score": _round_half_up(panel_score) if panel_score is not None else None}
    panel_evidence, panel_explanations, improvements = _panel_findings(answers, metric, labels, panel_snapshot, finished_at)
    evidence.extend(panel_evidence)
    explanations.extend(panel_explanations)
    reasons = []
    if panel_score is None:
        reasons.append("INSUFFICIENT_VALID_AGENTS")
    trend_score = None
    if trend["dataStatus"] == "available":
        matches, population = trend["matchedUniqueReviews"], trend["eligibleTaggedReviews"]
        trend_score = Fraction(100 * matches, population)
        trend["score"] = _round_half_up(trend_score)
        if archive_brief is None:
            measure = "제안의 특징 중 하나 이상을 언급한 고유 후기 / 같은 시장·제품군의 태깅 후기"
            explanation = f"시장·제품군의 태깅 후기 {population}건 중 {matches}건이 제안한 특징을 하나 이상 언급했습니다."
        else:
            measure = "기획 관련 주제를 언급한 보관 후기 행 / 같은 제품군의 주제 태깅 후기 행"
            explanation = f"같은 제품군의 과거 태깅 후기 {population}건 중 {matches}건에서 기획 관련 주제를 언급했습니다. 후기 작성 국가와 선호 방향은 집계하지 않았습니다."
        evidence.append(_evidence("ev-trend-match", "internal_trend", trend_snapshot, source["asOf"],
                                  measure, matches, population))
        explanations.append(_finding(explanation, "ev-trend-match"))
    else:
        reasons.append(TREND_SHORTFALL[trend["reason"]])

    total = None if reasons else _round_half_up((7 * panel_score + 3 * trend_score) / 10)
    fields = {"status": "insufficient_data" if reasons else "completed", "finishedAt": finished_at,
              "panel": panel, "trend": trend, "totalScore": total, "evidence": evidence,
              "explanations": explanations, "improvements": improvements, "insufficiencyReasons": reasons, "failure": None}
    if baseline:
        fields["comparison"] = _comparison(baseline, brief, source, answers, labels)
    return fields, {"answers": answers}
