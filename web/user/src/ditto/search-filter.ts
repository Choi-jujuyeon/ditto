// 온보딩 검색 목록의 분류·브랜드 필터와 쪽 넘기기 (docs/04 3절 GET /products, GET /products/brands, docs/14).
// onb-wire.ts 의 검색 목록(떠 있는 목록)이 부른다. 사진으로 찾은 후보 목록에는 그리지 않는다.
import { t } from "@shared/i18n";
import type { components } from "../api-types";
import { api } from "../api";
import { getLocale } from "@shared/i18n";
import { categoryWord, productSearchParams, type Category } from "./data";

type S = components["schemas"];

/** 화면에 보이는 글자. [한국어, English]. 표시 언어에 따라 t() 로 고른다. 언어를 바꾸면 온보딩 화면이 다시 만들어져 필터 줄도 새 언어로 그려진다 */
export const COPY = {
  allCategories: ["분류 전체", "All categories"],
  allBrands: ["브랜드 전체", "All brands"],
  category: ["분류", "Category"],
  brand: ["브랜드", "Brand"],
  prev: ["이전", "Previous"],
  next: ["다음", "Next"],
  page: ["쪽", "Page"], // "2 / 5쪽", "Page 2 of 5"
  total: ["개", "products"], // "총 132개", "132 products"
  pageOf: ["{page} / {pages}쪽", "Page {page} of {pages}"],
  totalOf: ["총 {n}개", "{n} products"],
  none: ["조건에 맞는 제품이 없어요. 필터를 바꿔 보세요.", "No products match. Try changing the filters."],
} as const;

const say = (k: keyof typeof COPY, vars: Record<string, string | number> = {}) =>
  t(COPY[k][0], COPY[k][1]).replace(/\{(\w+)\}/g, (_, v: string) => String(vars[v] ?? ""));

/** 한 쪽에 보이는 제품 수 (떠 있는 목록의 높이에 맞춘 수) */
export const PAGE_SIZE = 6;
const CATEGORIES: Category[] = ["SUNSCREEN", "MOISTURIZER", "TREATMENT", "EYE_CARE", "MASK", "SERUM", "TONER", "CLEANSER"];

// 목록이 이미 쓰는 값만 쓴다(글자 색 #14194D·#4A4F73, 테두리 #E4E6F0, 둥근 모서리)
const SELECT = "flex: 1 1 0; min-width: 0; min-height: 44px; box-sizing: border-box; padding: 0 12px; border: 1.5px solid #E4E6F0; border-radius: 14px; background: #FFFFFF; color: #14194D; font-family: inherit; font-size: 21px";
const BTN = "min-height: 44px; box-sizing: border-box; padding: 0 16px; border: 1.5px solid #E4E6F0; border-radius: 22px; background: #FFFFFF; color: #14194D; font-family: inherit; font-size: 21px; font-weight: 700; cursor: pointer";

/**
 * 필터 줄과 쪽 넘기는 줄. onChange 는 필터나 쪽이 바뀌었을 때 목록을 다시 불러 달라는 뜻이다.
 * load(q) 로 지금 조건의 한 쪽을 불러오고, 목록을 그린 뒤 decorate(box) 로 두 줄을 붙인다.
 */
