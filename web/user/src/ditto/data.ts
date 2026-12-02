import { brandName, productName } from "../sample-copy";
// 디자인 화면(발라 보기, 성분 분석, 리포트, 온보딩)이 쓰는 서버 자료와 성분 사전.
// 상품과 전성분, 꼭 피하는 성분은 서버 자료다. 성분의 목적(보습, 진정 등)은 서버에 없어서 아래 사전으로 붙인다.
// 사전에 없는 성분은 "기타"로 둔다. 판단은 성분표를 비교한 추정이고 피부 반응을 말하지 않는다.
import { getLocale, ui as phrase } from "@shared/i18n";
import { img } from "@shared/ditto/runtime";
import { api } from "../api";
import type { components } from "../api-types";
import { productImage, sureAvoid } from "./twin-data";

type S = components["schemas"];
export type Category = S["ProductBrief"]["category"];

export type Meta = { role: string; m?: 1; b?: 1; s?: 1; h?: 1; x?: 1; c?: 1; o?: 1; oil?: 1; drying?: 1 };
export type Flag = Exclude<keyof Meta, "role">;
type Entry = Meta & { ko: string; group?: "fragrance" | "alcohol" };

// INCI 이름(소문자) -> 화면에 쓰는 이름과 목적
const INCI: Record<string, Entry> = {
  water: { ko: "정제수", role: "용제" },
  aqua: { ko: "정제수", role: "용제" },
  glycerin: { ko: "글리세린", role: "보습", m: 1 },
  "butylene glycol": { ko: "부틸렌글라이콜", role: "보습 보조" },
  "dipropylene glycol": { ko: "디프로필렌글라이콜", role: "보습 보조" },
  "propanediol": { ko: "프로판다이올", role: "보습 보조" },
  betaine: { ko: "베타인", role: "보습", m: 1 },
  "sodium hyaluronate": { ko: "히알루론산", role: "보습", m: 1 },
  "hyaluronic acid": { ko: "히알루론산", role: "보습", m: 1 },
  panthenol: { ko: "판테놀", role: "진정", s: 1 },
  allantoin: { ko: "알란토인", role: "진정", s: 1 },
  madecassoside: { ko: "마데카소사이드", role: "진정", s: 1 },
  "centella asiatica extract": { ko: "병풀추출물", role: "진정", s: 1 },
  "ceramide np": { ko: "세라마이드엔피", role: "장벽", b: 1 },
  "ceramide ap": { ko: "세라마이드에이피", role: "장벽", b: 1 },
  "ceramide eop": { ko: "세라마이드이오피", role: "장벽", b: 1 },
  cholesterol: { ko: "콜레스테롤", role: "장벽", b: 1 },
  squalane: { ko: "스쿠알란", role: "보습", m: 1, oil: 1 },
  "butyrospermum parkii (shea) butter": { ko: "시어버터", role: "보습 (막을 씌워요)", m: 1, h: 1, oil: 1 },
  "butyrospermum parkii butter": { ko: "시어버터", role: "보습 (막을 씌워요)", m: 1, h: 1, oil: 1 },
  "shea butter": { ko: "시어버터", role: "보습 (막을 씌워요)", m: 1, h: 1, oil: 1 },
  petrolatum: { ko: "페트롤라툼", role: "보습 (막을 씌워요)", m: 1, h: 1, oil: 1 },
  "mineral oil": { ko: "미네랄오일", role: "보습 (막을 씌워요)", h: 1, oil: 1 },
  dimethicone: { ko: "디메치콘", role: "사용감 (실리콘)", h: 1 },
  cyclopentasiloxane: { ko: "사이클로펜타실록산", role: "사용감 (실리콘)", h: 1 },
  niacinamide: { ko: "나이아신아마이드", role: "톤 · 피지 조절", o: 1 },
  "salicylic acid": { ko: "살리실산", role: "각질 · 피지 조절", o: 1 },
  silica: { ko: "실리카", role: "피지 흡착", o: 1 },
  carbomer: { ko: "카보머", role: "제형 (점도)" },
  arginine: { ko: "아르지닌", role: "산도 조절" },
  "1,2-hexanediol": { ko: "1,2-헥산다이올", role: "보존 보조" },
  ethylhexylglycerin: { ko: "에틸헥실글리세린", role: "보존 보조" },
  phenoxyethanol: { ko: "페녹시에탄올", role: "보존" },
  "disodium edta": { ko: "다이소듐이디티에이", role: "안정화" },
  tocopherol: { ko: "토코페롤", role: "산화 방지" },
  "titanium dioxide": { ko: "티타늄디옥사이드", role: "자외선 차단 · 커버" },
  "zinc oxide": { ko: "징크옥사이드", role: "자외선 차단" },
  fragrance: { ko: "향료", role: "향", c: 1, group: "fragrance" },
  parfum: { ko: "향료", role: "향", c: 1, group: "fragrance" },
  "fragrance (parfum)": { ko: "향료", role: "향", c: 1, group: "fragrance" },
  "parfum (fragrance)": { ko: "향료", role: "향", c: 1, group: "fragrance" },
  limonene: { ko: "리모넨", role: "향 · 알레르기 주의 성분", c: 1 },
  linalool: { ko: "리날룰", role: "향 · 알레르기 주의 성분", c: 1 },
  citronellol: { ko: "시트로넬올", role: "향 · 알레르기 주의 성분", c: 1 },
  geraniol: { ko: "제라니올", role: "향 · 알레르기 주의 성분", c: 1 },
  alcohol: { ko: "에탄올", role: "용제 · 건조할 수 있음", c: 1, drying: 1, group: "alcohol" },
  "alcohol denat.": { ko: "에탄올", role: "용제 · 건조할 수 있음", c: 1, drying: 1, group: "alcohol" },
  "alcohol denat": { ko: "에탄올", role: "용제 · 건조할 수 있음", c: 1, drying: 1, group: "alcohol" },
  ethanol: { ko: "에탄올", role: "용제 · 건조할 수 있음", c: 1, drying: 1, group: "alcohol" },
};
const BY_KO = new Map<string, Entry>(Object.values(INCI).map((e) => [e.ko, e]));
export const WATER = "정제수";

