"""평가 실행기. 기준: docs/06-AI-에이전트-명세서.md 10절, docs/작업지시/M6-품질과-마무리.md.

    python -m eval.run --task classify_signal --mode rule      # 키 없이 돈다
    python -m eval.run --task all --mode both                  # 키와 모델 이름이 있는 터미널에서 사람이 실행

- 규칙 결과와 모델 결과를 각각 세어 `app/eval_results/latest.json`에 쓴다. 이 파일은 커밋한다.
  배포된 서버가 이 파일을 읽어 관리자 품질 화면에 보여 준다(운영 DB에는 내 PC에서 닿지 않는다).
- `--mode rule`은 규칙 함수(ai/fallback.py)를 바로 부른다. 키도 DB도 쓰지 않는다.
- `--mode model`은 OPENAI_API_KEY와 OPENAI_MODEL이 없으면 돌지 않고 이유를 알려 준다(값은 출력하지 않는다).
  모델이 실패해 규칙으로 내려간 문장은 모델이 틀린 것으로 세고 `fallbackCount`에 따로 적는다.
  모든 문장이 규칙으로 내려가면 모델 값을 쓰지 않는다.
- 평가 자료가 바뀌면(sha256이 다르면) 다른 방식의 이전 결과는 지운다. 낡은 숫자를 보여 주지 않는다.
- 틀린 문장 목록(문장, 기대값, 나온 값)을 결과에 남긴다.
- 정답은 사람이 확인한 줄만 `reviewed: true`다. 하나라도 false면 `labelsReviewed=false`.

모델 비교용 옵션(tools/bench-models.mjs 가 쓴다):

    python -m eval.run --task all --mode model --out /repo/.bench/screen/x.json --limit 12 --tagged 6

- `--out`: 결과 파일. 없으면 위의 latest.json.
- `--limit N`: 작업마다 고르게 N건(함정 문장·조건이 붙은 문장이 비율대로). `--out`과 함께만 쓴다.
  `--tagged K`를 주면 그 N건 가운데 K건을 함정·조건 문장으로 채운다.
- `--mode model` 결과에 모델이 답한 수, 규칙으로 내려간 오류 코드별 수, 호출 시간(평균·중앙값·95%),
  구조화 출력/JSON 응답으로 받은 수를 더한다. 문장은 LLM_MAX_CONCURRENCY 만큼 동시에 보낸다.
- `tool_call`: Twin 에이전트의 도구 정의와 시스템 프롬프트로 call_with_tools 를 고정 질문 4개에 한 번씩.
  모델 모드에서만 재고 결과는 `toolCall`에 쓴다(관리자 품질 화면의 tasks 에는 넣지 않는다).
- 평가는 DB를 쓰지 않는다. 모델 호출 기록(recorder)은 평가 동안 메모리로만 모아 센다.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import statistics
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
DATA_DIR = ROOT / "eval" / "data"
RESULTS_PATH = APP_DIR / "eval_results" / "latest.json"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

TASKS = ("classify_signal", "extract_criteria", "extract_competitor_offer")
TOOL_TASK = "tool_call"  # 모델 모드에서만. --task all 에 들어간다
LABELS = {
    "classify_signal": "구매 보류 사유 분류",
    "extract_criteria": "Twin 기준 뽑기",
    "extract_competitor_offer": "경쟁사 조건 뽑기",
    TOOL_TASK: "Twin 도구 호출",
}
# tool_call 의 고정 질문: (문장, 답할 언어, 보고 있는 상품 ID). 상품 ID 는 시드 카탈로그의 것
TOOL_QUESTIONS = (
    ("A 선크림을 내 수분크림 위에 덧발라도 될까?", "ko", "prod_us_wb50"),
    ("향이 없는 선크림 추천해 줘", "ko", None),
    ("이거 지금 사면 무료 배송까지 얼마 남았어?", "ko", "prod_us_wb20"),
    ("Does this cream have any of the ingredients I avoid?", "en", "prod_us_cx96"),
)
# 경쟁사 조건에서 비교하는 숫자 필드(docs/05 3절 CompetitorOffer). pricePer10mlUsd 는 코드가 계산하므로 뺀다
OFFER_NUMBER_FIELDS = ("priceUsd", "volumeMl", "discountUsd", "discountPct", "minOrderUsd", "freeShippingThresholdUsd")


class Skip(Exception):
    """이 작업을 지금은 잴 수 없다(예: M5가 병합되기 전)."""


@dataclass
class Case:
    id: str
    text: str
    lang: str | None
    expected: Any
    reviewed: bool
    tags: set[str] = field(default_factory=set)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Scored:
    correct: bool
    got: Any
    tag_correct: dict[str, bool] = field(default_factory=dict)  # 부분 집합별 맞음(조건까지 맞혔는지 등)


@dataclass
class Adapter:
    task: str
    load: Callable[[], tuple[list[Case], list[Path]]]
    run_rule: Callable[[Case], Any]
    run_model: Callable[[Case], tuple[Any, str]]  # (출력, ai.mode)
    score: Callable[[Case, Any], Scored]
    breakdown: dict[str, str]  # 태그 → 화면에 쓸 이름


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for no, line in enumerate(_text(path).splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path.relative_to(ROOT)} {no}번째 줄이 JSON이 아닙니다: {exc.msg}") from None
    return rows


def _text(path: Path) -> str:
    """줄 끝을 LF 로 맞춘 글. Windows 체크아웃(CRLF)과 리눅스에서 같은 값이 나오게 한다."""
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _sha(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.relative_to(ROOT).as_posix().encode())
        h.update(_text(p).encode("utf-8"))
    return h.hexdigest()


# ---------------------------------------------------------------- classify_signal


def _load_signals() -> tuple[list[Case], list[Path]]:
    path = DATA_DIR / "signals.jsonl"
    cases = []
    for i, row in enumerate(_read_jsonl(path), start=1):
        tags = {"trap"} if row.get("trap") else set()
        cases.append(Case(id=f"signals:{i}", text=row["text"], lang=row.get("lang"), expected=row["expected"],
                          reviewed=row.get("reviewed") is True, tags=tags))
    return cases, [path]


def _signal_input(case: Case):
    from ai.tasks.classify_signal import ClassifySignalInput

    return ClassifySignalInput(text=case.text, lang=case.lang)


def _signal_rule(case: Case):
    from ai import fallback

    return fallback.get_rule("classify_signal")(_signal_input(case))


def _signal_model(case: Case):
    from ai.client import run_task
    from ai.tasks.classify_signal import ClassifySignalOutput

    out, meta = run_task("classify_signal", _signal_input(case), ClassifySignalOutput)
    return out, meta.mode


def _signal_score(case: Case, out) -> Scored:
    ok = out.category == case.expected
    return Scored(correct=ok, got=out.category, tag_correct={"trap": ok})


# ---------------------------------------------------------------- extract_criteria


def _load_criteria() -> tuple[list[Case], list[Path]]:
    path = DATA_DIR / "criteria.jsonl"
    cases = []
    for i, row in enumerate(_read_jsonl(path), start=1):
        expected = row["expected"]
        tags = {"condition"} if any(e.get("condition") for e in expected) else set()
        cases.append(Case(id=f"criteria:{i}", text=row["text"], lang=row.get("lang"), expected=expected,
                          reviewed=row.get("reviewed") is True, tags=tags))
    return cases, [path]


def _criteria_input(case: Case):
    from ai.tasks.extract_criteria import ExtractCriteriaInput

    return ExtractCriteriaInput(text=case.text, lang=case.lang, context="FEEDBACK")


def _criteria_rule(case: Case):
    from ai import fallback

    return fallback.get_rule("extract_criteria")(_criteria_input(case))


def _criteria_model(case: Case):
    from ai.client import run_task
    from ai.tasks.extract_criteria import ExtractCriteriaOutput

    out, meta = run_task("extract_criteria", _criteria_input(case), ExtractCriteriaOutput)
    return out, meta.mode


def _norm_value(value: Any) -> Any:
    if isinstance(value, bool):
        return ("b", value)
    if isinstance(value, (int, float)):
        return ("n", round(float(value), 2))
    if isinstance(value, (list, tuple)):
        return ("l", tuple(sorted(str(v).strip().casefold() for v in value)))
    if isinstance(value, str):
        text = value.strip()
        try:
            return ("n", round(float(text), 2))
        except ValueError:
            return ("s", text.casefold())
    return ("s", str(value).casefold())


def _criteria_score(case: Case, out) -> Scored:
    # 기존 기준을 주지 않으므로 updates 는 비어 있어야 한다. 있으면 그것도 나온 값에 넣는다
    got = [{"key": p.key, "value": p.value, **({"condition": p.condition} if p.condition else {})} for p in out.proposals]
    got += [{"key": "(update)", "value": u.new_value} for u in out.updates]
    want = sorted((e["key"], _norm_value(e["value"])) for e in case.expected)
    have = sorted((g["key"], _norm_value(g["value"])) for g in got)
    ok = want == have  # docs/06 10절: key와 value가 모두 일치한 문장
    cond_ok = ok
    if ok:
        by_kv = {(g["key"], _norm_value(g["value"])): g for g in got}
        for e in case.expected:
            if e.get("condition") and not by_kv[(e["key"], _norm_value(e["value"]))].get("condition"):
                cond_ok = False
    return Scored(correct=ok, got=got, tag_correct={"condition": cond_ok})


# ---------------------------------------------------------------- extract_competitor_offer (M5)


def _offer_module():
    """M5의 작업 모듈과 입출력 모델. 없으면 Skip."""
    try:
        module = importlib.import_module("ai.tasks.extract_competitor_offer")
    except ImportError:
        raise Skip("ai/tasks/extract_competitor_offer.py가 아직 없습니다(M5 병합 전)") from None
    from ai import fallback

    try:
        fallback.get_rule("extract_competitor_offer")
    except KeyError:
        raise Skip("규칙 함수 extract_competitor_offer가 아직 없습니다(M5 병합 전)") from None
    inp_cls = getattr(module, "ExtractCompetitorOfferInput", None)
    out_cls = getattr(module, "ExtractCompetitorOfferOutput", None)
    if inp_cls is None or out_cls is None:
        raise Skip("ExtractCompetitorOfferInput/Output 모델을 찾지 못했습니다. eval/run.py의 연결을 M5에 맞춰야 합니다")
    return module, inp_cls, out_cls


def _load_offers() -> tuple[list[Case], list[Path]]:
    _offer_module()
    folder = DATA_DIR / "offers"
    cases, paths, missing = [], [], []
    for txt in sorted(folder.glob("*.txt")):
        answer = txt.with_suffix(".json")
        if not answer.is_file():
            missing.append(txt.name)
            continue
        meta = json.loads(_text(answer))
        cases.append(Case(id=f"offers:{txt.stem}", text=_text(txt).strip(), lang="en",
                          expected=meta["expected"], reviewed=meta.get("reviewed") is True,
                          extra={"retailer": meta.get("retailer"), "file": txt.name}))
        paths += [txt, answer]
    if missing:
        print(f"[extract_competitor_offer] 정답 .json이 없어 건너뛴 안내문: {', '.join(missing)}")
    if not cases:
        raise Skip("정답이 있는 안내문이 없습니다")
    return cases, paths


def _offer_input(case: Case):
    _, inp_cls, _ = _offer_module()
    fields = inp_cls.model_fields
    candidates = {
        "raw_text": case.text, "text": case.text, "competitor_name": case.extra.get("retailer"),
        "competitor_id": "cmp_eval", "source_url": None, "is_hypothetical": False,
    }
    data = {k: v for k, v in candidates.items() if k in fields}
    try:
        return inp_cls(**data)
    except Exception as exc:  # noqa: BLE001
        raise Skip(f"입력 모델을 만들지 못했습니다({type(exc).__name__}). eval/run.py의 연결을 M5에 맞춰야 합니다") from None


def _offer_rule(case: Case):
    from ai import fallback

    return fallback.get_rule("extract_competitor_offer")(_offer_input(case))


def _offer_model(case: Case):
    from ai.client import run_task

    _, _, out_cls = _offer_module()
    out, meta = run_task("extract_competitor_offer", _offer_input(case), out_cls)
    return out, meta.mode


def _offer_drafts(out) -> list[dict[str, Any]]:
    data = out.model_dump(by_alias=True, mode="json") if hasattr(out, "model_dump") else dict(out)
    for key in ("drafts", "offers", "items"):
        if isinstance(data.get(key), list):
            return [d for d in data[key] if isinstance(d, dict)]
    return [data]


def _num_tuple(d: dict[str, Any]) -> tuple:
    out = []
    for f in OFFER_NUMBER_FIELDS:
        v = d.get(f)
        out.append(None if v is None else round(float(v), 2))
    return tuple(out)


def _offer_score(case: Case, out) -> Scored:
    """숫자 필드가 모두 일치: 정답의 조건마다 숫자 필드가 같은 초안이 있고, 숫자가 있는 초안이 정답 밖에 없다."""
    got_rows = [t for t in (_num_tuple(d) for d in _offer_drafts(out)) if any(v is not None for v in t)]
    want_rows = [_num_tuple(e) for e in case.expected]
    ok = sorted(got_rows, key=str) == sorted(want_rows, key=str)
    got = [{f: v for f, v in zip(OFFER_NUMBER_FIELDS, t) if v is not None} for t in got_rows]
    return Scored(correct=ok, got=got)


ADAPTERS = {
    "classify_signal": Adapter("classify_signal", _load_signals, _signal_rule, _signal_model, _signal_score,
                               {"trap": "함정 문장(낱말만 보면 틀리는 문장)"}),
    "extract_criteria": Adapter("extract_criteria", _load_criteria, _criteria_rule, _criteria_model, _criteria_score,
                                {"condition": "조건이 붙은 문장(조건까지 맞힘)"}),
    "extract_competitor_offer": Adapter("extract_competitor_offer", _load_offers, _offer_rule, _offer_model,
                                        _offer_score, {}),
}


# ---------------------------------------------------------------- 실행


def _expected_view(case: Case) -> Any:
    """틀린 문장 목록에 적을 기대값. 경쟁사 조건의 offerType 은 비교하지 않으므로 뺀다."""
    if isinstance(case.expected, list):
        return [{k: v for k, v in e.items() if k != "offerType"} for e in case.expected]
    return case.expected


def pick_even(cases: list[Case], limit: int | None, tagged: int | None = None) -> list[Case]:
    """앞에서부터가 아니라 고르게 limit 건. 태그(함정·조건) 묶음과 언어 묶음이 비율대로 섞인다.

    tagged 를 주면 limit 가운데 그만큼을 태그가 있는 문장으로 채운다(있는 만큼까지). 순서는 원래 순서.
    """
    if limit is None or limit >= len(cases):
        return list(cases)
    limit = max(0, limit)
    with_tag = [c for c in cases if c.tags]
    without = [c for c in cases if not c.tags]
    if tagged is None:
        share = round(limit * len(with_tag) / len(cases)) if cases else 0
    else:
        share = tagged
    share = min(share, len(with_tag), limit)
    rest = min(limit - share, len(without))
    share = min(limit - rest, len(with_tag))  # 한쪽이 모자라면 다른 쪽으로 채운다
    picked = {id(c) for c in _spread(with_tag, share) + _spread(without, rest)}
    return [c for c in cases if id(c) in picked]


def _spread(group: list[Case], k: int) -> list[Case]:
    """묶음에서 k 건을 언어별로 번갈아 고르게."""
    if k <= 0:
        return []
    by_lang: dict[Any, list[Case]] = {}
    for c in group:
        by_lang.setdefault(c.lang, []).append(c)
    mixed: list[Case] = []  # 언어를 번갈아 늘어놓은 뒤 같은 간격으로 고른다
    lanes = list(by_lang.values())
    for i in range(max((len(lane) for lane in lanes), default=0)):
        mixed += [lane[i] for lane in lanes if i < len(lane)]
    return [mixed[int((i + 0.5) * len(mixed) / k)] for i in range(k)]


def _latency(values: list[float]) -> dict[str, Any]:
    """평균·중앙값·95% 값(ms, 가까운 순위). 값이 없으면 None."""
    if not values:
        return {"count": 0, "mean": None, "p50": None, "p95": None}
    ordered = sorted(values)
    p95 = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
    return {"count": len(ordered), "mean": round(statistics.fmean(ordered)), "p50": round(statistics.median(ordered)),
            "p95": round(p95)}


class _ModelStats:
    """모델 모드에서 센 값. 오류 코드는 recorder 가 넘기는 llm_calls 한 줄에서, 받은 경로는 client 의 요청 함수에서."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.rows: list[dict[str, Any]] = []
        self.paths: Counter[str] = Counter()

    def add_row(self, row: dict[str, Any]) -> None:
        with self.lock:
            self.rows.append({"task": row.get("task"), "ok": row.get("ok"), "error_code": row.get("error_code")})

    def add_path(self, kind: str) -> None:
        with self.lock:
            self.paths[kind] += 1


