// 관리자 디자인 화면(트렌드, 아이디어, 사전 테스트 4단계)을 서버 자료로 채운다.
// 트렌드와 아이디어: GET /admin/ditto/overview. 사전 테스트: /admin/launch-tests (출시 시뮬레이션).
// 디자인의 자리(글자, 막대)를 순서대로 찾아 값을 바꾸고, 자료가 없는 자리는 감춘다.
import type { Wire } from "@shared/ditto/runtime";
import { busy, inlineAdd, toast } from "@shared/ditto/wire";
import { getLocale, t, ui } from "@shared/i18n";
import { api } from "../api";
import type { components } from "../api-types";

type S = components["schemas"];
export type Launch = S["LaunchTest"];
type Share = { name: string; count: number; share: number };
export type Overview = {
  category: string | null;
  twins: { real: number; sample: number };
  criteria: number;
  products: number;
  ingredients: number;
  prefer: Share[];
  avoid: Share[];
  bySkinType: { skinType: string; twins: number; prefer: Share[] }[];
  ideas: { key: string; prefer: string[]; exclude: string[]; skinType: string | null; skinShare: number | null; preferShare: number; excludeShare: number | null }[];
};

// 보고 있는 제품 유형. 트렌드 화면의 "제품 유형"에서 고르고, 아이디어와 사전 테스트 화면이 같이 쓴다. 처음은 디자인의 예시(수분크림)다
type Category = S["ProductConcept"]["category"];
const CATEGORY_WORDS: Partial<Record<Category, string>> = { MOISTURIZER: "수분크림", SUNSCREEN: "선크림", SERUM: "세럼", TONER: "토너", TREATMENT: "트리트먼트" };
const CATEGORY_KEY = "ditto.category";
export const getCategory = (): Category => {
  const v = window.sessionStorage.getItem(CATEGORY_KEY) as Category | null;
  return v && CATEGORY_WORDS[v] ? v : "MOISTURIZER";
};
const categoryWord = () => ui(CATEGORY_WORDS[getCategory()] ?? "수분크림");
export const getOverview = () => api.request<Overview>(`/admin/ditto/overview?category=${getCategory()}`);
export const getTrends = () => api.request<S["Trends"]>(`/admin/trends?category=${getCategory()}`);

/** 누르면 바로 아래에 고르는 목록이 뜬다. 디자인의 알약 모양 선택 칸에 쓴다 */
function dropdown(el: HTMLElement, options: { value: string; label: string }[], current: string, onPick: (value: string) => void) {
  el.removeAttribute("data-toast");
  el.style.position = "relative";
  el.style.cursor = "pointer";
  el.setAttribute("aria-haspopup", "listbox");
  let list: HTMLElement | null = null;
  const close = () => {
    list?.remove();
    list = null;
  };
  el.addEventListener("click", (e) => {
    e.stopPropagation();
    if (list) return close();
    list = document.createElement("div");
    list.setAttribute("role", "listbox");
    list.style.cssText = "position:absolute;left:0;top:calc(100% + 8px);z-index:30;min-width:100%;box-sizing:border-box;background:#FFFFFF;border:1.5px solid #E4E6F0;box-shadow:0 14px 30px rgba(20,25,77,0.12);border-radius:20px;padding:8px;display:flex;flex-direction:column;gap:2px";
    options.forEach((o) => {
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("role", "option");
      b.setAttribute("data-own", "");
      b.setAttribute("aria-selected", o.value === current ? "true" : "false");
      b.textContent = ui(o.label);
      b.style.cssText = `text-align:left;white-space:nowrap;min-height:44px;padding:0 16px;border:none;border-radius:14px;font-family:inherit;font-size:21px;font-weight:700;color:#14194D;cursor:pointer;background:${o.value === current ? "#EEE5FF" : "#FFFFFF"}`;
      b.addEventListener("click", (ev) => {
        ev.stopPropagation();
        close();
        if (o.value !== current) onPick(o.value);
      });
      list!.appendChild(b);
    });
    el.appendChild(list);
    document.addEventListener("click", close, { once: true });
  });
}

const KO: Record<string, string> = {
  niacinamide: "나이아신아마이드", "centella asiatica extract": "병풀추출물", "sodium hyaluronate": "히알루론산", panthenol: "판테놀",
  "ceramide np": "세라마이드엔피", squalane: "스쿠알란", fragrance: "향료", alcohol: "에탄올", dimethicone: "디메치콘", glycerin: "글리세린",
};
export const ko = (name: string) => ui(KO[name.toLowerCase()] ?? name);
const EN = (name: string) => Object.keys(KO).find((k) => ui(KO[k]) === name || KO[k] === name)?.replace(/\b[a-z]/g, (c) => c.toUpperCase()) ?? name;
const SKIN_KO: Record<string, string> = { dry: "건성", combination: "복합성", oily: "지성", normal: "중성" };
const SKIN = new Proxy(SKIN_KO, { get: (map, key: string) => (map[key] === undefined ? undefined : ui(map[key])) });
const TEXTURE_KO: Record<string, string> = { light: "가벼운 제형", moist: "촉촉한 제형", rich: "진한 제형" };
const TEXTURE = new Proxy(TEXTURE_KO, { get: (map, key: string) => (map[key] === undefined ? undefined : ui(map[key])) });
const num = (n: number) => n.toLocaleString("en-US");
const jo = (w: string, a: string, b: string) => {
  const c = w.charCodeAt(w.length - 1);
  return w + (c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 !== 0 ? a : b);
};