/** 화면 이름을 서버에 보낼 성분 이름으로. 향료 -> Fragrance */
export function inci(name: string): string {
  const key = Object.keys(INCI).find((k) => INCI[k].ko === name);
  return key ? key.replace(/[a-z]/g, (c) => c.toUpperCase()) : name;
}

// 내 Twin 이 꼭 피하는 성분 (화면에 쓰는 이름). 화면이 Twin 을 불러온 뒤 setAvoid 로 넣는다
let avoid = new Set<string>();

/** Twin 의 avoid_ingredient 값을 화면 이름으로 바꿔 기억한다. Fragrance 와 Parfum 은 같은 이름(향료)이 된다. */
export function setAvoid(values: string[]) {
  avoid = new Set(values.map(display));
}
export const avoided = () => [...avoid];

/** INCI 이름을 화면에 쓰는 이름으로. 사전에 없으면 그대로 둔다 */
export function display(inci: string): string {
  return INCI[inci.trim().toLowerCase()]?.ko ?? inci.trim();
}

/** 성분의 목적과 표시. 꼭 피하는 성분이면 x 가 붙는다 */
export function meta(name: string): Meta {
  const e = BY_KO.get(name);
  const base: Meta = e ? { ...e } : { role: "기타" };
  if (avoid.has(name)) {
    base.x = 1;
    delete base.c;
  }
  return base;
}
export const pick = (list: string[], k: Flag) => list.filter((i) => meta(i)[k]);

export type Prod = { id: string; name: string; full: string; brand: string; img: string; category: Category; label: string; sourceName?: string; sourceBrand?: string; ing: string[]; mine?: string };