@contextmanager
def _measure(stats: _ModelStats):
    """평가 동안 llm_calls 기록을 메모리 stats 로만 보내고(DB에 쓰지 않는다), 구조화/JSON 응답 경로를 센다."""
    from ai import client as ai_client
    from ai import recorder

    previous_sink = recorder._llm_call_sink
    structured, json_mode = ai_client._request_structured, ai_client._request_json

    def counted(fn, kind):
        def wrapper(*args, **kwargs):
            out = fn(*args, **kwargs)
            stats.add_path(kind)
            return out
        return wrapper

    recorder.set_llm_call_sink(stats.add_row)
    ai_client._request_structured = counted(structured, "structured")
    ai_client._request_json = counted(json_mode, "jsonObject")
    try:
        yield stats
    finally:
        ai_client._request_structured, ai_client._request_json = structured, json_mode
        recorder.set_llm_call_sink(previous_sink)


def _concurrency() -> int:
    from core.config import get_settings

    return max(1, int(get_settings().llm_max_concurrency))


def _run_model_cases(adapter: Adapter, cases: list[Case]) -> list[tuple[Any, str, float]]:
    """문장들을 LLM_MAX_CONCURRENCY 만큼 동시에 보낸다. (출력, ai.mode, 걸린 ms), 원래 순서."""

    def one(case: Case) -> tuple[Any, str, float]:
        started = time.perf_counter()
        out, ai_mode = adapter.run_model(case)
        return out, ai_mode, (time.perf_counter() - started) * 1000

    with ThreadPoolExecutor(max_workers=_concurrency()) as pool:
        return list(pool.map(one, cases))


