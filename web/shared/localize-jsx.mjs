import ts from "typescript";

const hangul = /[가-힣]/;
const displayAttrs = new Set([
  "alt", "aria-label", "aria-description", "aria-valuetext", "placeholder", "title",
  "description", "heading", "label", "fallbackText", "data-toast", "data-done",
]);

// Match JSX's whitespace handling around inline elements and interpolated values.
function jsxText(raw) {
  const lines = raw.replace(/\r\n?/g, "\n").split("\n");
  return lines.map((line, i) => {
    let text = line.replace(/\t/g, " ");
    if (i > 0) text = text.trimStart();
    if (i < lines.length - 1) text = text.trimEnd();
    return text;
  }).filter(Boolean).join(" ");
}
const entities = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'", "&nbsp;": "\u00a0" };
const decode = text => text.replace(/&(?:amp|lt|gt|quot|apos|nbsp);/g, s => entities[s]);

/** Compile source-owned JSX copy into catalog lookups without touching runtime values. */
export function localizeJsx() {
  return {
    name: "ditto-localize-jsx",
    enforce: "pre",
    transform(source, id) {
      if (!/\/(user|admin)\/src\/.*\.tsx$/.test(id.replaceAll("\\", "/")) || !hangul.test(source)) return;
      const file = ts.createSourceFile(id, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
      const edits = [];
      const call = value => "{__dittoUi(" + JSON.stringify(decode(value)) + ")}";
      function visit(node) {
        if (ts.isJsxText(node) && hangul.test(node.text)) {
          edits.push([node.pos, node.end, call(jsxText(node.text))]);
        } else if (ts.isJsxAttribute(node) && displayAttrs.has(node.name.getText(file))
            && node.initializer && ts.isStringLiteral(node.initializer) && hangul.test(node.initializer.text)) {
          edits.push([node.initializer.getStart(file), node.initializer.end, call(node.initializer.text)]);
        } else if (ts.isJsxElement(node) && node.openingElement.tagName.getText(file) === "option"
            && !node.openingElement.attributes.properties.some(p => ts.isJsxAttribute(p) && p.name.getText(file) === "value")
            && node.children.length === 1 && ts.isJsxText(node.children[0]) && hangul.test(node.children[0].text)) {
          const offset = node.openingElement.tagName.end;
          edits.push([offset, offset, " value={" + JSON.stringify(decode(jsxText(node.children[0].text))) + "}"]);
        }
        ts.forEachChild(node, visit);
      }
      visit(file);
      if (!edits.length) return;
      for (const [start, end, replacement] of edits.sort((a,b) => b[0] - a[0])) {
        source = source.slice(0, start) + replacement + source.slice(end);
      }
      return { code: 'import { ui as __dittoUi } from "@shared/i18n";\n' + source, map: null };
    },
  };
}