const all = (root: Element) => [...root.querySelectorAll<HTMLElement>("div,span,b,p,h1")];
const leaves = (root: Element, test: (t: string) => boolean) => all(root).filter((e) => e.children.length === 0 && test((e.textContent ?? "").trim()));
const leaf = (root: Element, text: string) => leaves(root, (label) => label === ui(text))[0];
function swap(root: Element, original: [string, string][]) {
  // 영어 화면에서는 마크업의 글자도 번역되어 있으므로 원래 글자와 새 글자를 같은 표로 바꿔 맞춘다
  const pairs = original.map(([from, to]) => [ui(from), ui(to)]).filter(([from]) => from);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Node[] = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((n) => {
    let v = n.nodeValue ?? "";
    pairs.forEach((p, k) => (v = v.split(p[0]).join(`\u0001${k}\u0002`)));
    pairs.forEach((p, k) => (v = v.split(`\u0001${k}\u0002`).join(p[1])));
    if (v !== n.nodeValue) n.nodeValue = v;
  });
}
function vis(e: HTMLElement | null | undefined, on: boolean) {
  if (!e) return;
  if (e.dataset.d === undefined) e.dataset.d = e.style.display;
  e.style.display = on ? e.dataset.d : "none";
}
/** 퍼센트 글자와 같은 줄의 막대 너비를 같이 바꾼다. row 는 글자와 막대를 함께 품은 가장 가까운 조상이다 */
function setPct(e: HTMLElement, v: number, text = `${v}%`) {
  e.textContent = text;
  let row: HTMLElement | null = e.parentElement;
  for (let k = 0; row && k < 3; k += 1, row = row.parentElement) {
    const bars = [...row.querySelectorAll<HTMLElement>("div,span")].filter((d) => d.children.length === 0 && d.style.width.endsWith("%"));
    // 다른 줄의 막대까지 품은 조상이면 건드리지 않는다 (숫자만 있는 자리)
    if (leaves(row, (t) => /^\d+%?$/.test(t)).length > 1) break;
    if (bars.length) {
      bars.forEach((b) => (b.style.width = `${Math.max(0, Math.min(100, v))}%`));
      return row;
    }
  }
  return e.parentElement;
}
const pcts = (root: Element) => leaves(root, (t) => /^\d+%$/.test(t));
/** 제목 글자가 든 가장 가까운 카드(퍼센트 글자를 n개 이상 품은 조상) */
function cardOf(root: HTMLElement, title: string, n: number) {
  let e: HTMLElement | null = leaf(root, title) ?? null;
  while (e && e !== root && pcts(e).length < n) e = e.parentElement;
  return e && e !== root ? e : null;
}