def evaluate(adapter: Adapter, cases: list[Case], mode: str) -> dict[str, Any]:
    """한 방식(rule|model)으로 모든 문장을 돌려 센다."""
    correct = 0
    fallback_count = 0
    misses = []
    tag_totals = {t: 0 for t in adapter.breakdown}
    tag_correct = {t: 0 for t in adapter.breakdown}
    stats = _ModelStats()
    latencies: list[float] = []
    if mode == "model":
        with _measure(stats):
            outputs = _run_model_cases(adapter, cases)
    else:
        outputs = [(adapter.run_rule(case), "FALLBACK_RULE", 0.0) for case in cases]
    for case, (out, ai_mode, ms) in zip(cases, outputs):
        latencies.append(ms)
        scored = adapter.score(case, out)
        fell_back = mode == "model" and ai_mode != "MODEL"
        ok = scored.correct and not fell_back
        fallback_count += fell_back
        correct += ok
        for tag in adapter.breakdown:
            if tag in case.tags:
                tag_totals[tag] += 1
                tag_correct[tag] += bool(scored.tag_correct.get(tag)) and not fell_back
        if not ok:
            miss = {"id": case.id, "text": case.text, "expected": _expected_view(case), "got": scored.got}
            if fell_back:
                miss["note"] = "모델이 실패해 규칙으로 내려감"
            if case.tags:
                miss["tags"] = sorted(case.tags)
            misses.append(miss)
    result: dict[str, Any] = {
        "correct": correct,
        "ranAt": _now(),
        "breakdown": [{"key": t, "label": adapter.breakdown[t], "total": tag_totals[t], "correct": tag_correct[t]}
                      for t in adapter.breakdown],
        "misses": misses,
    }
    if mode == "model":
        from core.config import get_settings

        result["modelName"] = get_settings().openai_model
        result["fallbackCount"] = fallback_count
        rows = [r for r in stats.rows if r["task"] == adapter.task]
        result["modelAnswered"] = len(cases) - fallback_count
        result["errorCodes"] = dict(sorted(Counter(r["error_code"] or "UNKNOWN" for r in rows if not r["ok"]).items()))
        result["latencyMs"] = _latency(latencies)
        result["outputPath"] = {"structured": stats.paths["structured"], "jsonObject": stats.paths["jsonObject"]}
        result["latencySamples"] = [round(v) for v in latencies]  # 여러 작업을 합친 중앙값·95%용. 수만 담는다
    return result


