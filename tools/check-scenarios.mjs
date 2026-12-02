#!/usr/bin/env node
// 점검 호출을 한 번에 돌린다. 기준: docs/09-테스트-수용기준.md 4절, docs/12 6절.
//
//   node tools/check-scenarios.mjs http://localhost:8080
//   node tools/check-scenarios.mjs http://hack2026-team22.pre-skala.com hackathon/scenarios.yaml
//
// hackathon/scenarios.yaml 을 읽어 위에서부터 호출하고 기대한 상태 코드(expect_status), 글자(expect_contains),
// JSON 키(expect_json_keys)를 확인한다. 실패한 항목을 한 줄씩 보여 주고, 하나라도 실패하면 1로 끝난다.
// Node 표준 기능만 쓴다. YAML 은 이 파일의 형식(목록 항목의 key: value, [a, b], { k: v })만 읽는다.

import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const TIMEOUT_MS = 30000;

// ---------------------------------------------------------------- 간단한 YAML 해석

function parseScalar(raw) {
  const s = raw.trim();
  if (s === "") return "";
  if ((s.startsWith('"') && s.endsWith('"')) || (s.startsWith("'") && s.endsWith("'"))) {
    return s.startsWith('"') ? JSON.parse(s) : s.slice(1, -1).replace(/''/g, "'");
  }
  if (s === "true") return true;
  if (s === "false") return false;
  if (s === "null" || s === "~") return null;
  if (/^-?\d+(\.\d+)?$/.test(s)) return Number(s);
  return s;
}

// { a: 1, b: [x, "y"] } 와 [a, b] 를 읽는다. pos 부터 읽고 [값, 다음 위치] 를 돌려준다
function parseFlow(text, pos) {
  const skip = () => {
    while (pos < text.length && /\s/.test(text[pos])) pos++;
  };
  skip();
  const ch = text[pos];
  if (ch === "[") {
    pos++;
    const out = [];
    skip();
    if (text[pos] === "]") return [out, pos + 1];
    for (;;) {
      const [value, next] = parseFlow(text, pos);
      out.push(value);
      pos = next;
      skip();
      if (text[pos] === ",") {
        pos++;
        continue;
      }
      if (text[pos] === "]") return [out, pos + 1];
      throw new Error(`목록이 닫히지 않았습니다: ${text}`);
    }
  }
  if (ch === "{") {
    pos++;
    const out = {};
    skip();
    if (text[pos] === "}") return [out, pos + 1];
    for (;;) {
      skip();
      let key;
      if (text[pos] === '"' || text[pos] === "'") {
        const [k, next] = readQuoted(text, pos);
        key = k;
        pos = next;
        skip();
      } else {
        const colon = text.indexOf(":", pos);
        if (colon < 0) throw new Error(`키 뒤에 ':'가 없습니다: ${text}`);
        key = text.slice(pos, colon).trim();
        pos = colon;
      }
      if (text[pos] !== ":") throw new Error(`키 뒤에 ':'가 없습니다: ${text}`);
      pos++;
      const [value, next] = parseFlow(text, pos);
      out[key] = value;
      pos = next;
      skip();
      if (text[pos] === ",") {
        pos++;
        continue;
      }
      if (text[pos] === "}") return [out, pos + 1];
      throw new Error(`묶음이 닫히지 않았습니다: ${text}`);
    }
  }
  if (ch === '"' || ch === "'") {
    const [value, next] = readQuoted(text, pos);
    return [value, next];
  }
  let end = pos;
  while (end < text.length && !",]}".includes(text[end])) end++;
  return [parseScalar(text.slice(pos, end)), end];
}

function readQuoted(text, pos) {
  const quote = text[pos];
  let end = pos + 1;
  while (end < text.length) {
    if (text[end] === "\\" && quote === '"') {
      end += 2;
      continue;
    }
    if (text[end] === quote) break;
    end++;
  }
  return [parseScalar(text.slice(pos, end + 1)), end + 1];
}

function stripComment(line) {
  // 따옴표 밖의 " #" 뒤는 주석
  let quote = null;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quote) {
      if (c === quote) quote = null;
    } else if (c === '"' || c === "'") {
      quote = c;
    } else if (c === "#" && (i === 0 || /\s/.test(line[i - 1]))) {
      return line.slice(0, i);
    }
  }
  return line;
}