// admin.html: 글로벌 성분 트렌드
export const wireTrends = (o: Overview): Wire => (root) => {
  const total = o.twins.real + o.twins.sample;
  const kpi = leaves(root, (t) => /^\d{1,3}(,\d{3})+$|^\d{3}$/.test(t)).slice(0, 4);
  [total, o.criteria, o.products, o.ingredients].forEach((v, k) => kpi[k] && (kpi[k].textContent = num(v)));
  swap(root, [
    ["미국 · 수분크림 사용", "수분크림 · 마케팅 집계에 동의한 Twin"],
    ["제품 사용 반응", "확인된 Twin 기준"],
    ["잘 맞아요 · 안 맞아요 기록", "사용자가 확인한 기준 수"],
    ["전성분 기준", "수분크림 카탈로그"],
    ["시장 + Twin 데이터", "선호·기피 기준에 나온 성분"],
    ["6개월 관심도 변화", "선호 기준으로 둔 Twin 비율"],
    ["사용자 Twin에서 '잘 맞아요'로 기록된 비율 (%)", "그 피부 타입의 Twin 가운데 이 성분을 선호 기준으로 둔 비율 (%)"],
    ["Twin에 '꼭 피함'으로 등록된 비율", "Twin에 기피 기준으로 등록된 비율"],
  ]);
  // 국가, 제품 유형, 기간을 고르는 칸. 제품 유형을 바꾸면 그 유형의 집계로 다시 불러온다
  const filters = [...root.querySelectorAll<HTMLElement>("[data-toast]")].filter((e) => (e.textContent ?? "").includes("▾"));
  if (filters[0]) dropdown(filters[0], [{ value: "US", label: "미국" }], "US", () => undefined);
  if (filters[1]) {
    dropdown(filters[1], Object.entries(CATEGORY_WORDS).map(([value, label]) => ({ value, label: label ?? value })), getCategory(), (v) => {
      window.sessionStorage.setItem(CATEGORY_KEY, v);
      window.sessionStorage.removeItem(IDEA_KEY);
      window.sessionStorage.removeItem(LAUNCH_KEY);
      window.location.reload();
    });
  }
  if (filters[2]) dropdown(filters[2], [{ value: "6m", label: "최근 6개월" }], "6m", () => undefined);
  swap(root, [["수분크림", categoryWord()]]);
  // 신제품 기회 성분 세 줄
  leaves(root, (t) => /^[+−-]\d+$/.test(t)).forEach((d, k) => {
    const s = o.prefer[k];
    const head = d.parentElement;
    if (!head) return;
    vis(head, Boolean(s));
    vis(head.nextElementSibling as HTMLElement | null, Boolean(s));
    if (!s) return;
    d.textContent = `${s.share}%`;
    const name = leaves(head, (t) => t !== "" && t !== d.textContent)[0];
    if (name) name.textContent = ko(s.name);
    const best = [...o.bySkinType].filter((r) => r.twins).sort((a, b) => b.prefer[k].share - a.prefer[k].share)[0];
    const note = head.nextElementSibling;
    if (note && note.children.length === 0) note.textContent = best
      ? t(`${SKIN[best.skinType] ?? best.skinType} Twin의 ${best.prefer[k].share}%가 선호 기준으로 뒀어요.`,
          `${best.prefer[k].share}% of Twins with ${best.skinType} skin prefer this ingredient.`)
      : t(`Twin ${s.count}명이 선호 기준으로 뒀어요.`, `${s.count} Twins listed this ingredient as a preference.`);
  });
  // 피부 타입 x 성분 표: 숫자 20칸, 가로 5개 성분, 세로 4개 피부 타입
  const title = leaf(root, "피부 타입별로 잘 맞은 성분");
  let card: HTMLElement | null = title ?? null;
  const cells = (e: Element) => leaves(e, (t) => /^\d{1,2}$/.test(t));
  while (card && card !== root && cells(card).length < 20) card = card.parentElement;
  if (title) title.textContent = ui("피부 타입별로 선호하는 성분");
  if (card && card !== root) {
    const cols = o.prefer.slice(0, 5);
    const heads = leaves(card, (t) => ["PDRN", "세라마이드", "판테놀", "나이아신아마이드", "향료"].map(ui).includes(t));
    heads.forEach((h, k) => (cols[k] ? (h.textContent = ko(cols[k].name)) : vis(h, false)));
    const rowHeads = leaves(card, (t) => ["건성", "복합성", "지성", "예민한 피부"].map(ui).includes(t));
    rowHeads.forEach((h, k) => o.bySkinType[k] && (h.textContent = ui(SKIN[o.bySkinType[k].skinType] ?? o.bySkinType[k].skinType)));
    let top = { v: -1, row: "", col: "" };
    cells(card).slice(0, 20).forEach((c, k) => {
      const r = o.bySkinType[Math.floor(k / 5)];
      const s = r?.prefer[k % 5];
      if (!r || !s) return vis(c, false);
      c.textContent = String(s.share);
      const box = c.style.background || c.style.backgroundColor ? c : (c.parentElement as HTMLElement);
      box.style.background = `rgba(123,97,255,${(0.12 + 0.88 * Math.min(1, s.share / 40)).toFixed(2)})`;
      c.style.color = s.share >= 18 ? "#FFFFFF" : "#14194D";
      if (s.share > top.v) top = { v: s.share, row: SKIN[r.skinType] ?? r.skinType, col: ko(s.name) };
    });
    const note = leaf(card, "예민한 피부는 판테놀 · 세라마이드에 반응이 좋고, 향료는 12%만 잘 맞았어요.");
    if (note) note.textContent = top.v >= 0
      ? t(`${top.row} Twin의 ${top.col} 선호가 ${top.v}%로 가장 높아요.`,
          `The highest share was for ${top.col}: ${top.v}% of Twins with ${ui(top.row).toLowerCase()} skin prefer it.`) : "";
  }
  // 피하는 성분 막대
  const avoidCard = cardOf(root, "사용자가 피하는 성분", 3);
  if (avoidCard) {
    pcts(avoidCard).forEach((p, k) => {
      const s = o.avoid[k];
      const row = setPct(p, s?.share ?? 0);
      vis(row, Boolean(s));
      const name = row && s ? leaves(row, (t) => t !== "" && !/^\d+%$/.test(t))[0] : null;
      if (name && s) name.textContent = ko(s.name);
    });
    const note = leaf(avoidCard, "무향 제품이 유리해요.");
    if (note) note.textContent = o.avoid[0] ? t(`가장 많이 피하는 성분은 ${jo(ko(o.avoid[0].name), "이에요", "예요")}.`, `Most avoided ingredient: ${ko(o.avoid[0].name)}.`) : "";
  }
};

