// 연결 코드(useWire, useWireWhen, useWireGate)로 DOM 글자를 바꾸는 디자인 화면은 main.tsx 의 wiredPages 에 경로가 있어야 한다.
// 없으면 언어를 바꿀 때 화면이 다시 만들어지지 않아 연결 코드가 다시 돌지 않고, 디자인의 예시 글자(지어낸 숫자)가 다시 보인다.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const here = new URL("..", import.meta.url);
const read = (path) => readFileSync(new URL(path, here), "utf8");

// 목록에 넣지 않아도 되는 화면과 그 까닭
const EXEMPT = {
  admin: {
    "/login": "wireU 만 쓴다. 누를 때의 동작만 붙이고 글자를 바꾸지 않는다. 다시 만들면 입력값이 날아간다",
  },
  user: {
    "/login": "wireU 만 쓴다. 누를 때의 동작만 붙이고 글자를 바꾸지 않는다. 다시 만들면 입력값이 날아간다",
    "/onboarding/concern": "언어가 바뀌면 refreshConcernLabels 가 직접 글자를 고친다. 다시 만들면 고른 값과 적은 글이 날아간다",
  },
};

function routes(app) {
  const src = read(`${app}/src/App.tsx`);
  const files = new Map([...src.matchAll(/import\s+(\w+)\s+from\s+"\.\/ditto\/(\w+)"/g)].map((m) => [m[1], m[2]]));
  const out = [];
  for (const m of src.matchAll(/<Route\s+(?:path="([^"]*)"|(index))\s+element=\{<(\w+)\s*\/>\}/g)) {
    const file = files.get(m[3]);
    if (!file) continue;
    const path = m[2] ? "/" : `/${m[1].replace(/^\//, "")}`;
    out.push({ path, file });
  }
  return out;
}

function wiredPages(app) {
  const src = read(`${app}/src/main.tsx`);
  const list = src.match(/const wiredPages = \[([\s\S]*?)\]/);
  assert.ok(list, `${app}/src/main.tsx 에 wiredPages 가 없어요`);
  return [...list[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]);
}

for (const app of ["admin", "user"]) {
  test(`${app}: 연결 코드를 쓰는 화면은 모두 wiredPages 에 있다`, () => {
    const pages = wiredPages(app);
    const list = routes(app);
    assert.ok(list.length > 5, `${app}/src/App.tsx 에서 디자인 화면 경로를 찾지 못했어요`);
    const missing = list.filter(({ path, file }) => {
      const src = read(`${app}/src/ditto/${file}.tsx`);
      return /\buseWire(?:When|Gate)?\(/.test(src) && !pages.includes(path) && !EXEMPT[app][path];
    });
    assert.deepEqual(missing, [], `wiredPages 에 빠진 화면: ${missing.map((m) => `${m.path} (${m.file}.tsx)`).join(", ")}`);
  });
}
