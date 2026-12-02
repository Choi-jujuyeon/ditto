import { productName } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 디자인 파일(try, try-layer, try-compare, ingredients)에 들어 있던 스크립트를 옮긴 것.
// 제품, 전성분, 꼭 피하는 성분, 후기 판단은 서버 자료다(data.ts). 성분의 목적은 data.ts 의 사전으로 붙인다.
import type { Wire } from "@shared/ditto/runtime";
import type { components } from "../api-types";
import { WATER, briefImage, categoryWord, label, meta, pick, savePick, searchProducts, presentProduct, setTwinAvoids, type IngredientData, type Meta, type Prod, type TryData } from "./data";

type S = components["schemas"];
type Brief = S["ProductBrief"];
type Test = S["TwinTestOut"];

const IMG_A = "47c7fde7df7a3320a717a4f73a00d72f";
const IMG_B = "bfafd58d169f37b627bd76680d8d9119";

/** 서버에서 온 글자를 innerHTML 에 넣기 전에 바꾼다 */
export const esc = (t: string) => t.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

type Score = { moist: number; heavy: number; sooth: number; irr: number };
const score = (list: string[]): Score => ({
  moist: pick(list, "m").length,
  heavy: pick(list, "h").length,
  sooth: pick(list, "s").length + pick(list, "b").length,
  irr: pick(list, "x").length * 2 + pick(list, "c").length,
});
/** 받침에 따라 조사를 붙인다 */
export const jo = (w: string, a: string, b: string) => {
  const c = w.charCodeAt(w.length - 1);
  return w + (c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 !== 0 ? a : b);
};
const lv = (n: number) => [phrase("낮음"), phrase("보통"), phrase("높음"), phrase("매우 높음")][Math.max(0, Math.min(3, n))];
const tone = { good: "#DDF8EC", warn: "#FFE8D6", bad: "#FFE1E3", flat: "#F6F7FB", lilac: "#EEE5FF" };
type Tone = keyof typeof tone;
const pill = (txt: string, bg: string) =>
  `<span style="display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;font-size:25px;font-weight:700;color:#14194D;background:${bg};border-radius:22px;padding:0 18px;white-space:nowrap">${txt}</span>`;
type Kind = "m" | "b" | "s" | "h" | "x" | "c" | "o";
const dot: Record<Kind, string> = { m: "#1E9BFF", b: "#B58CFF", s: "#2FD18A", h: "#B9BDD3", x: "#F0323C", c: "#FF7A1A", o: "#FFD92E" };
const chipBg: Record<Kind, string> = { m: "#E1F0FF", b: "#EEE5FF", s: "#DDF8EC", h: "#F6F7FB", x: "#FFE1E3", c: "#FFE8D6", o: "#FFF6C7" };
const kind = (i: string): Kind => {
  const t = meta(i);
  return t.x ? "x" : t.c ? "c" : t.b ? "b" : t.s ? "s" : t.m ? "m" : t.o ? "o" : "h";
};
export const chip = (i: string, note: string) =>
  `<span style="display:inline-flex;align-items:center;gap:8px;font-size:23px;font-weight:700;color:#14194D;background:${chipBg[kind(i)]};border-radius:18px;padding:8px 16px;white-space:nowrap"><span style="width:12px;height:12px;border-radius:6px;background:${dot[kind(i)]}"></span>${esc(phrase(i))}${note ? `<span style="font-weight:400;color:#4A4F73">${phrase(note)}</span>` : ""}</span>`;
export const short = (i: string) => (meta(i).x ? phrase("꼭 피함") : meta(i).c ? phrase("알레르기 주의") : meta(i).role.split(" ")[0]);
const card = "box-sizing:border-box;background:#FFFFFF;border:1.5px solid #E4E6F0;box-shadow:0 10px 30px rgba(20,25,77,0.06);border-radius:28px;padding:26px 30px;";
const head = (t: string) => `<div style="font-size:31px;font-weight:700;line-height:1.5;color:#14194D">${t}</div>`;