/** 디자인의 예시 제품 유형(수분크림)을 고른 유형으로 바꾼다. 화면을 다 채운 뒤에 부른다 */
const retype = (root: HTMLElement) => swap(root, [["수분크림", categoryWord()]]);

export type IdeaPick = { name: string; prefer: string[]; exclude: string[] };
const IDEA_KEY = "ditto.idea";
const LAUNCH_KEY = "ditto.launch";
export const getLaunchId = () => window.sessionStorage.getItem(LAUNCH_KEY);
export const ideaName = (i: Overview["ideas"][number]) => t(
  `${ko(i.prefer[0])}${i.exclude[0] ? ` · ${ko(i.exclude[0])} 없는` : ""} ${categoryWord()}`,
  `${ko(i.prefer[0])} ${categoryWord().toLowerCase()}${i.exclude[0] ? ` without ${ko(i.exclude[0]).toLowerCase()}` : ""}`,
);

// admin-ideas.html: 집계에서 규칙으로 만든 아이디어 세 개
export const wireIdeasData = (o: Overview): Wire => (root) => {
  swap(root, [["대시보드 데이터로 Ditto가 뽑은 아이디어 3개예요. 테스트할 하나를 골라 주세요.", "대시보드의 집계에서 규칙으로 묶은 아이디어예요. 테스트할 하나를 골라 주세요."]]);
  const old: Record<string, { title: string; chips: string[]; target: string; basis: string[] }> = {
    a: { title: "장벽을 채우는 무향 수분크림", chips: ["PDRN", "세라마이드", "무향"], target: "건성 · 예민한 피부", basis: ["PDRN 관심도 6개월간 +18", "건성 Twin의 86%가 세라마이드에 잘 맞음", "향료를 피하는 사용자 46%"] },
    b: { title: "예민한 피부용 진정 크림", chips: ["판테놀", "세라마이드", "무향"], target: "예민한 피부", basis: ["예민한 피부 Twin의 83%가 판테놀에 잘 맞음", "향료는 12%만 잘 맞음"] },
    c: { title: "지성 피부용 가벼운 수분 젤", chips: ["나이아신아마이드", "판테놀"], target: "지성 · 복합성", basis: ["지성 Twin의 72%가 나이아신아마이드에 잘 맞음", "세라마이드는 49%로 낮음"] },
  };
  root.querySelectorAll<HTMLElement>("[data-hyp]").forEach((card) => {
    const key = card.getAttribute("data-hyp") ?? "";
    const i = o.ideas.find((x) => x.key === key);
    const was = old[key];
    vis(card, Boolean(i));
    if (!i || !was) return;
    const p0 = ko(i.prefer[0]);
    const ex = i.exclude[0] ? ko(i.exclude[0]) : null;
    const skin = i.skinType ? SKIN[i.skinType] ?? i.skinType : null;
    const facts = [
      t(`${p0} 선호 Twin ${i.preferShare}%`, `${i.preferShare}% of Twins prefer ${p0}`),
      skin ? t(`${skin} Twin의 ${i.skinShare}%가 ${p0} 선호`, `${i.skinShare}% of ${skin.toLowerCase()}-skin Twins prefer ${p0}`) : "",
      ex ? t(`${jo(ex, "을", "를")} 피하는 Twin ${i.excludeShare}%`, `${i.excludeShare}% of Twins avoid ${ex}`) : "",
    ].filter(Boolean);
    const use = was.basis.length === 3 ? facts : facts.slice(1).concat(facts.slice(0, 1)).slice(0, 2);
    const chips = [p0, i.prefer[1] ? ko(i.prefer[1]) : "", ex ? t(`${ex} 없음`, `${ex}-free`) : ""].filter(Boolean);
    swap(card, [
      [was.title, ideaName(i)],
      // 근거 문장을 먼저 바꾼다. 타깃 글자("예민한 피부")가 근거 문장 안에도 들어 있다
      ...was.basis.map((b, k): [string, string] => [b, use[k] ?? ""]),
      [was.target, skin ?? "전체"],
    ]);
    if ([was.title, ...was.basis].some((text) => (card.textContent ?? "").includes(ui(text)))) console.error("아이디어 화면에 디자인의 샘플 문구가 남았어요", key);
    was.chips.forEach((c, k) => {
      const e = leaves(card, (label) => label === ui(c))[0] ?? all(card).find((x) => [...x.childNodes].some((n) => n.nodeType === 3 && (n.nodeValue ?? "").trim() === ui(c)));
      if (!e) return;
      if (chips[k]) swap(e, [[c, chips[k]]]);
      else vis(e, false);
    });
  });
  retype(root);
  // 고른 아이디어를 다음 화면(STEP 1)으로 넘긴다
  root.querySelectorAll<HTMLAnchorElement>('a[href$="/test/1"]').forEach((a) =>
    a.addEventListener("click", () => {
      const key = root.querySelector('[data-hyp][aria-pressed="true"]')?.getAttribute("data-hyp") ?? "a";
      const i = o.ideas.find((x) => x.key === key) ?? o.ideas[0];
      if (i) window.sessionStorage.setItem(IDEA_KEY, JSON.stringify({ name: ideaName(i), prefer: i.prefer, exclude: i.exclude } satisfies IdeaPick));
    }),
  );
};