# ---------------------------------------------------------------- tool_call (Twin 에이전트의 도구 고르기)


def _tool_messages(question: str, lang: str, product_id: str | None) -> list[dict[str, Any]]:
    """twin_agent.run_model 의 첫 요청과 같은 모양(시스템 프롬프트 + 구분 표시 안의 사용자 문장). DB 없이."""
    from types import SimpleNamespace

    from ai import twin_agent
    from ai.guards import wrap_data

    state = SimpleNamespace(lang=lang, product_id=product_id, promotion_id=None)
    return [{"role": "system", "content": twin_agent._system_prompt(state)},
            {"role": "user", "content": wrap_data("사용자 문장", question)}]


def evaluate_tools() -> dict[str, Any]:
    """고정 질문마다 call_with_tools 한 번. 받아들여짐, 도구를 고름, 이름이 정의에 있음, 인자가 JSON."""
    from ai import twin_agent
    from ai.client import ModelUnavailable, call_with_tools
    from core.config import get_settings

    tools = twin_agent.tool_specs()
    names = {t["function"]["name"] for t in tools}

    def one(q: tuple[str, str, str | None]) -> dict[str, Any]:
        question, lang, product_id = q
        started = time.perf_counter()
        try:
            turn = call_with_tools(_tool_messages(question, lang, product_id), tools)
        except ModelUnavailable as exc:
            return {"text": question, "accepted": False, "errorCode": exc.code,
                    "ms": (time.perf_counter() - started) * 1000}
        ms = (time.perf_counter() - started) * 1000
        chosen = [c.name for c in turn.tool_calls]
        args_ok = True
        for c in turn.tool_calls:
            try:
                args_ok = args_ok and isinstance(json.loads(c.arguments or "{}"), dict)
            except json.JSONDecodeError:
                args_ok = False
        return {"text": question, "accepted": True, "errorCode": None, "ms": ms,
                "tools": [n for n in chosen if n in names], "unknownNames": sum(n not in names for n in chosen),
                "choseTool": bool(chosen), "namesValid": bool(chosen) and all(n in names for n in chosen),
                "argsJson": bool(chosen) and args_ok}

    with ThreadPoolExecutor(max_workers=_concurrency()) as pool:
        rows = list(pool.map(one, TOOL_QUESTIONS))
    misses = []
    for r in rows:
        if not r["accepted"]:
            misses.append({"text": r["text"], "note": f"요청 실패({r['errorCode']})"})
        elif not (r["choseTool"] and r["namesValid"] and r["argsJson"]):
            why = ("도구를 고르지 않음" if not r["choseTool"] else
                   "정의에 없는 도구 이름" if not r["namesValid"] else "인자가 JSON이 아님")
            misses.append({"text": r["text"], "note": why, "tools": r["tools"]})
    latencies = [r["ms"] for r in rows]
    return {
        "modelName": get_settings().openai_model,
        "ranAt": _now(),
        "total": len(rows),
        "accepted": sum(r["accepted"] for r in rows),
        "choseTool": sum(bool(r.get("choseTool")) for r in rows),
        "namesValid": sum(bool(r.get("namesValid")) for r in rows),
        "argsJson": sum(bool(r.get("argsJson")) for r in rows),
        "errorCodes": dict(sorted(Counter(r["errorCode"] for r in rows if r["errorCode"]).items())),
        "toolsChosen": dict(sorted(Counter(n for r in rows for n in r.get("tools", [])).items())),
        "latencyMs": _latency(latencies),
        "latencySamples": [round(v) for v in latencies],
        "misses": misses,
    }