/** 화면의 글자에서 샘플 이름을 고른 제품 이름으로 바꾼다. 긴 원래 글자부터 바꾼다(같은 길이면 앞의 쌍이 먼저다) */
export function swap(root: HTMLElement, pairs: [string, string][]) {
  const list = pairs.map(([from, to]) => [phrase(from), phrase(to)]).filter((p) => p[0]).sort((x, y) => y[0].length - x[0].length);
  const mark = (k: number) => `\u0001${String.fromCharCode(0xe000 + k)}\u0002`;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Node[] = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((n) => {
    if (n.parentElement?.closest('[translate="no"]')) return;
    let v = n.nodeValue ?? "";
    list.forEach((p, k) => {
      v = v.split(p[0]).join(mark(k));
    });
    list.forEach((p, k) => {
      v = v.split(mark(k)).join(p[1]);
    });
    if (v !== n.nodeValue) n.nodeValue = v;
  });
}
function imgs(root: HTMLElement, A: Prod, B: Prod) {
  root.querySelectorAll("img").forEach((im) => {
    const s = im.getAttribute("src") ?? "";
    const to = s.includes(IMG_A) ? A.img : s.includes(IMG_B) ? B.img : null;
    if (to && to !== s) {
      im.setAttribute("src", to);
      im.style.width = "auto";
      im.style.maxWidth = `${parseInt(im.style.height, 10) * 1.9 || 170}px`;
    }
  });
}
/** 자식이 없는 요소 가운데 글자가 text 인 것 */
export function leaf(root: Element, text: string, sel = "div,span") {
  return [...root.querySelectorAll<HTMLElement>(sel)].find((e) => e.children.length === 0 && (e.textContent ?? "").trim() === phrase(text));
}
const dim = (t: Test | undefined, key: S["TwinTestDimension"]["key"]) => t?.result.dimensions.find((d) => d.key === key);
const el = (root: HTMLElement, q: string) => {
  const found = root.querySelector<HTMLElement>(q);
  if (!found) throw new Error(`디자인 화면에 ${q} 가 없어요`);
  return found;
};
const levelPill = (v: number, warnHigh?: boolean) =>
  `<div>${pill(lv(v), warnHigh ? (v >= 2 ? tone.warn : tone.flat) : v >= 2 ? tone.good : tone.flat)}</div>`;