// admin-test-1.html: 고른 아이디어의 성분으로 출시 테스트를 만든다 (POST /admin/launch-tests)
export const wireStep1 = (o: Overview): Wire => (root, ctx) => {
  let idea: IdeaPick | null = null;
  try {
    idea = JSON.parse(window.sessionStorage.getItem(IDEA_KEY) ?? "null");
  } catch {
    idea = null;
  }
  const first = o.ideas[0];
  const pick: IdeaPick = idea ?? (first ? { name: ideaName(first), prefer: first.prefer, exclude: first.exclude } : { name: t(`새 ${categoryWord()}`, `New ${categoryWord().toLowerCase()}`), prefer: [], exclude: [] });
  swap(root, [
    ["고른 아이디어(Idea A)를 확인하고, 필요하면 고쳐 주세요.", t(`고른 아이디어(${pick.name})를 확인하고, 필요하면 고쳐 주세요.`, `Review the idea you chose (${pick.name}) and edit it if needed.`)],
    ["20~30대 · 건성 · 예민한 피부", "수분크림을 쓰거나 처음 사려는 Twin"],
    ["가상 소비자 1,000명 만들기", t(`대상 Twin ${num(o.twins.real + o.twins.sample)}명 불러오기`, `Load ${num(o.twins.real + o.twins.sample)} target Twins`)],
  ]);
  // 성분 칩: 아이디어의 성분에 기본 성분을 더한다. 빼기는 디자인의 공통 동작이 한다
  // 기본 성분도 같은 이름 함수(ko)를 거친다. 거치지 않으면 영어 화면에서 한국어 칩이 남고, 아이디어가 뺀 성분(향료)이 걸러지지 않는다
  const names = [...pick.prefer, "글리세린", "판테놀", "향료"].map(ko).filter((n, k, a) => a.indexOf(n) === k && !pick.exclude.map(ko).includes(n));
  const chips = [...root.querySelectorAll<HTMLElement>("[data-item]")];
  chips.forEach((c, k) => {
    const text = [...c.childNodes].find((n) => n.nodeType === 3 && (n.nodeValue ?? "").trim());
    if (!names[k]) return c.remove();
    if (text) text.nodeValue = names[k];
    c.querySelector("[data-remove]")?.setAttribute("aria-label", t(`${names[k]} 빼기`, `Remove ${names[k]}`));
  });
  retype(root);
  // 입력 칸: 처음에는 흐린 예시로 보이고, 누르면 값이 채워지면서 고칠 수 있게 된다
  const fields: [HTMLElement | null | undefined, string][] = [
    [leaf(root, "미국"), ui("미국")],
    [leaves(root, (t) => t === categoryWord()).find((e) => !e.closest("a,button,h1")), categoryWord()],
    [root.querySelector<HTMLElement>("[data-price]"), "$28"],
    [leaf(root, `${categoryWord()}을 쓰거나 처음 사려는 Twin`) ?? leaf(root, `${categoryWord()}를 쓰거나 처음 사려는 Twin`), t(`${jo(categoryWord(), "을", "를")} 쓰거나 처음 사려는 Twin`, `Twins who use or plan to buy a ${categoryWord().toLowerCase()}`)],
  ];
  fields.forEach(([el, value]) => {
    if (!el) return;
    const ink = el.style.color;
    el.textContent = t(`예: ${value}`, `e.g., ${value}`);
    el.style.color = "#9AA0BF";
    el.style.cursor = "text";
    el.style.outline = "none";
    el.setAttribute("role", "textbox");
    el.tabIndex = 0;
    const fill = () => {
      if (el.isContentEditable && el.dataset.filled) return;
      el.dataset.filled = "1";
      el.textContent = value;
      el.style.color = ink;
      el.contentEditable = "true";
      el.focus();
    };
    el.addEventListener("click", fill);
    el.addEventListener("focus", fill);
  });
  // "+ 성분 추가": 적은 성분을 칩으로 더한다
  const more = root.querySelector<HTMLElement>("[data-soon]");
  const chipTpl = chips.find((c) => c.isConnected);
  if (more && chipTpl) {
    inlineAdd(more, ui("성분 이름"), (name) => {
      const c = chipTpl.cloneNode(true) as HTMLElement;
      const text = [...c.childNodes].find((n) => n.nodeType === 3 && (n.nodeValue ?? "").trim());
      if (text) text.nodeValue = name;
      const x = c.querySelector<HTMLElement>("[data-remove]");
      x?.setAttribute("aria-label", t(`${name} 빼기`, `Remove ${name}`));
      x?.addEventListener("click", () => c.remove());
      more.insertAdjacentElement("beforebegin", c);
    });
  }
  let running = false;
  root.querySelectorAll<HTMLAnchorElement>('a[href$="/test/2"]').forEach((a) =>
    a.addEventListener("click", async (e) => {
      e.preventDefault();
      if (running) return;
      const key = [...root.querySelectorAll<HTMLElement>("[data-item]")].map((c) => EN(([...c.childNodes].find((n) => n.nodeType === 3 && (n.nodeValue ?? "").trim())?.nodeValue ?? "").trim())).filter(Boolean);
      if (!key.length) return toast(root, "성분을 하나 이상 남겨 주세요.");
      running = true;
      const release = busy(a, "테스트를 만드는 중이에요");
      try {
        // surveyPanelOnly=false: 설문 패널만이 아니라 조건에 맞는 Twin 전체를 본다 (디자인의 "가상 소비자" 흐름)
        // 가격은 화면의 칸에서 읽는다. 비우거나 숫자가 아니면 미정(null)으로 보낸다. 서버가 소비자 예산과 대조한다
        // 영어 예시의 "e.g.," 는 숫자로 읽지 않는다(한국어 "예: $28" 과 같게 읽는다)
        const typed = parseFloat((root.querySelector("[data-price]")?.textContent ?? "").replace(/^e\.g\.,?/i, "").replace(/[^0-9.]/g, ""));
        const body: S["CreateLaunchTestRequest"] = { concept: { name: pick.name, category: getCategory(), keyIngredients: key, priceUsd: Number.isFinite(typed) && typed > 0 ? typed : null }, surveyPanelOnly: false };
        const made = await api.request<Launch>("/admin/launch-tests", { body });
        window.sessionStorage.setItem(LAUNCH_KEY, made.id);
        ctx.go("/test/2"); // 화면이 바뀌므로 버튼은 되돌리지 않는다
      } catch {
        release();
        toast(root, "테스트를 만들지 못했어요. 잠시 뒤에 다시 해 주세요.");
      } finally {
        running = false;
      }
    }),
  );
};