const CATEGORY_WORDS: Record<Category, string> = {
  SUNSCREEN: "선크림", MOISTURIZER: "수분크림", TREATMENT: "트리트먼트", EYE_CARE: "아이크림", MASK: "마스크팩",
  SERUM: "세럼", TONER: "토너", CLEANSER: "클렌저", SET: "세트",
};
export const categoryWord = (c: Category) => phrase(CATEGORY_WORDS[c]);
export const briefImage = (c: Category) => img(productImage(c).id);

/** 전성분 글자를 성분 목록으로. "1,2-Hexanediol" 처럼 이름 안의 쉼표는 자르지 않는다 */
export function ingredients(full: string): string[] {
  const seen = new Set<string>();
  return full
    .split(/,\s+(?![^()]*\))/)
    .map((x) => display(x.replace(/\.$/, "")))
    .filter((x) => x && !seen.has(x) && seen.add(x));
}

/**
 * 화면에 쓰는 짧은 상품 이름. 카탈로그 이름에는 용량과 연도가 붙어 있어 길다("... · 1.7 oz/ 50 mL (2023)").
 * 첫 " · " 앞까지만 쓰고, 그래도 길면 줄인다. 디자인의 칸은 짧은 이름("A 수분크림")에 맞춰져 있다.
 */
export function label(name: string, max = 24): string {
  const base = name.split(" · ")[0].trim() || name;
  return base.length > max ? `${base.slice(0, max - 1).trimEnd()}…` : base;
}

/**
 * 좁은 칸의 제품 이름. 영어 이름은 길어서 끝이 잘리면 제품을 가르는 끝 글자(A, B)가 안 보인다.
 * 영어일 때는 끝의 짧은 낱말(3자 이하)을 남기고 가운데를 줄인다. 한국어는 label 과 같다.
 */
export function shortName(name: string, max: number): string {
  const base = name.split(" · ")[0].trim() || name;
  const last = base.match(/\s(\S{1,3})$/)?.[1];
  if (getLocale() !== "en" || base.length <= max || !last) return label(name, max);
  return `${base.slice(0, max - last.length - 2).trimEnd()}… ${last}`;
}

export function toProd(d: S["ProductDetail"], mine?: string): Prod {
  return {
    id: d.id,
    sourceName: d.name,
    sourceBrand: d.brand,
    name: label(productName(d)),
    full: productName(d),
    brand: `${brandName(d)} · ${categoryWord(d.category)}`,
    img: briefImage(d.category),
    category: d.category,
    label: d.dataLabel,
    ing: ingredients(d.fullIngredients || d.keyIngredients.join(", ")),
    mine,
  };
}


// Cached test results retain the source names so switches can redraw without creating a test.
export function presentProduct<P extends Prod>(p: P): P {
  if (!p.sourceName || !p.sourceBrand) return p;
  const original = { name: p.sourceName, brand: p.sourceBrand, dataLabel: p.label };
  return { ...p, name: label(productName(original)), full: productName(original), brand: `${brandName(original)} · ${categoryWord(p.category)}` };
}

export const getProduct = (id: string) => api.request<S["ProductDetail"]>(`/products/${encodeURIComponent(id)}`);
// 카탈로그의 상품 이름은 대부분 영어다. 한글 품목 이름으로 찾으면 그 품목으로 걸러 준다
const KO_CATEGORY: [string, Category][] = [["선크림", "SUNSCREEN"], ["자외선", "SUNSCREEN"], ["수분크림", "MOISTURIZER"], ["크림", "MOISTURIZER"], ["로션", "MOISTURIZER"], ["세럼", "SERUM"], ["에센스", "SERUM"], ["앰플", "SERUM"], ["토너", "TONER"], ["스킨", "TONER"], ["클렌", "CLEANSER"], ["마스크", "MASK"], ["팩", "MASK"], ["아이크림", "EYE_CARE"], ["트리트먼트", "TREATMENT"]];
export function productSearchParams(q: string, category = "") {
  const params = new URLSearchParams();
  const hit = category ? undefined : KO_CATEGORY.find(([word]) => q.includes(word));
  const term = hit ? q.replace(hit[0], "").trim() : q;
  const selected = category || hit?.[1];
  if (selected) params.set("category", selected);
  if (term) params.set("q", term);
  return params;
}