// try.html: 방법과 제품 두 개를 고른다. 왼쪽(A)은 내 제품과 검색 결과, 오른쪽(B)은 카탈로그 검색 결과다
export type TryDraft = { mode: "layer" | "compare" | null; A: Brief; B: Brief };
export const wireTry = (mine: Brief[], catalog: Brief[], restore: () => TryDraft | null, remember: (draft: TryDraft) => void): Wire => (root, ctx) => {
  const $ = (q: string) => el(root, q);
  const $$ = (q: string) => root.querySelectorAll<HTMLElement>(q);
  const modes = {
    layer: { join: "+", title: phrase("바를 순서대로 제품을 골라요"), roleA: phrase("먼저 바를 제품"), roleB: phrase("그 위에 덧바를 제품"), label: phrase("겹쳐 바른 결과 보기"), to: "/try/layer", plan: (a: string, b: string) => (activeLocale() === "en" ? `Layer ${b} over ${a}` : `${a} 바르고 ${b} 덧바르기`) },
    compare: { join: "vs", title: phrase("비교할 두 제품을 골라요"), roleA: phrase("지금 쓰는 제품"), roleB: phrase("살까 고민 중인 제품"), label: phrase("A vs B 비교 결과 보기"), to: "/try/compare", plan: (a: string, b: string) => (activeLocale() === "en" ? `Compare ${a} and ${b}` : `${a} vs ${b} 비교하기`) },
  };
  type Slot = "A" | "B";
  const mineIds = new Set(mine.map((m) => m.id));
  const others = catalog.filter((c) => !mineIds.has(c.id));
  const firstA = mine[0] ?? catalog[0];
  const firstB = others.find((c) => c.id !== firstA?.id) ?? catalog[0];
  if (!firstA || !firstB) return;
  const st: { mode: keyof typeof modes | null; A: Brief; B: Brief; open: Slot | null } = { ...(restore() ?? { mode: null, A: firstA, B: firstB }), open: null };
  const search = $("[data-search]") as HTMLInputElement;

  // 고르는 목록은 디자인의 첫 버튼을 본으로 삼아 서버의 상품으로 다시 만든다
  const lists: Record<Slot, { box: HTMLElement; tpl: HTMLElement; name: string; tag: string; items: Brief[] }> = { A: null!, B: null! };
  (["A", "B"] as const).forEach((k) => {
    const box = $(`[data-list="${k}"]`);
    const tpl = box.querySelector<HTMLElement>("[data-pick]")!;
    const name = tpl.getAttribute("data-name") ?? "";
    const tag = [...tpl.querySelectorAll<HTMLElement>("div,span")].find((e) => e.children.length === 0 && (e.textContent ?? "").trim() !== phrase(name) && (e.textContent ?? "").trim() !== "")?.textContent?.trim() ?? "";
    lists[k] = { box, tpl, name, tag, items: [] };
  });
  const fillList = (k: Slot, items: Brief[]) => {
    const l = lists[k];
    l.items = items;
    l.box.querySelectorAll("[data-pick]").forEach((b) => b.remove());
    items.forEach((p) => {
      const b = l.tpl.cloneNode(true) as HTMLElement;
      b.setAttribute("data-id", p.id);
      b.setAttribute("data-name", label(productName(p)));
      b.title = productName(p);
      b.setAttribute("data-src", briefImage(p.category));
      b.querySelector("img")?.setAttribute("src", briefImage(p.category));
      const n = leaf(b, l.name);
      if (n) n.textContent = label(productName(p));
      const t = l.tag ? leaf(b, l.tag) : undefined;
      if (t) t.textContent = mineIds.has(p.id) ? phrase("내 제품") : categoryWord(p.category);
      b.addEventListener("click", () => {
        st[k] = p;
        show(k);
        st.open = null;
        paint();
      });
      l.box.appendChild(b);
    });
  };
  const show = (k: Slot) => {
    $(`[data-slot="${k}"] [data-name]`).textContent = label(productName(st[k]));
    $(`[data-slot="${k}"] [data-img]`).setAttribute("src", briefImage(st[k].category));
    // 얼굴 옆에 떠 있는 그림: 병처럼 세로로 긴 그림도 같은 크기로 보이게 칸 안에 맞춘다
    const float = $(`[data-float="${k}"]`);
    float.setAttribute("src", briefImage(st[k].category));
    if (!float.dataset.box) {
      const r = float.getBoundingClientRect();
      const z = parseFloat(document.documentElement.style.getPropertyValue("--ditto-page-zoom")) || 1;
      float.dataset.box = "1";
      float.style.width = `${Math.round(Math.max(r.width / z, 150))}px`;
      float.style.height = `${Math.round(Math.max(r.width / z, 150) * 0.8)}px`;
    }
  };

  const paint = () => {
    remember({ mode: st.mode, A: st.A, B: st.B });
    $$("[data-mode]").forEach((b) => {
      const on = b.getAttribute("data-mode") === st.mode;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.style.background = on ? "#EEE5FF" : "#FFFFFF";
      b.style.borderColor = on ? "#14194D" : "#E4E6F0";
    });
    const m = st.mode ? modes[st.mode] : null;
    $("[data-hint]").style.display = m ? "none" : "block";
    $("[data-step2]").style.display = m ? "flex" : "none";
    const go = $("[data-go]");
    go.style.opacity = m ? "1" : "0.35";
    go.style.pointerEvents = m ? "auto" : "none";
    go.setAttribute("aria-disabled", m ? "false" : "true");
    if (m) {
      $("[data-step2-title]").textContent = m.title;
      $("[data-join]").textContent = m.join;
      $('[data-slot="A"] [data-role]').textContent = m.roleA;
      $('[data-slot="B"] [data-role]').textContent = m.roleB;
      $("[data-plan]").textContent = m.plan(label(productName(st.A), 16), label(productName(st.B), 16));
      $("[data-go-label]").textContent = m.label;
    }
    $("[data-picker]").style.display = st.open ? "flex" : "none";
    $("[data-picker-title]").textContent = st.open ? (activeLocale() === "en" ? `Choose a product for ${st.open}` : `${st.open}에 넣을 제품을 골라요`) : "";
    $$("[data-list]").forEach((l) => {
      l.style.display = l.getAttribute("data-list") === st.open ? "flex" : "none";
    });
    $$("[data-change]").forEach((b) => {
      const on = b.getAttribute("data-change") === st.open;
      b.setAttribute("aria-expanded", on ? "true" : "false");
      b.textContent = on ? phrase("닫기") : phrase("바꾸기");
    });
    $$("[data-pick]").forEach((b) => {
      const slot = b.getAttribute("data-pick") as Slot;
      b.style.display = "flex";
      b.style.background = st[slot].id === b.getAttribute("data-id") ? "#EEE5FF" : "#FFFFFF";
    });
    $("[data-none]").style.display = st.open && lists[st.open].items.length === 0 ? "block" : "none";
    // 미리 보기는 결과 화면에서 전성분으로 계산한다. 여기서는 안내만 보인다
    $("[data-prev-title]").textContent = (activeLocale() === "en" ? `${label(productName(st.B))} · Ingredient preview` : `${label(productName(st.B))} · 전성분으로 미리 보면`);
    $("[data-prev-body]").style.display = "none";
    $("[data-prev-empty]").style.display = "block";
  };

  $$("[data-mode]").forEach((b) =>
    b.addEventListener("click", () => {
      st.mode = b.getAttribute("data-mode") as keyof typeof modes;
      paint();
    }),
  );
  // 고른 방법에 따라 결과 화면이 다르다. 링크의 원래 주소 대신 여기서 보낸다
  $("[data-go]").addEventListener("click", (e) => {
    e.preventDefault();
    if (!st.mode) return;
    savePick({ mode: st.mode, A: st.A.id, B: st.B.id });
    ctx.go(modes[st.mode].to);
  });
  const defaults = (k: Slot) => (k === "A" ? [...mine, ...others.slice(0, 3)] : others.slice(0, 6));
  $$("[data-change]").forEach((b) =>
    b.addEventListener("click", () => {
      const k = b.getAttribute("data-change") as Slot;
      st.open = st.open === k ? null : k;
      search.value = "";
      if (st.open) fillList(st.open, defaults(st.open));
      paint();
      if (st.open) search.focus();
    }),
  );
  // 검색은 서버에 묻는다. 글자를 멈춘 뒤 한 번만 보낸다
  let timer = 0;
  let seq = 0;
  search.addEventListener("input", () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(async () => {
      const k = st.open;
      const q = search.value.trim();
      if (!k) return;
      const mySeq = ++seq;
      let items = defaults(k);
      if (q) {
        try {
          const found = (await searchProducts(q)).items;
          const own = k === "A" ? mine.filter((m) => productName(m).toLowerCase().includes(q.toLowerCase())) : [];
          items = [...own, ...found.filter((f) => !own.some((o) => o.id === f.id))];
        } catch {
          items = [];
        }
      }
      if (mySeq !== seq || st.open !== k) return;
      fillList(k, items);
      paint();
    }, 250);
  });
  fillList("A", defaults("A"));
  fillList("B", defaults("B"));
  show("A");
  show("B");
  paint();
};