const share = (l: Launch["result"], levels: string[]) => Math.round((l?.verdicts ?? []).filter((v) => levels.includes(v.level)).reduce((a, v) => a + v.share, 0) * 100);

// admin-test-2.html: 대상 Twin 의 구성. 실행하면 계획을 승인한다 (PLAN APPROVE)
export const wireStep2 = (o: Overview, t: S["Trends"], id: string): Wire => (root, ctx) => {
  const total = o.twins.real + o.twins.sample;
  swap(root, [
    ["타깃 시장을 닮은 가상 소비자가 준비됐어요.", "대상 조건에 맞는 Twin을 불러왔어요."],
    ["미국 · 20~30대 · 수분크림 소비자 기준", "수분크림을 쓰거나 처음 사려는 Twin · 마케팅 집계 동의"],
    ["1,000", num(total)],
    ["점 하나가 4명이에요.", "조건에 맞는 Twin을 모두 불러왔어요."],
    ["주요 고민", "선호 제형"],
  ]);
  retype(root);
  const ps = pcts(root);
  o.bySkinType.forEach((r, k) => {
    if (!ps[k]) return;
    const row = setPct(ps[k], Math.round((r.twins * 100) / (total || 1)));
    const name = row ? leaves(row, (x) => x !== "" && !/^\d+%$/.test(x))[0] : null;
    if (name) name.textContent = SKIN[r.skinType] ?? r.skinType;
  });
  ps.slice(4, 8).forEach((p, k) => {
    const v = t.texture[k];
    const row = setPct(p, v ? Math.round((v.count * 100) / (total || 1)) : 0);
    vis(row, Boolean(v));
    const name = row && v ? leaves(row, (x) => x !== "" && !/^\d+%$/.test(x))[0] : null;
    if (name && v) name.textContent = TEXTURE[v.value] ?? v.value;
  });
  let running = false;
  root.querySelectorAll<HTMLAnchorElement>('a[href$="/test/3"]').forEach((a) =>
    a.addEventListener("click", async (e) => {
      e.preventDefault();
      if (running) return;
      running = true;
      const release = busy(a, "평가하는 중이에요. 30초쯤 걸릴 수 있어요");
      try {
        const now = await api.request<Launch>(`/admin/launch-tests/${id}`);
        if (now.status === "WAITING_PLAN") await api.request<Launch>(`/admin/launch-tests/${id}/decision`, { body: { expectedVersion: now.decisions.length, stage: "PLAN", action: "APPROVE" } });
        ctx.go("/test/3"); // 화면이 바뀌므로 버튼은 되돌리지 않는다
      } catch {
        release();
        if (root) toast(root, "테스트를 실행하지 못했어요. 잠시 뒤에 다시 해 주세요.");
      } finally {
        running = false;
      }
    }),
  );
};