function parseValue(raw) {
  const s = raw.trim();
  if (s.startsWith("[") || s.startsWith("{")) {
    const [value, end] = parseFlow(s, 0);
    if (s.slice(end).trim()) throw new Error(`해석하지 못한 글이 남았습니다: ${s}`);
    return value;
  }
  return parseScalar(s);
}

export function parseScenarios(text) {
  const items = [];
  let current = null;
  let seenRoot = false;
  text.split(/\r?\n/).forEach((original, index) => {
    const line = stripComment(original).replace(/\s+$/, "");
    if (!line.trim()) return;
    if (/^scenarios:\s*$/.test(line)) {
      seenRoot = true;
      return;
    }
    const item = line.match(/^\s*-\s+([A-Za-z_][\w-]*):\s*(.*)$/);
    const field = line.match(/^\s+([A-Za-z_][\w-]*):\s*(.*)$/);
    if (item) {
      current = {};
      items.push(current);
      current[item[1]] = parseValue(item[2]);
    } else if (field && current) {
      current[field[1]] = parseValue(field[2]);
    } else {
      throw new Error(`${index + 1}번째 줄을 읽지 못했습니다: ${original}`);
    }
  });
  if (!seenRoot) throw new Error("scenarios: 로 시작하는 목록이 없습니다");
  return items;
}

// ---------------------------------------------------------------- 호출과 확인

async function check(base, s) {
  const problems = [];
  const method = String(s.method || "GET").toUpperCase();
  const headers = { ...(s.headers || {}) };
  let body;
  if (s.body !== undefined) {
    body = typeof s.body === "string" ? s.body : JSON.stringify(s.body);
    if (!Object.keys(headers).some((k) => k.toLowerCase() === "content-type")) headers["Content-Type"] = "application/json";
  }
  let res;
  let text = "";
  try {
    res = await fetch(base + s.path, { method, headers, body, signal: AbortSignal.timeout(TIMEOUT_MS) });
    text = await res.text();
  } catch (err) {
    return [`호출 실패(${err.name === "TimeoutError" ? "시간 초과" : err.message})`];
  }
  if (s.expect_status !== undefined && res.status !== Number(s.expect_status)) {
    problems.push(`상태 코드 ${res.status} (기대 ${s.expect_status})`);
  }
  const wants = s.expect_contains === undefined ? [] : [].concat(s.expect_contains);
  for (const w of wants) {
    if (!text.includes(String(w))) problems.push(`응답에 "${w}"가 없음`);
  }
  if (s.expect_json_keys !== undefined) {
    let json;
    try {
      json = JSON.parse(text);
    } catch {
      problems.push("응답이 JSON이 아님");
    }
    if (json !== undefined) {
      const missing = [].concat(s.expect_json_keys).filter(
        (k) => json === null || typeof json !== "object" || !(String(k) in json),
      );
      if (missing.length) problems.push(`JSON 키 없음: ${missing.join(", ")}`);
    }
  }
  return problems;
}

async function main() {
  const [baseArg, fileArg] = process.argv.slice(2);
  if (!baseArg) {
    console.error("사용법: node tools/check-scenarios.mjs <주소> [scenarios.yaml]");
    console.error("예: node tools/check-scenarios.mjs http://localhost:8080");
    process.exit(2);
  }
  const base = baseArg.replace(/\/+$/, "");
  const file = fileArg ? resolve(fileArg) : resolve(here, "..", "hackathon", "scenarios.yaml");
  let scenarios;
  try {
    scenarios = parseScenarios(readFileSync(file, "utf8"));
  } catch (err) {
    console.error(`시나리오 파일을 읽지 못했습니다: ${err.message}`);
    process.exit(2);
  }
  let failed = 0;
  for (const [i, s] of scenarios.entries()) {
    const label = `${String(i + 1).padStart(2, " ")}. ${s.name ?? "(이름 없음)"} — ${String(s.method || "GET").toUpperCase()} ${s.path}`;
    if (!s.path) {
      failed++;
      console.log(`실패 ${label}: path 가 없음`);
      continue;
    }
    const problems = await check(base, s);
    if (problems.length) {
      failed++;
      console.log(`실패 ${label}: ${problems.join("; ")}`);
    } else {
      console.log(`통과 ${label}`);
    }
  }
  console.log(`\n${scenarios.length}개 중 ${scenarios.length - failed}개 통과, ${failed}개 실패 (${base})`);
  process.exit(failed ? 1 : 0);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main();
}