def model_ready() -> str | None:
    """모델로 돌릴 수 없는 이유. 값은 읽어 비었는지만 보고 출력하지 않는다."""
    if not (os.environ.get("OPENAI_API_KEY") or "").strip():
        return "OPENAI_API_KEY가 없습니다. 키를 넣은 터미널에서 사람이 실행해 주세요."
    if not (os.environ.get("OPENAI_MODEL") or "").strip():
        return "OPENAI_MODEL(모델 이름)이 없습니다."
    return None


def _use_model_mode() -> None:
    os.environ["LLM_MODE"] = "model"
    from core.config import get_settings

    get_settings.cache_clear()


def load_results(path: Path = RESULTS_PATH) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("tasks"), list):
                return data
        except json.JSONDecodeError:
            pass
    return {"schema": 1, "tasks": [], "notMeasured": []}


def save_results(data: dict[str, Any], path: Path = RESULTS_PATH) -> None:
    order = {t: i for i, t in enumerate(TASKS)}
    data["tasks"].sort(key=lambda t: order.get(t["task"], 99))
    data["notMeasured"].sort(key=lambda t: order.get(t["task"], 99))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _entry(data: dict[str, Any], task: str) -> dict[str, Any] | None:
    return next((t for t in data["tasks"] if t["task"] == task), None)