// admin-test-3.html: 평가 결과
export const wireStep3 = (l: Launch): Wire => (root) => {
  const r = l.result;
  if (!r) return;
  const ok = (x: { evaluated: number; low: number }) => (x.evaluated ? Math.round(((x.evaluated - x.low) * 100) / x.evaluated) : 0);
  const rows = [...r.bySkinType].sort((a, b) => ok(b) - ok(a));
  const bad = r.reasons.find((x) => x.key === "avoid_ingredient") ?? r.reasons[0];
  const good = l.plan.trendItems.find((x) => x.key === "prefer_ingredient" && x.selected);
  swap(root, [
    ["가상 소비자 1,000명은 이렇게 반응했어요.", t(`대상 Twin ${num(r.evaluated)}명을 이렇게 평가했어요.`, `Here is how ${num(r.evaluated)} target Twins rated it.`)],
    ["소비자 유형별 구매 의향", "피부 타입별 별로가 아닌 비율"],
    ["가상 소비자 1,000명 · 가격 $28 기준", t(`대상 Twin ${num(r.evaluated)}명 · 별로가 아닌 비율`, `${num(r.evaluated)} target Twins · Share not rated poor fit`)],
    ["예상 선호도", "잘 맞음 + 보통"],
    ["구매 의향", "잘 맞음"],
    ["부정 반응", "별로"],
    ["PDRN · 세라마이드로 장벽이 채워질 것 같아요", good ? t(`${ko(good.value)} 선호 기준과 맞아요`, `Matches the preference for ${ko(good.value)}`) : "선호 기준과 겹치는 성분이 없어요"],
    ["412명이 이렇게 답했어요", good ? t(`Twin ${num(good.count)}명의 선호 기준이에요`, `A preference for ${num(good.count)} Twins`) : ""],
    // 성분 이유만 값 이름을 쓴다. 예산(budget_usd, 값 over)이나 다른 열쇠의 값은 코드 값이라 문장에 넣지 않는다
    ["향료가 있어 예민한 피부에 걱정돼요", !bad ? "크게 걸린 이유가 없어요"
      : bad.key === "avoid_ingredient" ? t(`${ko(bad.value)} 기피 기준에 걸려요`, `Conflicts with the avoid preference for ${ko(bad.value)}`)
      : bad.key === "prefer_ingredient" ? t(`${ko(bad.value)} 선호 기준인데 빠져 있어요`, `${ko(bad.value)} is preferred but missing`)
      : bad.key === "budget_usd" ? t("예상 판매 가격이 예산을 넘어요", "The price is over their budget")
      : t("선호 기준과 달라요", "Differs from their preferences")],
    ["143명이 이렇게 답했어요", bad ? t(`Twin ${num(bad.count)}명이 이 이유로 별로였어요`, `${num(bad.count)} Twins rated it a poor fit for this reason`) : ""],
    ["가장 많이 좋아한 이유", "가장 많이 맞은 기준"],
    ["가장 많이 망설인 이유", "별로의 가장 큰 이유"],
  ]);
  const ps = pcts(root);
  ps.slice(0, 4).forEach((p, k) => {
    const x = rows[k];
    const row = setPct(p, x ? ok(x) : 0);
    vis(row, Boolean(x));
    const name = row && x ? leaves(row, (t) => t !== "" && !/^\d+%$/.test(t))[0] : null;
    if (name && x) name.textContent = SKIN[x.skinType] ?? x.skinType;
  });
  const note = leaves(root, (text) => /가장 낮아요|^Lowest for/.test(text))[0];
  if (note && rows.length) note.textContent = t(`${SKIN[rows[0].skinType] ?? rows[0].skinType}에서 가장 높고, ${SKIN[rows[rows.length - 1].skinType] ?? rows[rows.length - 1].skinType}에서 가장 낮아요.`,
    `Highest for ${(SKIN[rows[0].skinType] ?? rows[0].skinType).toLowerCase()} skin and lowest for ${(SKIN[rows[rows.length - 1].skinType] ?? rows[rows.length - 1].skinType).toLowerCase()} skin.`);
  [share(r, ["HIGH", "MEDIUM"]), share(r, ["HIGH"]), share(r, ["LOW"])].forEach((v, k) => ps[4 + k] && setPct(ps[4 + k], v));
};