export function searchFilter(onChange: () => void) {
  let category = "";
  let brand = "";
  let page = 1;
  let lastQ: string | null = null;
  let brandKey: string | null = null;
  let brandSeq = 0;
  let loadSeq = 0;
  let total = 0;
  let host: HTMLElement | null = null;

  const bar = document.createElement("div");
  bar.style.cssText = "display: flex; gap: 8px; padding: 4px 6px 6px; flex-shrink: 0";
  const catSel = document.createElement("select");
  catSel.setAttribute("aria-label", say("category"));
  catSel.style.cssText = SELECT;
  catSel.add(new Option(say("allCategories"), ""));
  CATEGORIES.forEach((c) => catSel.add(new Option(categoryWord(c), c)));
  const brandSel = document.createElement("select");
  brandSel.setAttribute("aria-label", say("brand"));
  brandSel.style.cssText = SELECT;
  brandSel.add(new Option(say("allBrands"), ""));
  bar.append(catSel, brandSel);

  const pager = document.createElement("div");
  pager.style.cssText = "display: flex; align-items: center; gap: 10px; padding: 6px 6px 2px; flex-shrink: 0; font-size: 21px; color: #4A4F73";
  const prev = document.createElement("button");
  const next = document.createElement("button");
  [prev, next].forEach((b) => {
    b.type = "button";
    b.setAttribute("data-own", "");
    b.style.cssText = BTN;
  });
  prev.textContent = say("prev");
  next.textContent = say("next");
  const where = document.createElement("span");
  where.style.cssText = "font-weight: 700; color: #14194D";
  const count = document.createElement("span");
  count.style.cssText = "margin-left: auto";
  pager.append(prev, where, next, count);

  const open = () => Boolean(host && host.style.display !== "none" && bar.isConnected);
  const pages = () => Math.max(1, Math.ceil(total / PAGE_SIZE));

  catSel.addEventListener("change", () => {
    category = catSel.value;
    page = 1;
    onChange();
  });
  brandSel.addEventListener("change", () => {
    brand = brandSel.value;
    page = 1;
    onChange();
  });
  prev.addEventListener("click", () => {
    if (page <= 1) return;
    page -= 1;
    onChange();
  });
  next.addEventListener("click", () => {
    if (page >= pages()) return;
    page += 1;
    onChange();
  });

  const loadBrands = async (q: string) => {
    const mine = ++brandSeq;
    let res: S["BrandList"];
    try {
      res = await api.request<S["BrandList"]>(`/products/brands?${productSearchParams(q, category)}`);
    } catch {
      return; // 브랜드 목록을 못 불러오면 지금 목록을 그대로 둔다
    }
    if (mine !== brandSeq) return;
    while (brandSel.options.length > 1) brandSel.remove(1);
    res.items.forEach((b) => brandSel.add(new Option(`${b.name} (${b.count})`, b.name)));
    const kept = res.items.find((b) => b.name.toLowerCase() === brand.toLowerCase());
    if (brand && !kept) {
      brand = "";
      page = 1;
      brandSel.value = "";
      if (open()) onChange();
      return;
    }
    brandSel.value = kept ? kept.name : "";
  };

  return {
    /** 분류나 브랜드를 골랐는지. 고르지 않았을 때만 "찾지 못했어요" 대신 기본 목록을 보인다 */
    active: () => Boolean(category || brand),
    /** 지금 검색어와 필터와 쪽으로 제품 한 쪽을 불러온다. 검색어가 바뀌면 1쪽으로, 검색어나 분류가 바뀌면 브랜드 목록도 다시 부른다 */
    async load(q: string): Promise<S["ProductList"]> {
      if (q !== lastQ) page = 1;
      lastQ = q;
      const key = `${category}|${q}`;
      if (key !== brandKey) {
        brandKey = key;
        void loadBrands(q);
      }
      const mine = ++loadSeq;
      const sp = productSearchParams(q, category);
      sp.set("limit", String(PAGE_SIZE));
      sp.set("offset", String((page - 1) * PAGE_SIZE));
      if (brand) sp.set("brand", brand);
      try {
        const res = await api.request<S["ProductList"]>(`/products?${sp}`);
        if (mine === loadSeq) total = res.items.length ? res.total : 0;
        return res;
      } catch (e) {
        if (mine === loadSeq) total = 0;
        throw e;
      }
    },
    /** 그려 둔 목록(box: 맨 위 안내 줄 + 상품 줄)에 필터 줄과 쪽 넘기는 줄을 붙이고, 상품 줄 부분만 스크롤되게 한다 */
    decorate(box: HTMLElement) {
      host = box;
      const [note, ...rows] = [...box.children] as HTMLElement[];
      if (!note) return;
      const list = document.createElement("div");
      list.style.cssText = "flex: 1 1 auto; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 2px";
      if (rows.length) list.append(...rows);
      else {
        const none = document.createElement("div");
        none.style.cssText = "padding: 12px 14px; font-size: 21px; color: #4A4F73";
        none.textContent = say("none");
        list.append(none);
      }
      note.after(bar, list);
      catSel.value = category;
      if (total > 0) {
        prev.disabled = page <= 1;
        next.disabled = page >= pages();
        [prev, next].forEach((b) => (b.style.opacity = b.disabled ? "0.4" : "1"));
        where.textContent = say("pageOf", { page, pages: pages() });
        count.textContent = say("totalOf", { n: total });
        list.after(pager);
      } else pager.remove();
    },
  };
}
