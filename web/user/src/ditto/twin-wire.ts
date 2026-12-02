import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 내 Twin 홈의 얼굴 카드·미니 리포트·최근 기록과 리포트 화면을 서버 자료로 채운다.
// 디자인의 자리(글자, 그림)를 순서대로 찾아 값을 바꾸고, 자료가 없는 자리는 감춘다.
import type { Wire } from "@shared/ditto/runtime";
import type { components } from "../api-types";
import { WATER, briefImage, categoryWord, meta, presentProduct, shortName, type Prod } from "./data";
import type { TwinView } from "./twin-data";
import { leaf, short, swap } from "./wire";

type S = components["schemas"];
const PRODUCT_IMG = /47c7fde7|dabb731a|f30a849a|7a273c24|bfafd58d/;
const productImgs = (root: HTMLElement) => [...root.querySelectorAll<HTMLImageElement>("img")].filter((im) => PRODUCT_IMG.test(im.getAttribute("src") ?? ""));
const leaves = (root: HTMLElement, test: (t: string) => boolean) =>
  [...root.querySelectorAll<HTMLElement>("div,span")].filter((e) => e.children.length === 0 && test((e.textContent ?? "").trim()));
const setImg = (im: HTMLImageElement, src: string) => {
  im.src = src;
  im.style.width = "auto";
  im.style.maxWidth = `${(parseInt(im.style.height, 10) || 44) * 1.9}px`;
};
/** 이름 글자와 꼬리표(안쪽 요소)가 같이 든 칩들 */
function pairs(root: HTMLElement) {
  return [...root.querySelectorAll<HTMLElement>("div,span")].filter(
    (e) => e.children.length >= 1 && e.children.length <= 2 && [...e.childNodes].some((n) => n.nodeType === 3 && (n.nodeValue ?? "").trim()) && [...e.children].some((c) => c.children.length === 0 && (c.textContent ?? "").trim()),
  );
}
function setPair(e: HTMLElement, name: string, tag: string) {
  const text = [...e.childNodes].find((n) => n.nodeType === 3 && (n.nodeValue ?? "").trim());
  if (text) text.nodeValue = phrase(name);
  const t = [...e.children].find((c) => c.children.length === 0 && (c.textContent ?? "").trim());
  if (t) t.textContent = phrase(tag);
}
/** 요소를 감추거나 원래대로 보인다. 디자인의 display(flex 등)를 잃지 않게 처음 값을 기억한다 */
function vis(e: HTMLElement, on: boolean) {
  if (e.dataset.d === undefined) e.dataset.d = e.style.display;
  e.style.display = on ? e.dataset.d : "none";
}
const helpful = (p: Prod) => p.ing.filter((i) => meta(i).m || meta(i).b || meta(i).s);

// twin.html 의 얼굴 카드 네 장과 미니 리포트
export const wireTwinRest = (view: TwinView, mine: { name: string; category: S["ProductBrief"]["category"] }[]): Wire => (root) => {
  swap(root, [
    ["T존 · 유분 적음", view.skinText || "아직 몰라요"],
    ["건성 추정 · AI", "피부 타입"],
    ["눈가 · 속당김", view.concerns.join(" · ") || "아직 없어요"],
    ["볼 · 건조함", view.prefers.join(" · ") || "아직 없어요"],
    ["턱 · 붉어짐 조금", view.avoids.join(" · ") || "없어요"],
    ["고민과 성분 분석으로 추정한 지금의 피부예요.", "내 Twin에 저장된 기준이에요."],
  ]);
  leaves(root, (t) => t === phrase("내 고민")).forEach((e, k) => {
    e.textContent = [phrase("내 고민"), activeLocale() === "en" ? "Works for me" : "잘 맞는 성분", phrase("꼭 피함")][k] ?? phrase("내 고민");
  });
  // 미니 리포트 세 줄: 내 제품
  const title = leaf(root, phrase("잘 맞았던 제품 리포트"));
  if (title) title.textContent = phrase("내 제품 리포트");
  const imgs = productImgs(root);
  const report = imgs.filter((im) => im.parentElement && leaves(im.parentElement, (t) => /^[123]$/.test(t)).length === 1);
  report.forEach((im, k) => {
    const row = im.parentElement!;
    const p = mine[k];
    vis(row, Boolean(p));
    if (!p) return;
    setImg(im, briefImage(p.category));
    const texts = leaves(row, (t) => t !== "" && !/^[123]$/.test(t));
    if (texts[0]) {
      texts[0].textContent = shortName(p.name, 14);
      texts[0].title = p.name;
      texts[0].style.cssText += `;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:190px${activeLocale() === "en" ? ";font-size:19px" : ""}`;
    }
    if (texts[1]) texts[1].textContent = categoryWord(p.category);
  });
  if (report[0]?.parentElement?.parentElement && !mine.length) report[0].parentElement.parentElement.style.display = "none";

};