function originalResult(text: string, language?: "ko" | "en") {
  if (!language || language === activeLocale() || !text) return text;
  return activeLocale() === "en" ? `Original analysis (Korean): ${text}` : `분석 원문(영어) · ${text}`;
}

const LEVELS = ["HIGH", "MEDIUM", "LOW", "CHECK"] as const;

// try-layer.html: A 를 바르고 B 를 덧바른 결과. 의견과 근거는 Twin Test(COMBINATION) 결과다
export const wireLayer = (d: TryData, test?: Test, language?: "ko" | "en"): Wire => (root) => {
  d = { ...d, A: presentProduct(d.A), B: presentProduct(d.B) };
  const A = d.A.name;
  const B = d.B.name;
  const a = d.A.ing;
  const b = d.B.ing;
  const both = a.filter((i) => b.includes(i) && i !== WATER);
  const onlyA = a.filter((i) => !b.includes(i));
  const onlyB = b.filter((i) => !a.includes(i));
  const sA = score(a);
  const sU = score(a.concat(onlyB));
  sU.heavy = pick(a, "h").length + pick(b, "h").length;
  const bad = pick(b, "x");
  const stack = both.filter((i) => meta(i).h);
  const cap2 = sA.moist >= 2 ? phrase("보습 성분이 여러 개예요") : phrase("보습 성분은 적어요");
  const cap3 = bad.length ? (activeLocale() === "en" ? `${stack.length ? 'May feel heavy · ' : ''}Check ${bad.map(phrase).join(', ')}` : `${stack.length ? "무거울 수 있고 " : ""}${bad.join(" · ")} 주의`) : stack.length >= 2 ? phrase("조금 무거울 수 있어요") : phrase("걸리는 성분이 없어요");
  const combo = dim(test, "COMBO_FIT");
  // 의견은 성분표 비교로 쓴다: 꼭 피하는 성분, 겹쳐서 무거워지는 성분, 보습 성분. 같이 쓴 후기가 있으면 한 문장을 더한다
  let op: string;
  if (bad.length) {
    op = (activeLocale() === "en"
      ? `${sA.moist >= 2 ? `${A} alone has plenty of moisturizing ingredients.` : `${A} alone keeps things light.`} ${B} contains ${bad.map(phrase).join(", ")}, which you always avoid, so we don’t suggest layering it.`
      : `${A}만 발라도 ${sA.moist >= 2 ? "보습 성분은 충분해요" : "가볍게 바를 수 있어요"}. ${B}에는 꼭 피하시는 ${bad.join(", ")} 성분이 들어 있어서 덧바르는 건 권하지 않아요.`);
  } else if (stack.length) {
    op = (activeLocale() === "en"
      ? `Using both adds none of the ingredients you always avoid. ${stack.map(phrase).join(" · ")} overlap, so it may feel a bit heavy.`
      : `두 제품을 같이 발라도 꼭 피하시는 성분은 없어요. 다만 ${stack.join(" · ")} 성분이 겹쳐서 조금 무겁게 느껴질 수 있어요.`);
  } else {
    op = (activeLocale() === "en"
      ? `Based on the ingredient lists, ${B} layers well over ${A}. Neither has ingredients you always avoid, and little overlaps.`
      : `성분표로 보면 ${A} 위에 ${jo(B, "을", "를")} 덧발라도 잘 어울려요. 꼭 피하시는 성분이 없고, 겹치는 성분도 부담이 적어요.`);
  }
  if (combo?.noDirectReview === false) op += (activeLocale() === "en" ? " There are also reviews of using both together." : " 두 제품을 같이 쓴 후기도 있어요.");
  const quotes = (combo?.evidence ?? []).length;
  swap(root, [
    ["A만 발라도 건조함은 충분히 채워져요. B를 덧바르면 시어버터와 디메치콘이 겹쳐 무거워지고, B의 향료는 꼭 피하시는 성분이에요.", op],
    ["무거워지고 향료 주의", cap3],
    ["건조함이 채워졌어요", cap2],
    ["건조함 · 붉어짐 조금", "바르기 전"],
    ["직접 조합 후기 없음", combo?.noDirectReview === false ? "직접 조합 후기 있음" : "직접 조합 후기 없음"],
    ["비슷한 조합 후기 [n]건", (activeLocale() === "en" ? `Supporting reviews: ${quotes}` : `근거 후기 ${quotes}건`)],
    ["AI 추론", test?.ai.mode === "MODEL" ? "AI 추론" : "규칙 처리"],
    ["아침 · 메이크업 전 · 보통 양", "성분표와 후기로 본 추정"],
    ["A 수분크림을", jo(A, "을", "를")],
    ["B 수분크림을", jo(B, "을", "를")],
    ["A 수분크림", A],
    ["B 수분크림", B],
  ]);
  imgs(root, d.A, d.B);
  // 얼굴 세 개가 한 줄에 서게: 얼굴 아래 글은 얼굴 너비 안에서 줄을 바꾼다
  [...root.querySelectorAll<HTMLElement>("div,span")]
    .filter((e) => e.children.length === 0 && /바른 뒤$|덧바른 뒤$|^지금 내 Twin$/.test((e.textContent ?? "").trim()))
    .forEach((e) => {
      e.style.whiteSpace = "normal";
      e.style.maxWidth = "320px";
      e.style.textAlign = "center";
      e.style.wordBreak = "keep-all";
    });
  // 누르면 뜨는 안내도 고른 제품 이름으로 바꾼다. 발라 본 기록은 서버에 남아 리포트에 보인다
  root.querySelectorAll<HTMLElement>("[data-toast]").forEach((b) => {
    const t = b.getAttribute("data-toast") ?? "";
    const sample = phrase("A 수분크림"); // 영어 화면의 data-toast 는 번역된 글자다
    if (t.includes(sample)) b.setAttribute("data-toast", t.replace(sample, A));
  });
  const grid = "display:grid;grid-template-columns:260px repeat(3,minmax(0,1fr));gap:12px;";
  const row = (name: string, sub: string, vals: number[], warnHigh?: boolean) =>
    `<div style="${grid}align-items:center;padding:12px 0;border-top:1.5px solid #E4E6F0"><div><div style="font-size:26px;font-weight:700;color:#14194D">${name}</div>${sub ? `<div style="font-size:20px;color:#4A4F73">${sub}</div>` : ""}</div>${vals.map((v) => levelPill(v, warnHigh)).join("")}</div>`;
  el(root, '[data-dyn="steps"]').innerHTML =
    `${head(phrase("단계별 성분 구성"))}<div style="${card}"><div style="${grid}padding-bottom:10px;font-size:22px;font-weight:700;color:#4A4F73"><div></div><div>${phrase("지금")}</div><div>${activeLocale() === "en" ? `After ${esc(A)}` : `${esc(A)} 바른 뒤`}</div><div>${activeLocale() === "en" ? `After adding ${esc(B)}` : `${esc(B)}까지 덧바른 뒤`}</div></div>` +
    row(phrase("보습 성분"), "", [0, sA.moist, sU.moist]) +
    row(phrase("무게감 · 유분 성분"), phrase("많을수록 무거울 수 있어요"), [0, sA.heavy, sU.heavy], true) +
    row(phrase("진정 · 장벽 성분"), "", [0, sA.sooth, sU.sooth]) +
    row(phrase("주의 성분"), phrase("많을수록 주의"), [0, sA.irr, sU.irr], true) +
    "</div>";
  // 목적을 아는 성분만 칩으로 보이고, 사전에 없는 성분은 개수로 묶는다 (전성분은 성분 분석 화면에 있다)
  const col = (t: string, list: string[], bg: string) => {
    // 목적을 아는 성분을 먼저, 모자라면 다른 성분으로 네 개까지 채운다. 나머지는 개수로 묶는다
    const known = list.filter((i) => meta(i).role !== "기타");
    const shown = [...known, ...list.filter((i) => !known.includes(i)).slice(0, Math.max(0, 4 - known.length))];
    const rest = list.length - shown.length;
    const chips = shown.map((i) => chip(i.length > 22 ? `${i.slice(0, 21)}…` : i, meta(i).role === "기타" ? "" : short(i))).join("");
    const more = rest ? `<span style="display:inline-flex;align-items:center;font-size:21px;color:#4A4F73;padding:8px 4px;white-space:nowrap">${activeLocale() === "en" ? `${rest} more` : `그 밖에 ${rest}개`}</span>` : "";
    return `<div style="flex:1 1 300px;min-width:0;box-sizing:border-box;background:${bg};border-radius:26px;padding:22px 24px;display:flex;flex-direction:column;gap:12px"><div style="font-size:24px;font-weight:700;color:#14194D">${t}</div><div style="display:flex;flex-wrap:wrap;gap:8px">${list.length ? chips + more : `<span style="font-size:22px;color:#4A4F73">${phrase("없어요")}</span>`}</div></div>`;
  };
  el(root, '[data-dyn="overlap"]').innerHTML =
    `${head(phrase("두 제품의 성분 겹침"))}<div style="display:flex;flex-wrap:wrap;gap:14px">${col((activeLocale() === "en" ? `Only in ${esc(A)}` : `${esc(A)}에만`), onlyA.filter((i) => i !== WATER), "#F6F7FB")}${col(phrase("둘 다 있어요"), both, "#EEE5FF")}${col((activeLocale() === "en" ? `Only in ${esc(B)}` : `${esc(B)}에만`), onlyB, "#F6F7FB")}</div>` +
    `<div style="font-size:23px;line-height:1.5;color:#4A4F73">${stack.length ? phrase("같은 성분이 겹치면 사용감이 무거워질 수 있어요.") : phrase("무게감을 주는 성분은 겹치지 않아요.")}</div>`;
};