export const searchProducts = (q: string, limit = 8, offset = 0) => {
  const params = productSearchParams(q);
  params.set("limit", String(limit));
  if (offset) params.set("offset", String(offset));
  return api.request<S["ProductList"]>(`/products?${params}`);
};

// 발라 보기에서 고른 방법과 제품 두 개 (상품 id). 화면 사이에 전달한다
export type Pick = { mode: "layer" | "compare"; A: string; B: string };
const PICK_KEY = "ditto.pick";
export function getPick(): Partial<Pick> {
  try {
    return JSON.parse(window.localStorage.getItem(PICK_KEY) ?? "{}") ?? {};
  } catch {
    return {};
  }
}
export function savePick(p: Pick) {
  try {
    window.localStorage.setItem(PICK_KEY, JSON.stringify(p));
  } catch {
    /* 저장소를 못 쓰면 결과 화면은 기본 제품으로 보인다 */
  }
}

const STATUS_WORDS = { IN_USE: "쓰는 중", OWNED: "갖고만 있음", STOPPED: "그만 씀" } as const;

type ProductContext = { mine: Prod[]; twin: S["Twin"] };
export type TryData = ProductContext & { A: Prod; B: Prod };
export type IngredientData = ProductContext & { product: Prod };

export function setTwinAvoids(twin: S["Twin"]) {
  // 확인하지 않은 추정 기피 기준(confirmed, required 모두 아님)은 "꼭 피함"으로 세지 않는다
  setAvoid(twin.criteria.filter((c) => c.key === "avoid_ingredient" && sureAvoid(c)).flatMap((c) => (Array.isArray(c.value) ? c.value : [c.value]).map(String)));
}

async function loadProductContext(): Promise<ProductContext> {
  const [twin, routine] = await Promise.all([api.request<S["Twin"]>("/twin"), api.request<S["RoutineList"]>("/routine")]);
  const items = routine.items.filter((it) => it.product);
  const mine = await Promise.all(items.map(async (it) => toProd(await getProduct(it.product!.id), STATUS_WORDS[it.status])));
  return { twin, mine };
}

/** 고른 제품이 없으면 내 루틴의 첫 제품을 A, 내 제품이 아닌 카탈로그 첫 상품을 B 로 쓴다. */
export async function loadTryData(): Promise<TryData> {
  const { twin, mine } = await loadProductContext();
  setTwinAvoids(twin);
  const p = getPick();
  const load = async (id: string | undefined, fallback: () => Promise<string>) => {
    const own = mine.find((m) => m.id === id);
    if (own) return own;
    try {
      if (id) return toProd(await getProduct(id));
    } catch {
      /* 지워진 상품이면 기본 제품으로 */
    }
    const fid = await fallback();
    return mine.find((m) => m.id === fid) ?? toProd(await getProduct(fid));
  };
  const firstOther = async (not: string[]) => {
    const list = await searchProducts("", 20);
    const hit = list.items.find((x) => !not.includes(x.id) && x.category !== "SET") ?? list.items[0];
    if (!hit) throw new Error("상품이 없어요");
    return hit.id;
  };
  const A = await load(p.A, async () => mine[0]?.id ?? (await firstOther([])));
  const B = await load(p.B, () => firstOther([A.id, ...mine.map((m) => m.id)]));
  return { A, B, mine, twin };
}

export async function loadIngredientData(productId: string | null): Promise<IngredientData> {
  if (!productId) {
    const { B, mine, twin } = await loadTryData();
    return { product: B, mine, twin };
  }
  const [context, detail] = await Promise.all([loadProductContext(), getProduct(productId)]);
  return { ...context, product: toProd(detail) };
}
