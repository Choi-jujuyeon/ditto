import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { localizeJsx } from "./localize-jsx.mjs";

const plugin = localizeJsx();
const transform = source => plugin.transform(source, "/test/user/src/Page.tsx").code;

test("translate interface copy and accessible names while preserving user content, option values and form data", () => {
  const output = transform('const x = <><label aria-label="이메일">이메일</label><input value="유지" placeholder="검색" /><option>건성</option><q>{review.original}</q></>');
  assert.ok(output.includes('aria-label={__dittoUi("이메일")}'));
  assert.ok(output.includes('value="유지" placeholder={__dittoUi("검색")}'));
  assert.ok(output.includes('<option value={"건성"}>{__dittoUi("건성")}</option>'));
  assert.ok(output.includes('<q>{review.original}</q>'));
});

function* sources(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const file = path.join(dir, entry.name);
    if (entry.isDirectory()) yield* sources(file);
    else if (file.endsWith(".tsx")) yield file;
  }
}
const web = fileURLToPath(new URL("../", import.meta.url));
for (const app of ["user", "admin"]) {
  test(`${app} catalog covers every compiled static label`, () => {
    const root = path.join(web, app, "src");
    const catalog = JSON.parse(readFileSync(path.join(root, "messages.en.json"), "utf8"));
    const missing = new Set();
    for (const file of sources(root)) {
      const compiled = plugin.transform(readFileSync(file, "utf8"), file)?.code ?? "";
      for (const match of compiled.matchAll(/__dittoUi\(("(?:\\.|[^"\\])*")\)/g)) {
        const key = JSON.parse(match[1]).trim().replace(/\s+/g, " ");
        if (!Object.hasOwn(catalog, key) || !catalog[key].trim()) missing.add(key);
      }
    }
    assert.deepEqual([...missing], []);
  });
}
