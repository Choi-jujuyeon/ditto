"""M6 평가 실행기(eval/run.py). 실제 모델은 부르지 않는다. DB를 쓰지 않는다.

- 규칙 모드가 키 없이 돌고 결과 구조가 맞다.
- classify_signal 규칙 기준선은 100%가 아니다(함정 문장을 틀린다).
- 모델 모드는 키와 모델 이름이 없으면 돌지 않는다. 규칙으로 내려간 문장은 모델이 맞힌 것으로 세지 않는다.
"""

import json
import sys
from pathlib import Path

import pytest

from ai_fakes import FAKE_MODEL, FakeClient, Raises, llm, timeout_error  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval import run as eval_run  # noqa: E402

DATA = ROOT / "eval" / "data"


def _rows(name):
    return [json.loads(line) for line in (DATA / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def _entry(data, task):
    return next(t for t in data["tasks"] if t["task"] == task)


def test_eval_data_meets_the_minimums():
    signals = _rows("signals.jsonl")
    assert len(signals) >= 40
    langs = [s["lang"] for s in signals]
    assert langs.count("ko") == langs.count("en")
    assert sum(1 for s in signals if s["trap"]) >= 12
    criteria = _rows("criteria.jsonl")
    assert len(criteria) >= 24
    assert sum(1 for c in criteria if any(e.get("condition") for e in c["expected"])) >= 10
    for row in signals + criteria:
        assert set(row) >= {"text", "lang", "expected", "reviewed"}
        assert row["reviewed"] is False  # 정답은 초안. 사람이 확인한 줄만 true 로 바꾼다
    offers = sorted((DATA / "offers").glob("*.json"))
    assert len(offers) >= 6
    for path in offers:
        meta = json.loads(path.read_text(encoding="utf-8"))
        assert meta["reviewed"] is False and meta["expected"]
        # 만든 안내문은 가상의 유통사. sokoglam.txt 는 M5 가 시드의 실제 인용으로 만든 것이다
        assert meta["fictional"] is (path.stem != "sokoglam")
        assert path.with_suffix(".txt").is_file()


def test_rule_mode_runs_without_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    out = tmp_path / "latest.json"
    assert eval_run.run(["classify_signal", "extract_criteria"], "rule", path=out) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    for task in ("classify_signal", "extract_criteria"):
        e = _entry(data, task)
        assert e["model"] is None
        assert e["labelsReviewed"] is False and e["reviewedCount"] == 0
        assert e["total"] >= 24 and len(e["dataSha256"]) == 64
        rule = e["rule"]
        assert 0 < rule["correct"] < e["total"]
        assert rule["ranAt"]
        assert len(rule["misses"]) == e["total"] - rule["correct"]
        for m in rule["misses"]:
            assert set(m) >= {"text", "expected", "got"}

    cls = _entry(data, "classify_signal")
    trap = next(b for b in cls["rule"]["breakdown"] if b["key"] == "trap")
    assert trap["total"] >= 12 and trap["correct"] < trap["total"]  # 함정 문장을 틀린다
    misses = {m["text"]: m for m in cls["rule"]["misses"]}
    assert misses["가격은 괜찮은데 안 맞을까 봐요"]["got"] == "PRICE"
    assert misses["가격은 괜찮은데 안 맞을까 봐요"]["expected"] == "FIT_ANXIETY"

    crit = _entry(data, "extract_criteria")
    cond = next(b for b in crit["rule"]["breakdown"] if b["key"] == "condition")
    assert cond["total"] >= 10 and cond["correct"] == 0  # 규칙은 조건을 적지 않는다


def test_competitor_offer_is_skipped_or_measured(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    out = tmp_path / "latest.json"
    assert eval_run.run(["extract_competitor_offer"], "rule", path=out) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    skipped = [n for n in data["notMeasured"] if n["task"] == "extract_competitor_offer"]
    measured = [t for t in data["tasks"] if t["task"] == "extract_competitor_offer"]
    assert len(skipped) + len(measured) == 1  # M5 병합 전이면 건너뛰고 이유를 남긴다
    if skipped:
        assert skipped[0]["reason"]
    else:
        e = measured[0]
        assert e["total"] >= 6 and e["model"] is None
        assert "eval/data/offers/sokoglam.txt" in e["dataFiles"]
        assert len(e["rule"]["misses"]) == e["total"] - e["rule"]["correct"]


def test_model_mode_needs_key_and_model_name(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_MODEL", "some-model")
    out = tmp_path / "latest.json"
    assert eval_run.run(["classify_signal"], "model", path=out) == 2
    assert not out.exists()
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    assert "OPENAI_MODEL" in (eval_run.model_ready() or "")


def test_model_mode_counts_model_answers(tmp_path, monkeypatch, llm):
    answer = '{"category": "FIT_ANXIETY", "confidence": 0.9, "competitorName": null, "compareBasis": null}'
    fake = FakeClient(default=answer)
    llm("mock", client=fake)  # 실행기가 model 로 바꾼다. 끝나면 monkeypatch 가 되돌린다
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")  # 주입한 가짜 클라이언트를 쓴다. 밖으로 나가지 않는다
    out = tmp_path / "latest.json"
    assert eval_run.run(["classify_signal"], "both", path=out) == 0
    e = _entry(json.loads(out.read_text(encoding="utf-8")), "classify_signal")
    want = sum(1 for s in _rows("signals.jsonl") if s["expected"] == "FIT_ANXIETY")
    assert e["model"]["correct"] == want
    assert e["model"]["fallbackCount"] == 0 and e["model"]["modelName"] == FAKE_MODEL
    assert len(fake.calls) == e["total"]
    assert e["rule"]["correct"] < e["total"]

    # 같은 자료로 규칙만 다시 돌려도 모델 값은 남는다
    assert eval_run.run(["classify_signal"], "rule", path=out) == 0
    assert _entry(json.loads(out.read_text(encoding="utf-8")), "classify_signal")["model"]["correct"] == want


def test_model_failures_are_not_counted_as_model(tmp_path, monkeypatch, llm):
    llm("mock", client=Raises(timeout_error()))
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    out = tmp_path / "latest.json"
    assert eval_run.run(["classify_signal"], "both", path=out) == 3
    e = _entry(json.loads(out.read_text(encoding="utf-8")), "classify_signal")
    assert e["model"] is None and e["rule"]["correct"] > 0


def test_committed_results_have_rule_values_only():
    data = json.loads((ROOT / "app" / "eval_results" / "latest.json").read_text(encoding="utf-8"))
    tasks = {t["task"]: t for t in data["tasks"]}
    assert {"classify_signal", "extract_criteria"} <= set(tasks)
    for t in tasks.values():
        assert 0 <= t["rule"]["correct"] <= t["total"]
        assert t["labelsReviewed"] == (t["reviewedCount"] == t["total"])
        assert t["model"] is None or t["model"]["modelName"]


# ---------------------------------------------------------------- 모델 비교용 옵션 (tools/bench-models.mjs)


def test_limit_picks_evenly_with_tags_and_langs():
    cases, _ = eval_run.ADAPTERS["classify_signal"].load()
    picked = eval_run.pick_even(cases, 12)
    assert len(picked) == 12
    assert sum(1 for c in picked if c.tags) == round(12 * sum(1 for c in cases if c.tags) / len(cases))  # 비율대로
    assert {c.lang for c in picked} == {"ko", "en"}
    ids = {c.id for c in picked}
    assert [c.id for c in picked] == [c.id for c in cases if c.id in ids]  # 원래 순서
    assert [c.id for c in picked] != [c.id for c in cases[:12]]  # 앞에서부터가 아니다
    crit, _ = eval_run.ADAPTERS["extract_criteria"].load()
    six = eval_run.pick_even(crit, 12, tagged=6)
    assert len(six) == 12 and sum(1 for c in six if "condition" in c.tags) == 6
    assert eval_run.pick_even(cases, 999) == cases


def test_limit_needs_out(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        eval_run.main(["--task", "classify_signal", "--limit", "3"])
    out = tmp_path / "rule.json"
    assert eval_run.main(["--task", "all", "--limit", "5", "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert _entry(data, "classify_signal")["total"] == 5
    assert _entry(data, "classify_signal")["sampled"]["of"] >= 40
    assert "toolCall" not in data and "modelRun" not in data  # 규칙 모드는 도구 호출을 재지 않는다


def test_model_mode_counts_codes_latency_and_runs_concurrently(tmp_path, monkeypatch, llm):
    from ai_fakes import Sleep

    answer = '{"category": "FIT_ANXIETY", "confidence": 0.9, "competitorName": null, "compareBasis": null}'
    fake = FakeClient([timeout_error(), timeout_error()], default=Sleep(0.05, answer))
    llm("mock", client=fake, concurrency=4)
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    out = tmp_path / "bench.json"
    assert eval_run.run(["classify_signal"], "model", out, limit=10, tagged=4) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    m = _entry(data, "classify_signal")["model"]
    assert m["fallbackCount"] == 2 and m["modelAnswered"] == 8
    assert m["errorCodes"] == {"TIMEOUT": 2}
    assert m["outputPath"] == {"structured": 8, "jsonObject": 0}
    assert m["latencyMs"]["count"] == 10 and m["latencyMs"]["p50"] <= m["latencyMs"]["p95"]
    assert data["modelRun"]["latencyMs"]["count"] == 10
    assert 1 < fake.completions.max_active <= 4  # LLM_MAX_CONCURRENCY 만큼 동시에
    text = out.read_text(encoding="utf-8")
    assert "not-a-real-key" not in text and "Authorization" not in text


def test_all_fallback_keeps_failure_reason(tmp_path, monkeypatch, llm):
    llm("mock", client=Raises(timeout_error()))
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    out = tmp_path / "bench.json"
    assert eval_run.run(["classify_signal"], "model", out, limit=4) == 3
    e = _entry(json.loads(out.read_text(encoding="utf-8")), "classify_signal")
    assert e["model"] is None
    assert e["modelFailure"]["errorCodes"] == {"TIMEOUT": 4} and e["modelFailure"]["fallbackCount"] == 4


def test_json_mode_path_is_counted(tmp_path, monkeypatch, llm):
    from ai_fakes import status_error

    answer = '{"category": "PRICE", "confidence": 0.9, "competitorName": null, "compareBasis": null}'
    fake = FakeClient([status_error(400, param="response_format")], default=answer)
    llm("mock", client=fake, concurrency=1)
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    out = tmp_path / "bench.json"
    assert eval_run.run(["classify_signal"], "model", out, limit=3) == 0
    m = _entry(json.loads(out.read_text(encoding="utf-8")), "classify_signal")["model"]
    assert m["outputPath"] == {"structured": 0, "jsonObject": 3} and m["fallbackCount"] == 0


class _ToolFake:
    """질문마다 정해 둔 도구 호출을 돌려주는 가짜 create. 받은 tools 와 messages 를 남긴다."""

    def __init__(self):
        from types import SimpleNamespace as NS

        self.requests = []

        def call(name, args):
            return NS(id="call_1", type="function", function=NS(name=name, arguments=args))

        def create(*, model, messages, tools=None, **kwargs):
            self.requests.append({"messages": messages, "tools": tools, **kwargs})
            text = messages[-1]["content"]
            if "덧발라도" in text:
                calls = [call("get_product", '{"product_id": "prod_us_wb50"}')]
            elif "향이 없는" in text:
                calls = []
            elif "무료 배송" in text:
                calls = [call("made_up_tool", "{}")]
            else:
                calls = [call("check_label", "not json")]
            msg = NS(content=None if calls else "답", tool_calls=calls, refusal=None)
            return NS(choices=[NS(message=msg, finish_reason="tool_calls" if calls else "stop")])

        self.chat = NS(completions=NS(create=create, parse=None))


def test_tool_call_task_uses_twin_tools_without_db(tmp_path, monkeypatch, llm):
    from ai import twin_agent

    fake = _ToolFake()
    llm("mock", client=fake)
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    out = tmp_path / "bench.json"
    assert eval_run.run(["tool_call"], "model", out) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    t = data["toolCall"]["model"]
    assert (t["total"], t["accepted"], t["choseTool"], t["namesValid"], t["argsJson"]) == (4, 4, 3, 2, 2)
    assert t["toolsChosen"] == {"check_label": 1, "get_product": 1}
    assert {m["note"] for m in t["misses"]} == {"도구를 고르지 않음", "정의에 없는 도구 이름", "인자가 JSON이 아님"}
    assert "tool_call" not in {x["task"] for x in data["tasks"]}  # 품질 화면의 tasks 에는 넣지 않는다
    assert len(fake.requests) == 4
    req = fake.requests[0]
    assert [x["function"]["name"] for x in req["tools"]] == list(twin_agent.TOOL_ARGS)
    assert req["messages"][0]["role"] == "system" and req["tool_choice"] == "auto"
    assert "made_up_tool" not in out.read_text(encoding="utf-8")  # 정의에 없는 이름은 수로만 남긴다