// admin-test-4.html: 제안대로 고친 안을 같은 Twin 으로 다시 평가한 결과
export const wireStep4 = (l: Launch, confirm: () => Promise<void>): Wire => (root) => {
  const a = l.result;
  const b = l.revisedResult;
  if (!a || !b || !l.proposal) return;
  const word = (c: S["ConceptChange"]) => t(`${ko(c.value)} ${c.op === "REMOVE" ? "빼기" : c.op === "ADD" ? "넣기" : "로 바꾸기"}`,
    c.op === "REMOVE" ? `Remove ${ko(c.value)}` : c.op === "ADD" ? `Add ${ko(c.value)}` : `Change to ${ko(c.value)}`);
  const changes = l.proposal.changes.map(word);
  const d = (x: number, y: number, up: string, down: string) => (y === x ? "변화 없음"
    : t(`${Math.abs(y - x)}%p ${y > x ? up : down}`, `${y > x ? "Up" : "Down"} ${Math.abs(y - x)} pts`));
  const hi = [share(a, ["HIGH"]), share(b, ["HIGH"])];
  const lo = [share(a, ["LOW"]), share(b, ["LOW"])];
  const fit = [share(a, ["HIGH", "MEDIUM"]), share(b, ["HIGH", "MEDIUM"])];
  // 변경 칩 두 자리. 둘째 칩은 변경이 두 개 이상일 때만 보인다(변경이 없으면 첫 칩에 "바꿀 것이 없어요"만)
  const chips = [leaf(root, "PDRN → 베타글루칸"), leaf(root, "향료 제거")];
  vis(chips[1], Boolean(changes[1]));
  swap(root, [
    ["PDRN 원가가 너무 높아요. 향료 반응도 줄이고 싶어요.", "별로로 평가한 Twin을 줄이고 싶어요."],
    ["성분을 바꾸니 반응이 이렇게 달라졌어요.", "제안대로 고치니 평가가 이렇게 달라졌어요."],
    ["같은 가상 소비자 1,000명으로 다시 테스트했어요.", t(`같은 Twin ${num(a.evaluated)}명으로 다시 평가했어요.`, `Reassessed with the same ${num(a.evaluated)} Twins.`)],
    ["PDRN → 베타글루칸", changes[0] ?? "바꿀 것이 없어요"],
    ["향료 제거", changes[1] ?? ""],
    ["구매 의향", "잘 맞음"],
    ["부정 반응", "별로"],
    ["예상 원가 (A안 = 100)", "잘 맞음 + 보통"],
    ["8%p 높아짐", d(hi[0], hi[1], "높아짐", "낮아짐")],
    ["12%p 줄어듦", d(lo[0], lo[1], "늘어남", "줄어듦")],
    ["36% 절감", d(fit[0], fit[1], "높아짐", "낮아짐")],
  ]);
  const explain = leaf(root, "성분 두 가지를 바꿔 봤어요.");
  // 서버의 설명에 든 성분 이름을 화면 이름으로 바꾼다
  if (explain) {
    explain.textContent = koText(l.proposal.explanation);
    explain.title = explain.textContent;
    // 설명이 길어도 한 화면에 맞게 다섯 줄까지만 보인다
    // 영어는 문장이 길어 30px 다섯 줄에 다 들지 않는다. 같은 높이(약 210px) 안에서 21px 일곱 줄로 보인다. 그래도 넘치면 말줄임, 전체 문장은 title
    explain.style.cssText += getLocale() === "en"
      ? ";font-size:21px;line-height:1.4;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:7;overflow:hidden"
      : ";display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:5;overflow:hidden";
  }
  const ps = pcts(root);
  [hi[0], hi[1], lo[0], lo[1]].forEach((v, k) => ps[k] && setPct(ps[k], v));
  // 디자인의 원가 자리(100, 64)는 잘 맞음+보통 비율로 쓴다
  const cost = leaves(root, (t) => t === "100" || t === "64");
  cost.forEach((c, k) => setPct(c, fit[k] ?? 0));
  root.querySelectorAll<HTMLElement>("a,button").forEach((el) => {
    if ((el.textContent ?? "").trim().startsWith(ui("B안으로 출시 검토하기"))) {
      el.addEventListener("click", async (e) => {
        e.preventDefault();
        const release = busy(el, "확정하는 중이에요");
        try {
          await confirm();
          release();
          toast(root, "B안으로 확정했어요.");
          el.style.pointerEvents = "none";
          el.style.opacity = "0.6";
        } catch {
          release();
          toast(root, "확정하지 못했어요. 잠시 뒤에 다시 해 주세요.");
        }
      });
    }
  });
};

// 서버가 쓴 문장의 성분 이름(영어)을 화면 이름으로 바꾸고 조사를 맞춘다 (SurveyReport 등이 쓴다)
const PARTICLE: Record<string, [string, string]> = { 을: ["을", "를"], 를: ["을", "를"], 이: ["이", "가"], 가: ["이", "가"], 은: ["은", "는"], 는: ["은", "는"], 과: ["과", "와"], 와: ["과", "와"] };
export const koText = (text: string) =>
  getLocale() === "en" ? ui(text) : Object.keys(KO).reduce(
    (t, k) => t.replace(new RegExp(`${k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(을|를|이(?![에다고며라나])|가|은|는|과|와)?`, "gi"), (_, p?: string) => (p ? jo(KO[k], ...PARTICLE[p]) : KO[k])),
    text,
  );
