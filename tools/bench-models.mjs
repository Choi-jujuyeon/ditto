#!/usr/bin/env node
// 여러 모델을 같은 평가 자료로 앱의 호출 경로(ai.client.run_task, call_with_tools) 그대로 돌려 비교한다.
// Node 22, 외부 패키지 없음. 실제 키는 사람이 이 셸에 넣는다. 이 도구는 키를 화면·파일·인자에 쓰지 않는다.
//
//   $env:BENCH_API_KEY = "<키>"                       # (PowerShell) 또는 export BENCH_API_KEY=...
//   node tools/bench-models.mjs --probe               # 후보마다 가장 작은 호출 한 번(주소·모델 ID 거르기)
//   node tools/bench-models.mjs --round screen        # 작업마다 12건(함정·조건 6건) + 도구 호출 4건
//   node tools/bench-models.mjs --round full --only gpt-5.4,claude-haiku-5-5 --parallel 2
//   node tools/bench-models.mjs --list                # 제공사별 모델 목록(게이트웨이가 500이면 그대로 보여 준다)
//
// 옵션: --candidates <파일>(기본 eval/bench/candidates.json) --project <compose 이름>(기본 tt-bench)
//       --rebuild(이미지 다시 만들기) --child-timeout-min <분>(기본 30)
//
// 후보마다 `docker compose -p tt-bench run --rm --no-deps ... api python -m eval.run --task all --mode model --out ...`.
// 키는 자식 환경의 OPENAI_API_KEY 로만 넘기고 명령줄에는 `-e OPENAI_API_KEY`(이름만)를 쓴다.
// 후보에 keyHeader 가 있으면 `-e OPENAI_KEY_HEADER=<이름>`도 넘긴다(Anthropic 호환 경로는 x-api-key 가 필요).
// via 가 "direct"가 아닌 후보(Google)는 돌리지 않고 표에 "앱의 호출 경로로 부를 수 없음"으로 남긴다.
// 결과: .bench/<round>/<label>.json, logs/<label>.log, summary.md, summary.json. 순위 점수는 만들지 않는다.

import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const BENCH_DIR = path.join(ROOT, ".bench");

// ---------------------------------------------------------------- 인자

function parseArgv(argv) {
  const o = { parallel: 4, project: "tt-bench", candidates: path.join(ROOT, "eval/bench/candidates.json"),
              childTimeoutMin: 30 };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => {
      const v = argv[++i];
      if (v === undefined) die(`${a} 다음에 값이 필요합니다`);
      return v;
    };
    if (a === "--list") o.list = true;
    else if (a === "--probe") o.probe = true;
    else if (a === "--round") o.round = next();
    else if (a === "--only") o.only = next().split(",").map((s) => s.trim()).filter(Boolean);
    else if (a === "--parallel") o.parallel = Math.max(1, parseInt(next(), 10) || 1);
    else if (a === "--candidates") o.candidates = path.resolve(next());
    else if (a === "--project") o.project = next();
    else if (a === "--rebuild") o.rebuild = true;
    else if (a === "--child-timeout-min") o.childTimeoutMin = Math.max(1, Number(next()) || 30);
    else if (a === "-h" || a === "--help") o.help = true;
    else die(`모르는 옵션: ${a}`);
  }
  if (o.round && !["screen", "full"].includes(o.round)) die("--round 는 screen 또는 full 입니다");
  return o;
}

function die(msg) {
  console.error(msg);
  process.exit(2);
}

// ---------------------------------------------------------------- 키(값은 어디에도 쓰지 않는다)

function benchKey() {
  const key = (process.env.BENCH_API_KEY || "").trim();
  if (!key) die("BENCH_API_KEY 가 없습니다. 키를 넣은 셸에서 실행해 주세요(값은 출력하지 않습니다).");
  return key;
}

const secrets = new Set();
function scrub(text) {
  let out = String(text);
  for (const s of secrets) if (s && s.length >= 4) out = out.split(s).join("***");
  return out;
}