// report.html: 내 제품의 성분으로 만든 리포트
export const wireReport = (view: TwinView, summary: string, mine: Prod[]): Wire => (root) => {
  mine = mine.map(presentProduct);
  const using = mine.filter((p) => p.mine !== "그만 씀");
  const stopped = mine.filter((p) => p.mine === "그만 씀");
  swap(root, [
    ["나에게 잘 맞았던 제품", "내 제품 리포트"],
    ["등록한 제품 4개의 성분으로 만든 리포트예요.", (activeLocale() === "en" ? `Based on the ingredient lists of ${mine.length} registered products.` : `등록한 제품 ${mine.length}개의 성분으로 만든 리포트예요.`)],
    ["보습·장벽 성분이 든 제품이 잘 맞았어요.", summary || "아직 요약이 없어요."],
    ["향료와 에탄올이 든 제품에서는 따가움과 붉어짐이 있었어요.", view.avoids.length ? (activeLocale() === "en" ? `Ingredients you avoid: ${view.avoids.map(phrase).join(', ')}` : `꼭 피하는 성분: ${view.avoids.join(", ")}`) : ""],
    ["건성 · 조금 예민함", view.skinText || "피부 타입 미정"],
    ["잘 맞았던 제품", "쓰고 있는 제품"],
    ["잘 맞은 제품에 자주 있던 성분", "내 제품에 자주 있던 성분"],
    ["안 맞았던 제품", stopped.length ? "그만 쓴 제품" : "꼭 피하는 성분"],
    ["의심되는 성분", stopped.length ? "이 제품에 든, 내가 피하는 성분" : "내 Twin 기준"],
  ]);
  leaves(root, (t) => t === phrase("AI 추론")).forEach((e) => (e.textContent = phrase("내 Twin 기준")));
  const imgs = productImgs(root);
  const chips = pairs(root);
  // 제품 카드 세 장 (그림 0~2, 칩 0~8)
  [0, 1, 2].forEach((k) => {
    const im = imgs[k];
    const card = im?.parentElement?.parentElement;
    if (!im || !card) return;
    const p = using[k];
    vis(card, Boolean(p));
    if (!p) return;
    setImg(im, p.img);
    const head = leaves(im.parentElement!, (t) => t !== "" && !/^[123]$/.test(t));
    if (head[0]) {
      head[0].textContent = shortName(p.name, 15);
      head[0].title = p.sourceName ?? p.name;
      head[0].style.cssText += ";overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:210px";
    }
    if (head[1]) head[1].textContent = phrase(p.mine ?? "");
    const good = helpful(p);
    const reason = [...card.children].find((c) => c.children.length === 0 && (c.textContent ?? "").trim()) as HTMLElement | undefined;
    if (reason) reason.textContent = good.length ? (activeLocale() === "en" ? `Contains ${good.length} ingredients commonly used for hydration, soothing, or barrier support.` : `보습·진정·장벽에 쓰이는 성분이 ${good.length}개 들어 있어요`) : phrase("성분표에서 표시할 성분을 찾지 못했어요");
    const list = [...good, ...p.ing.filter((i) => !good.includes(i) && i !== WATER)];
    chips.slice(k * 3, k * 3 + 3).forEach((c, j) => {
      vis(c, Boolean(list[j]));
      if (list[j]) setPair(c, list[j], short(list[j]));
    });
    // 막대(보습, 진정, 가벼움)는 근거가 될 자료가 없어서 감춘다. 칩 안의 "보습" 꼬리표는 건드리지 않는다
    ["보습", "진정", "가벼움"].map((word) => phrase(word)).forEach((word) => {
      [...card.querySelectorAll<HTMLElement>("*")]
        .filter((e) => e.children.length === 0 && (e.textContent ?? "").trim() === word)
        .forEach((leafEl) => {
          let row = leafEl;
          while (row.parentElement && row.parentElement !== card && (row.parentElement.textContent ?? "").trim() === word) row = row.parentElement;
          if (row !== leafEl) row.style.display = "none";
        });
    });
  });
  // 자주 있던 성분 (칩 9~15, "n / n" 일곱 줄)
  const counts = leaves(root, (t) => /^\d+ \/ \d+$/.test(t));
  const freq = new Map<string, number>();
  using.forEach((p) => p.ing.forEach((i) => i !== WATER && freq.set(i, (freq.get(i) ?? 0) + 1)));
  const rank = [...freq.entries()].sort((a, b) => b[1] - a[1] || Number(Boolean(meta(b[0]).m || meta(b[0]).s || meta(b[0]).b)) - Number(Boolean(meta(a[0]).m || meta(a[0]).s || meta(a[0]).b)));
  counts.forEach((c, k) => {
    const chipEl = chips[9 + k];
    let row: HTMLElement | null = c;
    while (row && chipEl && !row.contains(chipEl)) row = row.parentElement;
    const hit = rank[k];
    if (row) vis(row, Boolean(hit));
    if (!hit || !chipEl || !row) return;
    setPair(chipEl, hit[0], short(hit[0]));
    c.textContent = `${hit[1]} / ${using.length}`;
    row.querySelectorAll<HTMLElement>("div").forEach((d) => {
      if (d.style.width.endsWith("%") && d.children.length === 0) d.style.width = `${Math.round((hit[1] / using.length) * 100)}%`;
    });
  });
  // 그만 쓴 제품과 피하는 성분 (그림 3, 칩 16~18)
  const bad = stopped[0];
  const badImg = imgs[3];
  if (badImg) {
    if (bad) setImg(badImg, bad.img);
    else badImg.style.display = "none";
  }
  swap(root, [
    ["A 세럼", bad ? bad.name : "내 Twin이 꼭 피하는 성분이에요"],
    ["나이아신아마이드는 잘 맞은 A 쿠션에도 있어서 원인에서 뺐어요.", ""],
  ]);
  [phrase("따가웠어요"), phrase("붉어졌어요")].forEach((t) => {
    const e = leaf(root, t);
    if (e) e.style.display = "none";
  });
  const avoidHere = bad ? view.avoids.filter((_, k) => bad.ing.includes(view.avoidNames[k])) : view.avoids;
  chips.slice(16, 19).forEach((c, j) => {
    vis(c, Boolean(avoidHere[j]));
    if (avoidHere[j]) setPair(c, avoidHere[j], phrase("꼭 피함"));
  });
  // "리포트 저장": 인쇄 창을 열어 PDF 로 저장하게 한다
  root.querySelectorAll<HTMLElement>("[data-print]").forEach((b) => b.addEventListener("click", () => window.print()));
};