def run(tasks: list[str], mode: str, path: Path = RESULTS_PATH, *, limit: int | None = None,
        tagged: int | None = None) -> int:
    data = load_results(path)
    data.setdefault("notMeasured", [])
    exit_code = 0
    reason = model_ready() if mode in ("model", "both") else None
    if reason:
        print(f"[model] 모델로 돌리지 않습니다: {reason}")
        exit_code = 2
        if mode == "model":
            return exit_code
    all_latencies: list[float] = []
    for task in tasks:
        if task == TOOL_TASK:
            if mode == "rule" or reason:  # 규칙이 없는 작업이라 모델 모드에서만 잰다
                continue
            _use_model_mode()
            result = evaluate_tools()
            data["toolCall"] = {"task": TOOL_TASK, "label": LABELS[TOOL_TASK], "model": result}
            all_latencies += result["latencySamples"]
            print(f"[{task}] model: 받아들여짐 {result['accepted']}/{result['total']}, 도구 고름 {result['choseTool']}, "
                  f"이름 맞음 {result['namesValid']}, 인자 JSON {result['argsJson']}, 오류 {result['errorCodes'] or '없음'}")
            if result["accepted"] == 0:
                exit_code = 3
            continue
        adapter = ADAPTERS[task]
        try:
            cases, files = adapter.load()
            full_total = len(cases)
            cases = pick_even(cases, limit, tagged)
            if mode in ("rule", "both"):
                adapter.run_rule(cases[0])  # 연결이 맞는지 먼저 본다
        except Skip as exc:
            print(f"[{task}] 건너뜀: {exc}")
            data["notMeasured"] = [n for n in data["notMeasured"] if n["task"] != task]
            data["notMeasured"].append({"task": task, "label": LABELS[task], "reason": str(exc)})
            continue
        data["notMeasured"] = [n for n in data["notMeasured"] if n["task"] != task]
        sha = _sha(files)
        entry = _entry(data, task)
        if entry is None or entry.get("dataSha256") != sha:
            if entry is not None:
                print(f"[{task}] 평가 자료가 바뀌어 이전 결과를 지웁니다")
                data["tasks"].remove(entry)
            entry = {"task": task, "label": LABELS[task], "rule": None, "model": None}
            data["tasks"].append(entry)
        reviewed = sum(c.reviewed for c in cases)
        entry.update({
            "label": LABELS[task],
            "dataFiles": sorted(p.relative_to(ROOT).as_posix() for p in files),
            "dataSha256": sha,
            "total": len(cases),
            "reviewedCount": reviewed,
            "labelsReviewed": reviewed == len(cases),
        })
        if len(cases) < full_total:
            entry["sampled"] = {"limit": limit, "tagged": tagged, "of": full_total}
        if mode in ("rule", "both"):
            entry["rule"] = evaluate(adapter, cases, "rule")
            _print(task, "rule", entry["rule"], len(cases))
        if mode in ("model", "both") and not reason:
            _use_model_mode()
            result = evaluate(adapter, cases, "model")
            all_latencies += result["latencySamples"]
            if result["fallbackCount"] >= len(cases):
                print(f"[{task}] 모든 문장이 규칙으로 내려가 모델 값을 쓰지 않습니다(키, 모델 이름, 네트워크를 확인)"
                      f": {result['errorCodes']}")
                exit_code = 3
                entry["modelFailure"] = {k: result[k] for k in ("modelName", "ranAt", "fallbackCount", "errorCodes",
                                                                "latencyMs", "breakdown")}
            else:
                entry["model"] = result
                entry.pop("modelFailure", None)
                _print(task, "model", result, len(cases))
        if entry.get("rule") is None and path == RESULTS_PATH:  # 비교용 파일(--out)은 모델 값만 둔다
            print(f"[{task}] 규칙 결과가 없습니다. 먼저 --mode rule로 돌려 주세요")
    if all_latencies:
        from core.config import get_settings

        data["modelRun"] = {"modelName": get_settings().openai_model, "ranAt": _now(), "latencyMs": _latency(all_latencies)}
    save_results(data, path)
    shown = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
    print(f"결과 파일: {shown}")
    return exit_code