// ---------------------------------------------------------------- 후보

function loadCandidates(file) {
  let raw;
  try {
    raw = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (e) {
    die(`후보 파일을 읽지 못했습니다: ${path.relative(ROOT, file)} (${e.message})`);
  }
  const providers = Array.isArray(raw) ? {} : raw.providers || {};
  const list = Array.isArray(raw) ? raw : raw.candidates || [];
  const seen = new Set();
  return {
    providers,
    candidates: list.map((c) => {
      const p = providers[c.provider] || {};
      const label = String(c.label || c.model);
      if (seen.has(label)) die(`후보 label 이 겹칩니다: ${label}`);
      seen.add(label);
      return {
        label, provider: c.provider, model: c.model, credits: c.credits ?? null,
        via: c.via || p.via || "direct",
        baseUrl: c.baseUrl || p.baseUrl || null,
        keyHeader: c.keyHeader ?? p.keyHeader ?? null,
        appPath: c.appPath || p.appPath || "",
        file: label.replace(/[^A-Za-z0-9._-]/g, "_"),
      };
    }),
  };
}

// ---------------------------------------------------------------- --list

const LIST_HEADERS = {
  openai: (k) => ({ authorization: `Bearer ${k}` }),
  anthropic: (k) => ({ "x-api-key": k, "anthropic-version": "2023-06-01" }),
  google: (k) => ({ "x-goog-api-key": k }), // 키를 주소의 쿼리에 넣지 않는다
};

async function listModels(providers, candidates, key) {
  for (const [name, p] of Object.entries(providers)) {
    if (!p.modelsUrl || !LIST_HEADERS[name]) continue;
    console.log(`\n## ${name}`);
    const ids = [];
    let url = p.modelsUrl;
    try {
      for (let page = 0; url && page < 20; page++) {
        const res = await fetch(url, { headers: LIST_HEADERS[name](key), signal: AbortSignal.timeout(30000) });
        const text = await res.text();
        if (!res.ok) {
          console.log(`실패: HTTP ${res.status} ${scrub(text.slice(0, 200))}`);
          ids.length = 0;
          url = null;
          break;
        }
        const data = JSON.parse(text);
        if (Array.isArray(data.data)) ids.push(...data.data.map((m) => m.id));
        if (Array.isArray(data.models)) ids.push(...data.models.map((m) => String(m.name).replace(/^models\//, "")));
        const u = new URL(p.modelsUrl);
        if (data.has_more && data.last_id) u.searchParams.set("after_id", data.last_id);
        else if (data.nextPageToken) u.searchParams.set("pageToken", data.nextPageToken);
        else break;
        url = u.toString();
      }
    } catch (e) {
      console.log(`실패: ${e.name}`);
      continue;
    }
    if (!ids.length) continue;
    for (const id of ids.sort()) console.log(id);
    const missing = candidates.filter((c) => c.provider === name && !ids.includes(c.model)).map((c) => c.model);
    console.log(missing.length ? `후보 중 목록에 없는 모델: ${missing.join(", ")}` : "후보 모델이 모두 목록에 있습니다");
  }
}

// ---------------------------------------------------------------- Docker

function run(cmd, args, { env = process.env, timeoutMs = 0, onLine } = {}) {
  return new Promise((resolve) => {
    const child = spawn(cmd, args, { cwd: ROOT, env, shell: false, windowsHide: true });
    let out = "";
    let timer = null;
    let timedOut = false;
    if (timeoutMs) timer = setTimeout(() => { timedOut = true; child.kill(); }, timeoutMs);
    const take = (d) => {
      const s = scrub(d.toString());
      out += s;
      if (onLine) for (const line of s.split(/\r?\n/)) if (line.trim()) onLine(line);
    };
    child.stdout.on("data", take);
    child.stderr.on("data", take);
    child.on("error", (e) => { out += `\n${e.message}`; });
    child.on("close", (code) => {
      if (timer) clearTimeout(timer);
      resolve({ code: timedOut ? -1 : code, out, timedOut });
    });
  });
}

async function ensureImage(project, rebuild) {
  const image = `${project}-api`;
  const has = await run("docker", ["image", "inspect", image]);
  if (has.code === 0 && !rebuild) return;
  console.log(`이미지 ${image} 를 만듭니다(처음 한 번)`);
  const built = await run("docker", ["compose", "-p", project, "build", "api"]);
  if (built.code !== 0) die(`이미지를 만들지 못했습니다:\n${built.out.slice(-1500)}`);
}

/** 후보 하나를 컨테이너에서 eval.run 으로 돌린다. 결과 파일을 읽어 돌려준다. */
async function runCandidate(c, { opts, key, outDir, evalArgs }) {
  const outFile = path.join(outDir, `${c.file}.json`);
  const logFile = path.join(outDir, "logs", `${c.file}.log`);
  fs.rmSync(outFile, { force: true });
  if (c.via !== "direct") return { error: "앱의 호출 경로로 부를 수 없음", notRun: true };
  if (!c.baseUrl || !c.model) return { error: "baseUrl 또는 model 이 비었습니다", notRun: true };
  const rel = path.relative(ROOT, outFile).split(path.sep).join("/");
  const args = ["compose", "-p", opts.project, "run", "--rm", "--no-deps",
    "-e", "LLM_MODE=model", "-e", "OPENAI_API_KEY", "-e", `OPENAI_BASE_URL=${c.baseUrl}`, "-e", `OPENAI_MODEL=${c.model}`,
    "-e", "LLM_TIMEOUT_SECONDS=60", "-e", "LLM_MAX_CONCURRENCY=6"];
  if (c.keyHeader) args.push("-e", `OPENAI_KEY_HEADER=${c.keyHeader}`);
  args.push("api", "python", "-m", "eval.run", ...evalArgs, "--mode", "model", "--out", `/repo/${rel}`);
  const env = { ...process.env, OPENAI_API_KEY: key }; // 값은 환경으로만. 명령줄에는 이름만 있다
  delete env.BENCH_API_KEY;
  const started = Date.now();
  const r = await run("docker", args, { env, timeoutMs: opts.childTimeoutMin * 60000 });
  fs.mkdirSync(path.dirname(logFile), { recursive: true });
  fs.writeFileSync(logFile, scrub(r.out));
  const seconds = Math.round((Date.now() - started) / 1000);
  let data = null;
  try {
    data = JSON.parse(fs.readFileSync(outFile, "utf8"));
  } catch { /* 결과 없음 */ }
  if (!data) {
    const last = r.out.trim().split(/\r?\n/).filter((l) => !/Container .* (Creat|Start|Remov)/.test(l)).slice(-3).join(" / ");
    return { error: r.timedOut ? `시간 초과(${opts.childTimeoutMin}분)` : `결과 파일 없음(종료 코드 ${r.code}): ${last.slice(0, 300)}`, seconds };
  }
  return { data, exitCode: r.code, seconds };
}

async function pool(items, n, fn) {
  const results = new Array(items.length);
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(n, items.length) }, async () => {
    while (next < items.length) {
      const i = next++;
      results[i] = await fn(items[i], i);
    }
  }));
  return results;
}

// ---------------------------------------------------------------- 요약

const task = (d, name) => (d?.tasks || []).find((t) => t.task === name);
const frac = (a, b) => (b ? `${a}/${b}` : "-");

function taskCell(t, tag) {
  if (!t) return { all: "-", tag: "-" };
  const m = t.model || null;
  const f = t.modelFailure || null;
  if (!m && !f) return { all: "-", tag: "-" };
  const correct = m ? m.correct : 0;
  const b = (m || f).breakdown?.find((x) => x.key === tag);
  const tagTotal = b ? b.total : (t.rule?.breakdown || []).find((x) => x.key === tag)?.total;
  return {
    all: frac(correct, t.total) + (m ? "" : " (모두 규칙)"),
    tag: tag ? frac(m && b ? b.correct : 0, tagTotal ?? 0) : "-",
    answered: m ? m.modelAnswered ?? t.total - m.fallbackCount : 0,
    total: t.total,
    codes: (m || f).errorCodes || {},
    paths: m?.outputPath || { structured: 0, jsonObject: 0 },
  };
}

function summarize(c, r) {
  const row = { label: c.label, provider: c.provider, model: c.model, credits: c.credits, appPath: c.appPath,
                seconds: r.seconds ?? null, error: r.error || null, notRun: Boolean(r.notRun) };
  if (r.error) return row;
  const d = r.data;
  const cls = taskCell(task(d, "classify_signal"), "trap");
  const crit = taskCell(task(d, "extract_criteria"), "condition");
  const offer = taskCell(task(d, "extract_competitor_offer"), null);
  const tool = d.toolCall?.model;
  const codes = {};
  let answered = 0;
  let total = 0;
  const paths = { structured: 0, jsonObject: 0 };
  for (const t of [cls, crit, offer]) {
    if (t.total === undefined) continue;
    answered += t.answered;
    total += t.total;
    for (const [k, v] of Object.entries(t.codes)) codes[k] = (codes[k] || 0) + v;
    paths.structured += t.paths.structured;
    paths.jsonObject += t.paths.jsonObject;
  }
  if (tool) for (const [k, v] of Object.entries(tool.errorCodes || {})) codes[`tool:${k}`] = (codes[`tool:${k}`] || 0) + v;
  const lat = d.modelRun?.latencyMs || {};
  Object.assign(row, {
    classify: { all: cls.all, trap: cls.tag },
    criteria: { all: crit.all, condition: crit.tag },
    offer: offer.all,
    tool: tool ? { accepted: frac(tool.accepted, tool.total), choseTool: frac(tool.choseTool, tool.total),
                   namesValid: tool.namesValid, argsJson: tool.argsJson } : null,
    modelAnswered: total ? { answered, total, pct: Math.round((answered / total) * 100) } : null,
    errorCodes: codes,
    outputPath: paths,
    latencyMs: { p50: lat.p50 ?? null, p95: lat.p95 ?? null, mean: lat.mean ?? null },
  });
  return row;
}

function markdown(round, rows, meta) {
  const head = ["모델", "제공사", "크레딧", "앱의 경로로 바로", "분류(전체)", "분류(함정)", "기준(전체)", "기준(조건)",
    "경쟁 조건", "도구 받아들여짐", "도구 고름", "모델이 답한 비율", "오류 코드", "받은 방식(구조화/JSON)",
    "호출 ms 중앙값", "호출 ms 95%", "비고"];
  const lines = [
    `# 모델 비교 (${round})`, "",
    `- 실행: ${meta.ranAt}, 후보 ${rows.length}개, 평가 인자 \`${meta.evalArgs.join(" ")}\``,
    "- 값만 적는다. 순위 점수는 만들지 않는다. 정답은 사람이 확인하기 전의 초안 정답(reviewed=false)이다.",
    "- 규칙으로 내려간 문장은 모델이 틀린 것으로 센다. 오류 코드의 `tool:`은 도구 호출 질문의 실패다.", "",
    `| ${head.join(" | ")} |`, `| ${head.map(() => "---").join(" | ")} |`,
  ];
  const esc = (s) => String(s ?? "-").replace(/\|/g, "\\|").replace(/\r?\n/g, " ");
  for (const r of rows) {
    if (r.error) {
      const note = r.notRun ? `돌리지 않음: ${r.error}` : `실패: ${r.error}`;
      lines.push(`| ${[r.label, r.provider, r.credits, r.appPath, ...Array(12).fill("-"), note].map(esc).join(" | ")} |`);
      continue;
    }
    const codes = Object.entries(r.errorCodes).map(([k, v]) => `${k} ${v}`).join(", ") || "없음";
    lines.push(`| ${[
      r.label, r.provider, r.credits, r.appPath, r.classify.all, r.classify.trap, r.criteria.all, r.criteria.condition,
      r.offer, r.tool?.accepted ?? "-", r.tool?.choseTool ?? "-",
      r.modelAnswered ? `${r.modelAnswered.pct}% (${r.modelAnswered.answered}/${r.modelAnswered.total})` : "-",
      codes, `${r.outputPath.structured}/${r.outputPath.jsonObject}`, r.latencyMs.p50 ?? "-", r.latencyMs.p95 ?? "-",
      [r.modelAnswered && r.modelAnswered.answered === 0 ? "모델이 한 번도 답하지 않음" : "",
       r.seconds != null ? `${r.seconds}초` : ""].filter(Boolean).join(", "),
    ].map(esc).join(" | ")} |`);
  }
  return lines.join("\n") + "\n";
}

// ---------------------------------------------------------------- 실행

async function bench(opts, all) {
  const key = benchKey();
  secrets.add(key);
  const picked = opts.only ? all.candidates.filter((c) => opts.only.includes(c.label)) : all.candidates;
  if (opts.only) {
    const unknown = opts.only.filter((l) => !all.candidates.some((c) => c.label === l));
    if (unknown.length) die(`후보에 없는 label: ${unknown.join(", ")}`);
  }
  if (!picked.length) die("돌릴 후보가 없습니다");
  const round = opts.probe ? "probe" : opts.round;
  const evalArgs = opts.probe ? ["--task", "classify_signal", "--limit", "1", "--tagged", "0"]
    : opts.round === "screen" ? ["--task", "all", "--limit", "12", "--tagged", "6"] : ["--task", "all"];
  const outDir = path.join(BENCH_DIR, round);
  fs.mkdirSync(path.join(outDir, "logs"), { recursive: true });
  if (picked.some((c) => c.via === "direct")) await ensureImage(opts.project, opts.rebuild);
  console.log(`${round}: 후보 ${picked.length}개, 동시에 ${opts.parallel}개, 평가 인자 ${evalArgs.join(" ")}`);
  const results = await pool(picked, opts.parallel, async (c) => {
    const r = await runCandidate(c, { opts, key, outDir, evalArgs });
    const row = summarize(c, r);
    const brief = row.error ? `${row.notRun ? "돌리지 않음" : "실패"}: ${row.error}`
      : `분류 ${row.classify.all}, 기준 ${row.criteria.all}, 경쟁 ${row.offer}, 도구 ${row.tool?.accepted ?? "-"}`
        + `, 오류 ${JSON.stringify(row.errorCodes)}`;
    console.log(`[${c.label}] ${brief}`);
    return row;
  });
  const meta = { round, ranAt: new Date().toISOString(), evalArgs };
  fs.writeFileSync(path.join(outDir, "summary.json"), JSON.stringify({ ...meta, rows: results }, null, 2) + "\n");
  fs.writeFileSync(path.join(outDir, "summary.md"), markdown(round, results, meta));
  console.log(`요약: ${path.relative(ROOT, path.join(outDir, "summary.md"))}`);
}

async function main() {
  const opts = parseArgv(process.argv.slice(2));
  if (opts.help || (!opts.list && !opts.probe && !opts.round)) {
    console.log(fs.readFileSync(fileURLToPath(import.meta.url), "utf8").split("\n").slice(1, 18)
      .map((l) => l.replace(/^\/\/ ?/, "")).join("\n"));
    return;
  }
  const all = loadCandidates(opts.candidates);
  if (opts.list) {
    const key = benchKey();
    secrets.add(key);
    await listModels(all.providers, all.candidates, key);
    return;
  }
  await bench(opts, all);
}

main().catch((e) => {
  console.error(scrub(e?.stack || e));
  process.exit(1);
});
