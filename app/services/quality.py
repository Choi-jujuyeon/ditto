"""품질 화면 집계. 기준: docs/05-API-명세서-ADMIN.md 8절, docs/06 10절, docs/08 2-8절.

- evals: `app/eval_results/latest.json`(eval/run.py가 쓰고 커밋한다)에서 읽는다. 배포된 서버도 이 파일을 읽는다.
  모델 값이 없으면 modelCorrect=null("아직 재지 않음"). 파일이 없거나 깨졌으면 빈 목록과 resultsFound=false.
  정답 중 하나라도 사람이 확인하지 않았으면 labelsReviewed=false("정답 검토 전").
- twinValidation: validation_items 중 답한 문항. 참여자는 답한 문항이 있는 Twin 수.
  관리자 집계 규칙(docs/05 첫머리)에 따라 marketing 동의가 있는 사용자의 기록만 센다.
- quoteChecks: agent_traces.steps 의 type=guard 칸 중 인용문 대조(후기 quote_check, 기준 source_span_check,
  경쟁사 조건 offer_quote_check).
  inputSummary "N건"이 대조한 수, outputSummary "M건 걸러 냄"이 버린 수다(ai/trace.py Trace.guard).
- llmCalls: llm_calls 를 작업별로 센다. fallbackCount 는 mode=FALLBACK_RULE 인 줄.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from db.models import AgentTrace, Consent, LlmCall, Twin, User, ValidationItem, ValidationSession
from schemas.quality import (
    EvalBreakdown,
    EvalItem,
    EvalMiss,
    EvalMisses,
    LlmCallStat,
    NotMeasured,
    Quality,
    QuoteChecks,
    TwinValidationQuality,
)
from schemas.twin import Score

RESULTS_PATH = Path(__file__).resolve().parent.parent / "eval_results" / "latest.json"
QUOTE_GUARDS = frozenset({"quote_check", "source_span_check", "offer_quote_check"})
_COUNT_RE = re.compile(r"(\d+)\s*건")


# ---------------------------------------------------------------- evals (결과 파일)


def load_results(path: Path | None = None) -> dict[str, Any] | None:
    path = path or RESULTS_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        return None
    return data


def _misses(rows: list[dict[str, Any]] | None) -> list[EvalMiss]:
    return [EvalMiss(text=str(m.get("text", "")), expected=m.get("expected"), got=m.get("got"),
                     note=m.get("note"), tags=list(m.get("tags") or [])) for m in rows or []]


def _eval_item(entry: dict[str, Any]) -> EvalItem | None:
    rule = entry.get("rule")
    if not isinstance(rule, dict):
        return None  # 규칙 기준선이 없는 결과는 보여 주지 않는다
    model = entry.get("model") if isinstance(entry.get("model"), dict) else None
    model_by_key = {b["key"]: b for b in (model or {}).get("breakdown", [])}
    breakdown = [
        EvalBreakdown(key=b["key"], label=b["label"], total=int(b["total"]), rule_correct=int(b["correct"]),
                      model_correct=int(model_by_key[b["key"]]["correct"]) if b["key"] in model_by_key else None)
        for b in rule.get("breakdown", [])
    ]
    ran = [r["ranAt"] for r in (rule, model) if r and r.get("ranAt")]
    total = int(entry.get("total", 0))
    reviewed = int(entry.get("reviewedCount", 0))
    return EvalItem(
        task=entry["task"], label=entry.get("label") or entry["task"], total=total,
        model_correct=int(model["correct"]) if model else None, rule_correct=int(rule["correct"]),
        ran_at=max(ran) if ran else "", model_ran_at=model.get("ranAt") if model else None,
        model_fallback_count=int(model.get("fallbackCount", 0)) if model else None,
        labels_reviewed=bool(entry.get("labelsReviewed")) and reviewed == total,
        reviewed_count=reviewed, breakdown=breakdown,
        misses=EvalMisses(rule=_misses(rule.get("misses")), model=_misses(model.get("misses")) if model else None),
    )


# ---------------------------------------------------------------- DB 집계


def twin_validation(db: Session) -> TwinValidationQuality:
    rows = db.execute(
        select(ValidationSession.twin_id, ValidationSession.kind, ValidationItem.predicted_option,
               ValidationItem.actual_option)
        .join(ValidationSession, ValidationSession.id == ValidationItem.session_id)
        .join(Twin, Twin.id == ValidationSession.twin_id)
        .join(User, User.id == Twin.user_id)
        .join(Consent, Consent.user_id == User.id)
        .where(ValidationItem.actual_option.is_not(None), Consent.marketing.is_(True))
    ).all()
    totals = {"CALIBRATION": [0, 0], "HOLDOUT": [0, 0]}
    twins = set()
    for twin_id, kind, predicted, actual in rows:
        twins.add(twin_id)
        bucket = totals["HOLDOUT" if kind == "HOLDOUT" else "CALIBRATION"]
        bucket[0] += 1
        bucket[1] += predicted == actual
    return TwinValidationQuality(
        participants=len(twins),
        calibration=Score(total=totals["CALIBRATION"][0], match=totals["CALIBRATION"][1]),
        holdout=Score(total=totals["HOLDOUT"][0], match=totals["HOLDOUT"][1]),
    )


def _count(summary: Any) -> int:
    m = _COUNT_RE.search(str(summary or ""))
    return int(m.group(1)) if m else 0


def quote_checks(db: Session) -> QuoteChecks:
    total = verified = 0
    for steps in db.scalars(select(AgentTrace.steps)):
        for step in steps or []:
            if not isinstance(step, dict) or step.get("type") != "guard" or step.get("name") not in QUOTE_GUARDS:
                continue
            checked = _count(step.get("inputSummary"))
            dropped = min(_count(step.get("outputSummary")), checked)
            total += checked
            verified += checked - dropped
    return QuoteChecks(total=total, verified=verified)


def llm_calls(db: Session) -> list[LlmCallStat]:
    rows = db.execute(
        select(LlmCall.task, func.count(),
               func.sum(case((LlmCall.mode == "FALLBACK_RULE", 1), else_=0)),
               func.avg(LlmCall.latency_ms))
        .group_by(LlmCall.task).order_by(LlmCall.task)
    ).all()
    return [LlmCallStat(task=task or "", calls=int(calls), fallback_count=int(fb or 0),
                        avg_latency_ms=int(round(float(avg or 0)))) for task, calls, fb, avg in rows]


def build(db: Session, path: Path | None = None) -> Quality:
    data = load_results(path)
    evals: list[EvalItem] = []
    not_measured: list[NotMeasured] = []
    model_names: list[str] = []
    if data is not None:
        for entry in data["tasks"]:
            item = _eval_item(entry) if isinstance(entry, dict) and entry.get("task") else None
            if item is not None:
                evals.append(item)
                name = (entry.get("model") or {}).get("modelName") if isinstance(entry.get("model"), dict) else None
                if name:
                    model_names.append(name)
        for n in data.get("notMeasured") or []:
            if isinstance(n, dict) and n.get("task"):
                not_measured.append(NotMeasured(task=n["task"], label=n.get("label") or n["task"],
                                                reason=n.get("reason") or ""))
    return Quality(
        evals=evals,
        not_measured=not_measured,
        twin_validation=twin_validation(db),
        quote_checks=quote_checks(db),
        llm_calls=llm_calls(db),
        model_name=", ".join(sorted(set(model_names))) or None,
        labels_reviewed=bool(evals) and all(e.labels_reviewed for e in evals),
        results_found=data is not None,
    )