def _print(task: str, mode: str, result: dict[str, Any], total: int) -> None:
    line = f"[{task}] {mode}: {result['correct']}/{total} 맞음"
    for b in result["breakdown"]:
        line += f", {b['label']} {b['correct']}/{b['total']}"
    if mode == "model":
        line += f", 규칙으로 내려감 {result['fallbackCount']}건, 모델 {result.get('modelName')}"
    print(line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.run", description="평가 자료를 규칙과 모델에 돌린다")
    parser.add_argument("--task", required=True, choices=[*TASKS, TOOL_TASK, "all"])
    parser.add_argument("--mode", default="rule", choices=["rule", "model", "both"])
    parser.add_argument("--out", type=Path, default=None, help="결과 파일(없으면 app/eval_results/latest.json)")
    parser.add_argument("--limit", type=int, default=None, help="작업마다 고르게 N건만(--out 과 함께)")
    parser.add_argument("--tagged", type=int, default=None, help="--limit 가운데 함정·조건 문장 수")
    args = parser.parse_args(argv)
    if (args.limit is not None or args.tagged is not None) and args.out is None:
        parser.error("--limit, --tagged 는 --out 과 함께만 씁니다(커밋하는 latest.json 을 일부 결과로 덮지 않게)")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit 은 1 이상이어야 합니다")
    tasks = [*TASKS, TOOL_TASK] if args.task == "all" else [args.task]
    path = args.out.resolve() if args.out else RESULTS_PATH
    return run(tasks, args.mode, path, limit=args.limit, tagged=args.tagged)


if __name__ == "__main__":
    raise SystemExit(main())