// try-compare.html: A 와 B 를 각각 본 결과. 어느 쪽이 맞는지는 Twin Test(PRODUCT) 두 건의 적합도로 정한다
export const wireCompare = (d: TryData, testA?: Test, testB?: Test, language?: "ko" | "en"): Wire => (root) => {
  d = { ...d, A: presentProduct(d.A), B: presentProduct(d.B) };
  const A = d.A.name;
  const B = d.B.name;
  const a = d.A.ing;
  const b = d.B.ing;
  const sA = score(a);
  const sB = score(b);
  const fit = (l: string[], s: Score) => s.moist + s.sooth + pick(l, "b").length - 3 * pick(l, "x").length - pick(l, "c").length - (s.heavy >= 2 ? 1 : 0);
  const rank = (t?: Test) => LEVELS.indexOf(dim(t, "PRODUCT_FIT")?.level ?? "CHECK");
  // 서버의 적합도가 다르면 그쪽을 따르고, 같으면 성분표로 견준다
  const aWins = testA && testB && rank(testA) !== rank(testB) ? rank(testA) < rank(testB) : fit(a, sA) >= fit(b, sB);
  const W = aWins ? a : b;
  const Lo = aWins ? b : a;
  const wl = aWins ? "A" : "B";
  const ll = aWins ? "B" : "A";
  const sW = aWins ? sA : sB;
  const sL = aWins ? sB : sA;
  const tW = aWins ? testA : testB;
  const tL = aWins ? testB : testA;
  swap(root, [
    ["수분크림 두 개를 각각 발라 봤어요.", (activeLocale() === "en" ? `We compared ${A} and ${B} against your Twin’s preferences.` : `${jo(A, "과", "와")} ${jo(B, "을", "를")} 각각 견줘 봤어요.`)],
    ["A로 정하기", (activeLocale() === "en" ? `Choose ${wl}` : `${wl}로 정하기`)],
    ["A 수분크림을", jo(A, "을", "를")],
    ["B 수분크림을", jo(B, "을", "를")],
    ["A 수분크림", A],
    ["B 수분크림", B],
  ]);
  imgs(root, d.A, d.B);
  // 얼굴 아래 글은 얼굴 너비 안에서 줄을 바꾼다 (이름이 길어도 두 얼굴이 나란히 서게)
  [...root.querySelectorAll<HTMLElement>("div,span")]
    .filter((e) => e.children.length === 0 && /바른 Twin$/.test((e.textContent ?? "").trim()))
    .forEach((e) => {
      e.style.whiteSpace = "normal";
      e.style.maxWidth = "340px";
      e.style.wordBreak = "keep-all";
    });
  if (!aWins) {
    // "내 Twin에 더 잘 맞아요" 표시를 B 쪽으로 옮긴다
    const badge = leaf(root, "내 Twin에 더 잘 맞아요");
    const vs = leaf(root, "vs", "div");
    const right = vs?.nextElementSibling as HTMLElement | null | undefined;
    if (badge && vs && right) {
      let host: HTMLElement = badge;
      while (host.parentElement && host.parentElement !== vs.previousElementSibling) host = host.parentElement;
      if (host.parentElement === vs.previousElementSibling) {
        right.style.position = "relative";
        right.insertBefore(host, right.firstChild);
      }
    }
  }
  const grid = "display:grid;grid-template-columns:300px repeat(2,minmax(0,1fr));gap:12px;";
  const row = (name: string, sub: string, x: number, y: number, warnHigh?: boolean) =>
    `<div style="${grid}align-items:center;padding:12px 0;border-top:1.5px solid #E4E6F0"><div><div style="font-size:26px;font-weight:700;color:#14194D">${name}</div>${sub ? `<div style="font-size:20px;color:#4A4F73">${sub}</div>` : ""}</div>${[x, y].map((v) => levelPill(v, warnHigh)).join("")}</div>`;
  el(root, '[data-dyn="table"]').innerHTML =
    `<div style="${card}"><div style="${grid}padding-bottom:10px;font-size:22px;font-weight:700;color:#4A4F73"><div></div><div>A · ${esc(A)}</div><div>B · ${esc(B)}</div></div>` +
    row(phrase("보습 성분"), "", sA.moist, sB.moist) +
    row(phrase("무게감 · 유분 성분"), phrase("많을수록 무거울 수 있어요"), sA.heavy, sB.heavy, true) +
    row(phrase("진정 · 장벽 성분"), "", sA.sooth, sB.sooth) +
    row(phrase("주의 성분"), phrase("많을수록 주의"), sA.irr, sB.irr, true) +
    "</div>";
  const good: string[] = [];
  const fitW = dim(tW, "PRODUCT_FIT")?.summary;
  if (fitW) good.push(originalResult(fitW, language));
  const care = pick(W, "b").concat(pick(W, "s"));
  if (care.length) good.push((activeLocale() === "en" ? `Contains ${care.map(phrase).join(', ')}` : `${care.join(" · ")} 성분이 들어 있어요`));
  if (sW.moist >= 2) good.push(phrase("보습 성분이 여러 개예요"));
  if (!pick(W, "x").length) good.push(phrase("꼭 피하는 성분이 없어요"));
  const warn: string[] = [...(tL?.result.regretRisks ?? [])];
  if (pick(Lo, "x").length) warn.push((activeLocale() === "en" ? `Contains ingredients you avoid: ${pick(Lo,'x').map(phrase).join(', ')}` : `꼭 피하시는 ${pick(Lo, "x").join(", ")} 성분이 있어요`));
  if (pick(Lo, "c").length) warn.push((activeLocale() === "en" ? `Ingredients to check: ${pick(Lo,'c').map(phrase).join(', ')}` : `${pick(Lo, "c").join(", ")} 성분은 주의 성분이에요`));
  if (sL.heavy >= 2) warn.push(phrase("조금 더 무거울 수 있어요"));
  const text = (t: string) => `<div style="font-size:25px;line-height:1.45;color:#14194D">${esc(t)}</div>`;
  const li = (t: string, mark: string) =>
    `<div style="display:flex;align-items:flex-start;gap:12px"><span style="flex-shrink:0;font-size:19px;font-weight:700;color:#14194D;background:#FFFFFF;border-radius:12px;padding:4px 12px;margin-top:4px;white-space:nowrap">${mark}</span><div style="font-size:25px;line-height:1.45;color:#14194D">${esc(t)}</div></div>`;
  const box = (t: string, items: string, bg: string) =>
    `<div style="flex:1 1 520px;${card}background:${bg};border:none;display:flex;flex-direction:column;gap:14px"><div style="font-size:29px;font-weight:700;color:#14194D">${t}</div>${items}</div>`;
  el(root, '[data-dyn="reasons"]').innerHTML =
    box((activeLocale() === "en" ? `Why ${wl} is a closer match` : `${wl}가 더 잘 맞는 이유`), good.map((t) => li(t, phrase("좋아요"))).join(""), "#DDF8EC") +
    // 주의할 것이 없으면 맞는 점 요약을 주의로 보이지 않고 이 문장만 둔다
    box((activeLocale() === "en" ? `What to know about ${ll}` : `${ll}를 고른다면 알아 두세요`), warn.length ? warn.map((t) => li(t, phrase("주의"))).join("") : text(phrase("크게 걸리는 점은 찾지 못했어요")), "#FFE8D6");
};

