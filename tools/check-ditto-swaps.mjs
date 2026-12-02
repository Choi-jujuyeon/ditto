// 디자인 화면 연결(web/*/src/ditto/*.ts)이 찾는 원래 글자가 마크업(같은 앱의 ditto/*.tsx)에 있는지 본다.
// docs/14-디자인-화면-연결.md: 원래 글자가 마크업과 한 글자라도 다르면 바뀌지 않고 디자인의 예시 글자가 남는다.
//
// 보는 것: swap(…, [["원래 글자", …], …]) 의 원래 글자, leaf(…, "글자"), const old = { … } 표 안의 글자.
// 글자 그대로 적힌 것만 본다(변수, ${…} 가 든 글자는 건너뛴다). 줄바꿈과 이어진 공백은 하나로 보고 비교한다.
// 정규식 수준의 검사다. 괄호 안의 문자열에 괄호가 있어도 따옴표 안은 건너뛰며 짝을 맞춘다.
// 연결 코드가 화면에 쓴 글자를 다시 찾는 줄처럼 마크업에 없어도 되는 줄은 끝에 `// 검사 제외: 이유`를 단다.
// 쓰는 법: node tools/check-ditto-swaps.mjs  (찾지 못한 글자가 있으면 종료 코드 1)
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(fileURLToPath(new URL(".", import.meta.url)), "..");
const APPS = ["web/admin/src/ditto", "web/user/src/ditto"];
const norm = (s) => s.replace(/\s+/g, " ").trim();
const STR = /"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`/y;

/** 따옴표 안을 건너뛰며 i 의 여는 괄호와 짝인 닫는 괄호 위치 */
function close(src, i) {
  const open = src[i];
  const shut = { "(": ")", "[": "]", "{": "}" }[open];
  let depth = 0;
  for (let k = i; k < src.length; k += 1) {
    const c = src[k];
    if (c === '"' || c === "'" || c === "`") {
      STR.lastIndex = k;
      const m = STR.exec(src);
      if (m) {
        k += m[0].length - 1;
        continue;
      }
    }
    if (c === "/" && src[k + 1] === "/") {
      k = src.indexOf("\n", k);
      if (k < 0) return src.length;
      continue;
    }
    if (c === open) depth += 1;
    else if (c === shut && --depth === 0) return k;
  }
  return src.length;
}

/** 문자열 글자 하나를 값으로. ${…} 가 든 템플릿은 null */
function value(lit) {
  if (lit[0] === "`") return lit.includes("${") ? null : lit.slice(1, -1).replace(/\\(.)/g, "$1");
  if (lit[0] === "'") lit = `"${lit.slice(1, -1).replace(/\\'/g, "'").replace(/"/g, '\\"')}"`;
  try {
    return JSON.parse(lit);
  } catch {
    return null;
  }
}

const lineOf = (src, i) => src.slice(0, i).split("\n").length;

/** 한 파일에서 마크업에 있어야 하는 글자들: { text, line, kind } */
function wanted(src) {
  const out = [];
  const lines = src.split("\n");
  const push = (lit, at, kind) => {
    const v = value(lit);
    const line = lineOf(src, at);
    if (/\/\/ 검사 제외:/.test(lines[line - 1] ?? "")) return;
    if (v !== null && norm(v)) out.push({ text: norm(v), line, kind });
  };
  // swap(root, [ [ "원래", … ], … ])  원래 글자가 phrase("…")·ui("…")·t("…", …)로 감싸여 있어도 한국어 원문을 본다
  for (const m of src.matchAll(/\bswap\(/g)) {
    const start = m.index + m[0].length - 1;
    const body = src.slice(start, close(src, start) + 1);
    for (const p of body.matchAll(/\[\s*(?:(?:phrase|ui|t)\(\s*)?("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)\s*[,)]/g)) {
      push(p[1], start + p.index + p[0].indexOf(p[1]), "swap");
    }
  }
  // leaf(x, "글자")  (함수 정의 줄은 건너뛴다)
  for (const m of src.matchAll(/\bleaf\(\s*[^,()"'`]*(?:\([^()]*\))?[^,()"'`]*,\s*(?:(?:phrase|ui)\(\s*)?("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)/g)) {
    push(m[1], m.index + m[0].indexOf(m[1]), "leaf");
  }
  // const old … = { … } 표 안의 모든 글자
  for (const m of src.matchAll(/\bconst old\b[^=]*=\s*\{/g)) {
    const start = m.index + m[0].length - 1;
    const end = close(src, start);
    const body = src.slice(start, end + 1);
    for (const s of body.matchAll(/"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`/g)) {
      push(s[0], start + s.index, "old");
    }
  }
  return out;
}

let missing = 0;
let checked = 0;
for (const dir of APPS) {
  const abs = join(ROOT, dir);
  const files = readdirSync(abs);
  // 마크업: JSX 의 {"글자"} 는 글자로 풀고, 공백을 하나로 본다
  const markup = norm(
    files
      .filter((f) => f.endsWith(".tsx"))
      .map((f) => readFileSync(join(abs, f), "utf8").replace(/\{\s*("(?:[^"\\\n]|\\.)*")\s*\}/g, (_, s) => value(s) ?? s))
      .join("\n"),
  );
  for (const f of files.filter((x) => x.endsWith(".ts"))) {
    const src = readFileSync(join(abs, f), "utf8");
    for (const w of wanted(src)) {
      checked += 1;
      if (!markup.includes(w.text)) {
        missing += 1;
        console.log(`${relative(ROOT, join(abs, f)).replace(/\\/g, "/")}:${w.line}  [${w.kind}] 마크업에 없음: ${JSON.stringify(w.text)}`);
      }
    }
  }
}
console.log(`검사한 글자 ${checked}개, 마크업에 없는 글자 ${missing}개`);
process.exit(missing ? 1 : 0);