export type IngredientView = "twin" | "dry" | "oily" | "sensitive";

export function renderIngredients(root: HTMLElement, data: IngredientData, view: IngredientView) {
  setTwinAvoids(data.twin);
  const { product } = data;
  const mine = data.mine.map(presentProduct);
  const list = product.ing;
  const own = view === "twin";
  type View = { who: string; v: (t: Meta) => [string, Tone] };
  const views: Record<IngredientView, View> = {
    twin: { who: phrase("내 Twin"), v: (t) => (t.x ? [phrase("꼭 피함"), "bad"] : t.c ? [phrase("주의"), "warn"] : t.m || t.b || t.s ? [t.h ? phrase("보습 · 무거울 수 있음") : phrase("보습 · 진정"), "good"] : [phrase("중립"), "flat"]) },
    dry: { who: phrase("건성 피부"), v: (t) => (t.drying ? [phrase("주의 · 건조할 수 있음"), "warn"] : t.m || t.b ? [phrase("보습 · 장벽"), "good"] : [phrase("중립"), "flat"]) },
    oily: { who: phrase("지성 피부"), v: (t) => (t.oil || t.h ? [phrase("주의 · 무거울 수 있음"), "warn"] : t.o || (t.m && !t.oil) ? [phrase("가벼운 보습 · 피지"), "good"] : [phrase("중립"), "flat"]) },
    sensitive: { who: phrase("민감성 피부"), v: (t) => (t.x || t.c ? [phrase("주의 성분"), "warn"] : t.s || t.b ? [phrase("진정 · 장벽"), "good"] : [phrase("중립"), "flat"]) },
  };
  const t = views[view];
  const verdict = (i: string) => t.v(meta(i));
  const goodL = list.filter((i) => verdict(i)[1] === "good");
  const badL = list.filter((i) => verdict(i)[1] === "bad");
  const warnL = list.filter((i) => verdict(i)[1] === "warn");
  const goodFor = activeLocale() === "en" ? `Ingredients that fit ${t.who}` : `${t.who}에 맞는 쓰임의 성분`;
  const watchFor = activeLocale() === "en" ? `Ingredients to check for ${t.who}` : `${t.who} 기준 주의할 성분`;
  const count = (n: number) => activeLocale() === "en" ? String(n) : `${n}개`;
  const neutralCount = list.length - goodL.length - warnL.length - badL.length;
  const tile = (h: string, n: string, body: string, bg: string) =>
    `<div style="box-sizing:border-box;background:${bg};border-radius:26px;padding:20px 24px;display:flex;flex-direction:column;gap:4px"><div style="font-size:22px;font-weight:700;color:#4A4F73">${h}</div><div style="font-size:40px;font-weight:700;line-height:1.2;color:#14194D">${n}</div><div style="font-size:22px;line-height:1.4;color:#14194D">${esc(body)}</div></div>`;
  const third = own ? badL : warnL;
  el(root, '[data-dyn="summary"]').innerHTML =
    tile(phrase("전성분"), count(list.length), phrase("등록된 표기"), "#F6F7FB") +
    tile(goodFor, count(goodL.length), goodL.map(phrase).join(" · ") || phrase("없어요"), "#DDF8EC") +
    tile(own ? phrase("꼭 피함") : phrase("주의할 성분"), count(third.length), third.map(phrase).join(" · ") || phrase("없어요"), "#FFE1E3") +
    tile(own ? phrase("주의 성분") : phrase("중립 성분"), count(own ? warnL.length : neutralCount), own ? warnL.map(phrase).join(" · ") || phrase("없어요") : phrase("특별한 표시가 없어요"), "#FFE8D6");
  const col = (h: string, l: string[]) =>
    `<div style="flex:1 1 400px;display:flex;flex-direction:column;gap:12px"><div style="font-size:26px;font-weight:700;color:#14194D">${h}</div><div style="display:flex;flex-wrap:wrap;gap:8px">${l.length ? l.map((i) => chip(i, short(i))).join("") : `<span style="font-size:22px;color:#4A4F73">${phrase("없어요")}</span>`}</div></div>`;
  el(root, '[data-dyn="skin"]').innerHTML = `<div style="${card}display:flex;flex-wrap:wrap;gap:20px">${col(goodFor, goodL)}${col(watchFor, badL.concat(warnL))}</div>`;
  const cell = "font-size:24px;line-height:1.45;color:#14194D;padding:14px 12px;border-top:1.5px solid #E4E6F0;";
  const th = "font-size:22px;font-weight:700;color:#4A4F73;padding:0 12px 12px;";
  const rows = list
    .map((i) => {
      const v = verdict(i);
      const where = mine.filter((m) => m.ing.includes(i));
      const w = i === WATER && mine.length ? (activeLocale() === "en" ? `${where.length} of my products` : `등록한 제품 ${where.length}개`) : where.length ? where.map((m) => `${esc(m.name)} (${phrase(m.mine ?? "")})`).join(" · ") : phrase("없음");
      return `<div style="${cell}font-weight:700">${esc(phrase(i))}</div><div style="${cell}">${phrase(meta(i).role)}</div><div style="${cell}">${pill(v[0], tone[v[1]]).replace("font-size:25px", "font-size:21px")}</div><div style="${cell}">${w}</div>`;
    })
    .join("");
  el(root, '[data-dyn="table"]').innerHTML =
    `<div style="${card}display:grid;grid-template-columns:1.1fr 1.3fr 1.5fr 2.2fr">${[phrase("성분"), phrase("목적"), (activeLocale() === "en" ? `${t.who} match` : `${t.who} 기준`), phrase("같은 성분이 든 내 제품")].map((h) => `<div style="${th}">${h}</div>`).join("")}${rows}</div>`;
}
