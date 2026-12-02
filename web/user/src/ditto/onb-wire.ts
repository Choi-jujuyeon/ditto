import { t, ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 온보딩(잘 맞는 제품 -> 안 맞은 제품 -> 분석 -> 피부 타입 -> 고민 -> Twin 만들기)의 동작.
// 고른 제품과 답은 sessionStorage 에 두었다가 마지막에 POST /twin/bootstrap 으로 한 번에 보낸다.
// 서버는 잘 맞았던 제품만 받는다. 안 맞은 제품은 "거기에만 있던 성분"을 꼭 피할 성분 후보로 바꾸고, 이름과 느낌은 freeText 에 적어 보낸다.
import { brandName, productName } from "../sample-copy";
import type { Wire } from "@shared/ditto/runtime";
import { inlineAdd, toast, wireGroup } from "@shared/ditto/wire";
import { api } from "../api";
import type { components } from "../api-types";
import { WATER, briefImage, categoryWord, label, getProduct, inci, meta, searchProducts, toProd, presentProduct, type Prod } from "./data";
import { clearOnb, getOnb, setOnb, type Onb } from "./onboarding-draft";
import { searchFilter } from "./search-filter";
import { chip as fullChip, esc, jo, leaf, short, swap } from "./wire";

// 온보딩 화면은 한 화면 높이에 맞춰야 한다. 사전에 없는 긴 성분 이름은 줄여서 칩이 한 줄에 들어가게 한다
const chip = (i: string, note: string) => (i.length > 16 ? fullChip(`${i.slice(0, 15)}…`, note) : fullChip(i, note));

type S = components["schemas"];
type Kind = "good" | "bad";

/** 잘 맞은 제품 모두에 있는 성분, 안 맞은 제품에만 있는 성분, 둘 다에 있어서 뺀 성분 */
export function compare(o: Onb) {
  const goodAll = new Set(o.good.flatMap((p) => p.ing));
  const common = o.good.length ? o.good[0].ing.filter((i) => i !== WATER && o.good.every((p) => p.ing.includes(i))) : [];
  const badAll = [...new Set(o.bad.flatMap((p) => p.ing))];
  const badOnly = badAll.filter((i) => !goodAll.has(i) && i !== WATER);
  // 주의 표시가 있는 성분, 사전에 있는 성분, 그 밖의 성분 순서
  const flagged = (i: string) => (meta(i).x || meta(i).c ? 0 : meta(i).role !== "기타" ? 1 : 2);
  badOnly.sort((a, b) => flagged(a) - flagged(b));
  const cleared = badAll.filter((i) => goodAll.has(i) && i !== WATER);
  const care = [...goodAll].filter((i) => !common.includes(i) && (meta(i).m || meta(i).b || meta(i).s));
  return { common, badOnly, cleared, care };
}

/** 제목 글자가 든 묶음에서 제목 옆의 칩들을 list 로 바꾼다. 비면 묶음을 감춘다(hide) */
function setChips(root: HTMLElement, title: string, newTitle: string, list: string[], hide = true, max = 3) {
  const t = leaf(root, title);
  if (!t) return;
  let branch: HTMLElement = t;
  while (branch.parentElement && branch.parentElement.children.length < 2) branch = branch.parentElement;
  const box = branch.parentElement;
  if (!box) return;
  t.textContent = phrase(newTitle);
  [...box.children].forEach((c) => c !== branch && c.remove());
  box.insertAdjacentHTML("beforeend", list.slice(0, max).map((i) => chip(i, short(i))).join("") || `<span style="font-size:21px;color:#4A4F73">${phrase("아직 없어요")}</span>`);
  // 비면 상자째 감춘다: 칩 묶음만 감추면 흰 상자가 빈 채로 남는다
  let frame: HTMLElement = box;
  while (frame.parentElement && frame.parentElement.children.length === 1) frame = frame.parentElement;
  if (frame.dataset.d === undefined) frame.dataset.d = frame.style.display;
  frame.style.display = hide && !list.length ? "none" : frame.dataset.d;
  box.setAttribute("data-chips", "");
}

/** 온보딩 화면은 한 화면 높이에 맞아야 한다. 넘치면 칩을 뒤에서부터 하나씩 줄인다(묶음마다 하나는 남긴다) */
function fitPage(root: HTMLElement) {
  const over = () => document.documentElement.scrollHeight > window.innerHeight + 1;
  for (let guard = 0; guard < 12 && over(); guard += 1) {
    const rows = [...root.querySelectorAll<HTMLElement>("[data-chips]")].filter((r) => r.querySelectorAll(":scope > span").length > 1);
    const widest = rows.sort((a, b) => b.querySelectorAll(":scope > span").length - a.querySelectorAll(":scope > span").length)[0];
    if (!widest) return;
    [...widest.querySelectorAll(":scope > span")].pop()?.remove();
  }
}

/** 사진을 긴 변 1024px 이하 JPEG(품질 0.8)로 줄여 data URL 머리말 없는 base64 로. 못 줄이면 null */
async function shrinkPhoto(f: File): Promise<string | null> {
  const url = URL.createObjectURL(f);
  try {
    const img = new Image();
    await new Promise<void>((ok, fail) => {
      img.onload = () => ok();
      img.onerror = () => fail(new Error("image"));
      img.src = url;
    });
    const w0 = img.naturalWidth;
    const h0 = img.naturalHeight;
    if (!w0 || !h0) return null;
    const scale = Math.min(1, 1024 / Math.max(w0, h0));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(w0 * scale));
    canvas.height = Math.max(1, Math.round(h0 * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.fillStyle = "#FFFFFF"; // 투명한 부분이 검게 되지 않게
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    const data = canvas.toDataURL("image/jpeg", 0.8);
    const b64 = data.startsWith("data:image/jpeg;base64,") ? data.slice("data:image/jpeg;base64,".length) : "";
    return b64 || null;
  } catch {
    return null;
  } finally {
    URL.revokeObjectURL(url);
  }
}

const ROW = "display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 6px 12px; border-radius: 14px";
const ADD = "display: inline-flex; align-items: center; gap: 6px; min-height: 44px; box-sizing: border-box; padding: 0 16px; border-radius: 22px; background: #14194D; color: #FFFFFF; border: none; font-family: inherit; font-size: 22px; font-weight: 700; cursor: pointer";

// onboarding-good, onboarding-bad: 상품을 검색해 넣고 뺀다
export const wireProducts = (kind: Kind): Wire => (root) => {
  const aside = root.querySelector<HTMLElement>("aside");
  const section = root.querySelector<HTMLElement>('[data-onboarding-search]');
  const input = root.querySelector<HTMLInputElement>("#ps");
  const tpl = aside?.querySelector<HTMLElement>("[data-remove]")?.closest<HTMLElement>(".rise");
  if (!aside || !section || !input || !tpl?.parentElement) return;
  input.value = "";
  // "사진으로 찾기"는 사진을 고르게 하고(아래 picker), "직접 입력"은 검색 칸으로 보낸다
  const picker = document.createElement("input");
  picker.type = "file";
  picker.accept = "image/*";
  picker.style.display = "none";
  section.appendChild(picker);
  let reading = false; // 사진을 읽는 동안에는 다시 고르지 못한다
  const photoBtns: HTMLButtonElement[] = [];
  section.querySelectorAll<HTMLButtonElement>("[data-soon]").forEach((b) => {
    const photo = b.hasAttribute("data-photo");
    if (photo) photoBtns.push(b);
    b.addEventListener("click", () => {
      if (!photo) return input.focus();
      if (reading) return;
      picker.value = ""; // 같은 사진을 다시 골라도 change 가 오게
      picker.click();
    });
  });

  // 검색 결과 상자: 디자인의 상자를 쓰고, 없는 화면(안 맞은 제품)에는 같은 모양으로 만든다
  // 검색 결과는 검색 칸 아래에 떠 있는 목록이다. 디자인의 한 줄짜리 결과 상자는 실제 목록을 담기에 좁아서 뺐다
  leaf(section, "'A 수' 검색 결과 · 전성분은 [성분 데이터 출처]에서 불러와요")?.parentElement?.remove();
  const results = document.createElement("div");
  results.style.cssText = "position: absolute; left: 0; right: 0; top: 100%; margin-top: 8px; z-index: 20; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 18px 40px rgba(20,25,77,0.16); border-radius: 24px; padding: 10px; display: none; flex-direction: column; gap: 2px; max-height: 420px; overflow-y: auto";
  section.style.position = "relative";
  section.style.zIndex = "5";
  section.appendChild(results);
  const box = results;
  const filter = searchFilter(() => search()); // 분류·브랜드 필터와 쪽 넘기기 (search-filter.ts)

  // 등록한 제품 카드: 디자인의 첫 카드를 본으로 삼는다
  const cards = tpl.parentElement;
  const mark = document.createComment("cards");
  cards.insertBefore(mark, tpl);
  const tplName = (tpl.querySelector("[data-remove]")?.getAttribute("aria-label") ?? "").replace(/^Remove | 빼기$/g, "");
  cards.querySelectorAll("[data-remove]").forEach((b) => b.closest(".rise")?.remove());

  const paintAside = () => {
    const o = getOnb();
    const items = o[kind].map(presentProduct);
    const count = [...aside.querySelectorAll("span")].find((s) => /^(?:\d+개|\d+(?: products?)?)$/.test((s.textContent ?? "").trim()));
    if (count) count.textContent = (activeLocale() === "en" ? String(items.length) : `${items.length}개`);
    swap(aside, items.length >= 2 ? [["2개 이상이면 더 정확해요", "2개 이상이라 더 정확해요"]] : [["2개 이상이라 더 정확해요", "2개 이상이면 더 정확해요"]]); // 검사 제외: 화면이 스스로 쓴 글자를 다시 찾는 줄
    const c = compare(o);
    if (kind === "good") {
      const t = leaf(aside, "세 제품에 모두 들어 있는 성분") ? phrase("세 제품에 모두 들어 있는 성분") : [...aside.querySelectorAll<HTMLElement>("div,span")].find((e) => e.children.length === 0 && /(?:모두 들어 있는 성분$|^Ingredients in all )/.test((e.textContent ?? "").trim()))?.textContent?.trim();
      if (t) setChips(aside, t, (activeLocale() === "en" ? `Ingredients in all ${items.length} products` : `${items.length}개 제품에 모두 들어 있는 성분`), items.length >= 2 ? c.common : []);
    } else {
      setChips(aside, "안 맞은 제품에만 들어 있는 성분", "안 맞은 제품에만 들어 있는 성분", c.badOnly);
    }
    cards.querySelectorAll("[data-card]").forEach((x) => x.remove());
    items.forEach((p) => {
      const card = tpl.cloneNode(true) as HTMLElement;
      card.setAttribute("data-card", p.id);
      card.style.animation = "none";
      card.querySelector("img")?.setAttribute("src", p.img);
      const img = card.querySelector<HTMLElement>("img");
      if (img) {
        img.style.width = "auto";
        img.style.maxWidth = "90px";
      }
      const name = leaf(card, tplName);
      if (name) {
        name.textContent = p.name;
        name.title = p.sourceName ?? p.name;
        name.style.cssText += ";white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:" + (kind === "good" ? "300px" : "380px");
      }
      const sample = leaf(card, "샘플");
      if (sample) sample.style.display = p.label === "SAMPLE" ? "" : "none";
      if (kind === "good") {
        const line = [...card.querySelectorAll<HTMLElement>("div")].find((e) => e.children.length === 0 && (e.textContent ?? "").includes(" · "));
        if (line) line.textContent = p.ing.filter((i) => i !== WATER).slice(0, 4).map(phrase).join(" · ");
      } else {
        const brand = [...card.querySelectorAll<HTMLElement>("div")].find((e) => e !== name && e.children.length === 0 && (e.textContent ?? "").includes(" · "));
        if (brand) brand.textContent = p.brand;
        // 성분 칩 묶음: 칩이 세 개 이상 나란히 있는 곳
        const chips = [...card.querySelectorAll<HTMLElement>("div")].find((e) => e.children.length >= 3 && [...e.children].every((x) => x.tagName === "SPAN"));
        if (chips) {
          const only = c.badOnly.filter((i) => p.ing.includes(i));
          chips.setAttribute("data-chips", "");
          chips.innerHTML = [...only, ...p.ing.filter((i) => !only.includes(i) && i !== WATER)].slice(0, 3).map((i) => chip(i, "")).join("");
        }
      }
      card.querySelectorAll("[aria-label]").forEach((e) => e.setAttribute("aria-label", (e.getAttribute("aria-label") ?? "").replace(tplName, p.name)));
      // 카드 안의 고르는 버튼은 여기서 붙인다 (공통 동작은 화면이 처음 그려질 때만 붙는다)
      const groups = new Map<HTMLElement, HTMLButtonElement[]>();
      card.querySelectorAll("button").forEach((b) => {
        b.setAttribute("data-own", "");
        if (b.hasAttribute("data-remove") || b.hasAttribute("data-reaction") || !b.parentElement) return;
        groups.set(b.parentElement, [...(groups.get(b.parentElement) ?? []), b]);
      });
      groups.forEach(buttons => wireGroup(root, buttons));
      card.querySelectorAll<HTMLButtonElement>("button[data-reaction]").forEach(button => {
        const reaction = button.dataset.reaction!;
        button.ariaPressed = String(p.reactions?.includes(reaction) ?? false);
        button.addEventListener("click", () => {
          const draft = getOnb();
          const product = draft.bad.find(item => item.id === p.id);
          if (draft.owner !== o.owner || !product) return;
          const selected = product.reactions ?? [];
          const adding = !selected.includes(reaction);
          product.reactions = adding ? [...selected, reaction] : selected.filter(value => value !== reaction);
          setOnb(draft);
          button.ariaPressed = String(adding);
        });
      });
      const remove = card.querySelector<HTMLElement>("[data-remove]");
      remove?.removeAttribute("data-remove");
      remove?.addEventListener("click", (e) => {
        e.stopPropagation();
        const now = getOnb();
        now[kind] = now[kind].filter((x) => x.id !== p.id);
        setOnb(now);
        paintAside();
      });
      cards.insertBefore(card, mark);
    });
    fitPage(root);
  };

  const add = async (brief: S["ProductBrief"]) => {
    const o = getOnb();
    if (o.good.concat(o.bad).some((x) => x.id === brief.id)) return toast(root, phrase("이미 넣은 제품이에요."));
    if (kind === "good" && o.good.length >= 3) return toast(root, phrase("잘 맞는 제품은 세 개까지 넣을 수 있어요."));
    try {
      const product = toProd(await getProduct(brief.id));
      const current = getOnb();
      if (!root.isConnected || current.owner !== o.owner) return;
      if (current.good.concat(current.bad).some(p => p.id === brief.id) || (kind === "good" && current.good.length >= 3)) return;
      current[kind].push(product);
      setOnb(current);
      paintAside();
      input.value = "";
      close();
    } catch {
      toast(root, phrase("제품 정보를 불러오지 못했어요. 다시 해 주세요."));
    }
  };

  let seq = 0;
  const search = async () => {
    const q = input.value.trim();
    const mine = ++seq;
    let items: S["ProductBrief"][] = [];
    try {
      items = (await filter.load(q)).items.filter((p) => p.category !== "SET");
    } catch {
      /* 아래에서 빈 결과로 보인다 */
    }
    if (mine !== seq) return;
    // 찾는 제품이 없으면 그 사실을 알리고 고를 수 있는 제품을 보여 준다
    let note = q ? (activeLocale() === "en" ? `Results for “${esc(q)}”` : `'${esc(q)}' 검색 결과`) : phrase("이름이나 브랜드로 검색하거나 아래에서 골라 주세요");
    if (q && !items.length && !filter.active()) {
      note = (activeLocale() === "en" ? `We couldn’t find a product matching “${esc(q)}”. Choose one below.` : `'${esc(q)}'에 맞는 제품을 찾지 못했어요. 아래에서 골라 보세요`);
      try {
        items = (await searchProducts("", 6)).items.filter((p) => p.category !== "SET");
      } catch {
        /* 목록 없이 안내만 보인다 */
      }
      if (mine !== seq) return;
    }
    paint(note, items, Boolean(q));
    filter.decorate(box);
  };
  /** 목록을 열고 맨 위 줄(note, 이미 esc 한 글)과 상품 줄을 그린다. 상품 줄 모양은 검색과 사진이 같다 */
  const paint = (note: string, items: S["ProductBrief"][], first: boolean) => {
    box.innerHTML =
      `<div style="padding: 8px 14px 6px; font-size: 21px; font-weight: 700; color: #4A4F73">${note}</div>` +
      items
        .map(
          (p, i) =>
            `<div style="${ROW}${i === 0 && first ? "; background: #E1F0FF" : ""}"><img src="${briefImage(p.category)}" alt="" aria-hidden="true" style="flex-shrink: 0; height: 40px; max-width: 70px"><div style="flex: 1; min-width: 0"><div style="font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">${esc(label(productName(p), 34))}</div><div style="font-size: 21px; line-height: 1.5; color: #4A4F73">${esc(brandName(p))} · ${categoryWord(p.category)}</div></div><button type="button" data-own="" data-add="${i}" class="cta" style="${ADD}">${phrase("+ 추가")}</button></div>`,
        )
        .join("");
    box.style.display = "flex";
    box.querySelectorAll<HTMLElement>("[data-add]").forEach((b) => b.addEventListener("click", () => add(items[Number(b.getAttribute("data-add"))])));
  };
  const close = () => {
    seq += 1; // 늦게 온 응답이 다시 열지 않게
    box.style.display = "none";
  };
  // 사진으로 찾기: 사진을 줄여 POST /products/identify 로 보내고, 서버가 사진에서 찾은 후보를 검색 결과와 같은 목록에 보인다.
  // 고르는 것은 사용자다(자동으로 넣지 않는다). seq 를 나눠 써서 늦게 온 검색 응답과 사진 응답이 서로의 목록을 덮지 않는다
  picker.addEventListener("change", async () => {
    const f = picker.files?.[0];
    if (!f || reading) return;
    reading = true;
    photoBtns.forEach((b) => (b.disabled = true));
    try {
      const imageBase64 = await shrinkPhoto(f);
      if (!imageBase64) return toast(root, phrase("이 사진은 읽을 수 없어요. 다른 사진으로 해 주세요."));
      input.value = "";
      const mine = ++seq;
      paint(phrase("사진을 읽고 있어요. 몇 초 걸려요."), [], false);
      try {
        const res = await api.request<S["ProductIdentifyOut"]>("/products/identify", { body: { imageBase64, mimeType: "image/jpeg" } });
        if (mine !== seq) return;
        const items = res.candidates.filter((p) => p.category !== "SET");
        const read = [res.read.brand, res.read.name].map((t) => (t ?? "").trim()).filter(Boolean).join(" ");
        const note = items.length
          ? read
            ? (activeLocale() === "en" ? `Name read from the photo: ${esc(read)} · Choose the matching product` : `사진에서 읽은 이름: ${esc(read)} · 맞는 제품을 골라 주세요`)
            : phrase("사진에서 읽은 글자로 찾았어요 · 맞는 제품을 골라 주세요")
          : read
            ? (activeLocale() === "en" ? `We couldn’t find “${esc(read)}” in our catalog. Try searching by name.` : `'${esc(read)}'은 등록된 상품에서 찾지 못했어요. 이름으로 검색해 보세요.`)
            : phrase("사진에서 이름을 읽지 못했어요. 이름으로 검색해 보세요.");
        paint(note, items, false);
      } catch {
        if (mine === seq) close();
        toast(root, phrase("사진을 읽지 못했어요. 잠시 뒤에 다시 해 주세요."));
      }
    } finally {
      reading = false;
      photoBtns.forEach((b) => (b.disabled = false));
    }
  });
  input.addEventListener("focus", () => search());
  input.addEventListener("click", () => box.style.display === "none" && search());
  input.addEventListener("keydown", (e) => e.key === "Escape" && close());
  document.addEventListener("click", (e) => {
    if (!section.isConnected || section.contains(e.target as Node)) return;
    close();
  });
  let timer = 0;
  input.addEventListener("input", () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(search, 250);
  });

  // 잘 맞는 제품이 없으면 다음으로 가지 않는다
  if (kind === "good") {
    root.querySelectorAll<HTMLAnchorElement>('a[href$="/onboarding/bad"]').forEach((a) =>
      a.addEventListener("click", (e) => {
        if (getOnb().good.length) return;
        e.preventDefault();
        toast(root, phrase("잘 맞는 제품을 하나 이상 넣어 주세요."));
      }),
    );
  }
  paintAside();
};

const SKINS = ["dry", "oily", "combination", ""];

export const restoreSkinChoice: Wire = root => {
  const buttons = [...root.querySelectorAll<HTMLButtonElement>("[data-skin-options] button.rise")];
  const saved = getOnb().skin;
  if (saved !== undefined) buttons[SKINS.indexOf(saved)]?.click();
  buttons.forEach((button, index) => button.addEventListener("click", () => {
    const progress = getOnb();
    progress.skin = SKINS[index];
    setOnb(progress);
  }));
};

// onboarding-skin: 성분 비교를 보여 주고 피부 타입을 고르게 한다. 피부 타입은 추정하지 않는다
export const wireSkin: Wire = (root) => {
  const o = getOnb();
  const c = compare(o);
  swap(root, [
    ["건성에 가깝고 조금 예민한", "제품들의 성분을 비교했어요."],
    ["피부 같아요. 맞나요?", "피부 타입을 골라 주세요."],
    ["AI 추론 · 확인해 주세요", "성분표 비교 · 확인해 주세요"],
    ["맞아요", "건성이에요"],
    ["건성 · 조금 예민함", "세안 뒤에 당겨요"],
    ["Ditto 추정대로 할게요", "나중에 정할게요"],
  ]);
  setChips(root, "잘 맞은 제품 3개에 모두 있었어요", (activeLocale() === "en" ? `Found in all ${o.good.length} products you liked` : `잘 맞은 제품 ${o.good.length}개에 모두 있었어요`), c.common, false);
  setChips(root, "보습·장벽 성분도 자주 보였어요", "보습·진정·장벽에 쓰이는 성분도 있었어요", c.care, false);
  setChips(root, "안 맞은 제품에만 있었어요", "안 맞은 제품에만 있었어요", c.badOnly, false);
  const note = leaf(root, "나이아신아마이드와 글리세린은 잘 맞은 제품에도 있어서 원인에서 뺐어요.");
  if (note) {
    const two = c.cleared.slice(0, 2);
    note.textContent = two.length ? (activeLocale() === "en" ? `${two.map(phrase).join(', ')} also appeared in products you liked, so we left them off this list.` : `${jo(two.join(", "), "은", "는")} 잘 맞은 제품에도 있어서 뺐어요.`) : "";
  }
  const buttons = [...root.querySelectorAll<HTMLElement>('[data-skin-options] button.rise')];
  root.querySelectorAll<HTMLAnchorElement>('a[href$="/onboarding/concern"]').forEach((a) =>
    a.addEventListener("click", () => {
      const k = buttons.findIndex((b) => b.getAttribute("data-on") === "1");
      const now = getOnb();
      now.skin = SKINS[k] || undefined;
      setOnb(now);
    }),
  );
};

// onboarding-concern: 고민, 꼭 피할 성분, 한마디를 모아 Twin 을 만든다
export const wireConcern = (create: (body: S["BootstrapRequest"]) => void): Wire => (root) => {
  const o = getOnb();
  const c = compare(o);
  // 고민 칩 여덟 개는 네 개씩 두 줄로 나눈다 (한 개만 아랫줄로 떨어지지 않게)
  const chips = [...root.querySelectorAll<HTMLElement>('[data-concern-options] button')].filter((b) => !b.hasAttribute("data-soon"));
  const row = chips[0]?.parentElement;
  if (row && chips.length === 8 && chips.every((c) => c.parentElement === row)) {
    const br = document.createElement("span");
    br.style.cssText = "flex-basis:100%;height:0";
    row.insertBefore(br, chips[4]);
  }
  const free = root.querySelector<HTMLTextAreaElement>("#free");
  // 꼭 피할 성분 후보: 안 맞은 제품에만 있던 성분. 주의 표시가 있는 것은 미리 골라 둔다
  const firstBox = root.querySelector<HTMLInputElement>('input[type="checkbox"]');
  const avoidRow = firstBox?.parentElement;
  const rows = avoidRow?.parentElement;
  if (avoidRow && rows) {
    const row = avoidRow;
    const tplName = firstBox.id.replace(/^av/, "");
    const tplNote = [...row.querySelectorAll<HTMLElement>("div,span")].find((e) => e.children.length === 0 && (e.textContent ?? "").trim() && (e.textContent ?? "").trim() !== tplName)?.textContent?.trim();
    const mark = document.createComment("avoid");
    rows.insertBefore(mark, row);
    rows.querySelectorAll('input[type="checkbox"]').forEach((x) => x.parentElement?.remove());
    const candidates = c.badOnly.filter((i) => meta(i).c || meta(i).x).slice(0, 3);
    candidates.forEach((name, k) => {
      const r = row.cloneNode(true) as HTMLElement;
      const box = r.querySelector<HTMLInputElement>("input")!;
      r.dataset.avoidRow = "";
      box.id = `av${k}`;
      box.value = name;
      box.checked = Boolean(meta(name).c || meta(name).x);
      r.querySelector("label")?.setAttribute("for", box.id);
      const from = o.bad.map(presentProduct).find((p) => p.ing.includes(name));
      const short20 = from && from.name.length > 20 ? `${from.name.slice(0, 20)}…` : from?.name;
      swap(r, [[tplNote ?? "(note)", from ? (activeLocale() === "en" ? `Only found in ${short20}` : `${short20}에만 있었어요`) : ""], [tplName, name]]);
      rows.insertBefore(r, mark);
    });
    // "+ 직접 추가": 적은 성분을 꼭 피할 성분에 더한다
    const more = root.querySelector<HTMLElement>("[data-soon]");
    let extra = 0;
    if (more) {
      inlineAdd(more, phrase("피할 성분 이름"), (name) => {
        const r = row.cloneNode(true) as HTMLElement;
        const box = r.querySelector<HTMLInputElement>("input")!;
        box.id = `avx${(extra += 1)}`;
        box.value = name;
        box.checked = true;
        r.querySelector("label")?.setAttribute("for", box.id);
        swap(r, [[tplNote ?? "(note)", "직접 추가했어요"], [tplName, name]]);
        rows.insertBefore(r, mark);
      });
    }
    const sub = leaf(root, "안 맞은 제품에서 찾았어요");
    if (sub && !candidates.length) {
      sub.dataset.avoidMessage = o.bad.length ? "주의 표시가 있는 성분은 찾지 못했어요" : "안 맞은 제품을 넣지 않았어요";
      sub.textContent = phrase(sub.dataset.avoidMessage);
    }
  }
  root.querySelectorAll<HTMLAnchorElement>('a[href$="/onboarding/done"]').forEach((a) =>
    a.addEventListener("click", (e) => {
      e.preventDefault();
      if (o.owner !== getOnb().owner || !o.owner || !o.good.length) return toast(root, phrase("잘 맞는 제품을 먼저 넣어 주세요."));
      const concerns = [...root.querySelectorAll<HTMLElement>('[data-concern-options] button[data-on="1"]')].map((b) => b.dataset.concern).filter((v): v is string => Boolean(v));
      const avoid = [...root.querySelectorAll<HTMLInputElement>('input[type="checkbox"]:checked')].map((b) => inci(b.value));
      const bad = o.bad.map((p) => `${p.name}${p.reactions?.length ? ` (${p.reactions.join(", ")})` : ""}`);
      const note = [free?.value.trim(), bad.length ? `안 맞았던 제품: ${bad.join("; ")}` : ""].filter(Boolean).join("\n");
      create({
        likedProductIds: o.good.slice(0, 3).map((p) => p.id),
        skinType: o.skin ?? null,
        concerns,
        avoidIngredients: avoid,
        freeText: note || null,
      });
    }),
  );
};

export function refreshConcernLabels(root: HTMLElement) {
  const products = getOnb().bad.map(presentProduct);
  root.querySelectorAll<HTMLElement>("[data-avoid-row]").forEach(row => {
    const name = row.querySelector("input")?.value;
    if (!name) return;
    const label = row.querySelector("label");
    const ingredient = label?.firstElementChild?.lastChild;
    if (ingredient?.nodeType === Node.TEXT_NODE) ingredient.textContent = phrase(name);
    const source = products.find(p => p.ing.includes(name));
    const note = label?.lastElementChild;
    if (note && source) {
      const title = source.name.length > 20 ? source.name.slice(0, 20) + "…" : source.name;
      note.textContent = activeLocale() === "en" ? "Only found in " + title : title + "에만 있었어요";
    }
  });
  const empty = root.querySelector<HTMLElement>("[data-avoid-message]");
  if (empty?.dataset.avoidMessage) empty.textContent = phrase(empty.dataset.avoidMessage);
}

// onboarding-done: 만들어진 Twin 의 값
export const wireDone = (view: { skinText: string; concerns: string[]; prefers: string[]; avoids: string[] }): Wire => (root) => {
  const c = compare(getOnb());
  swap(root, [
    ["건성 · 조금 예민함", view.skinText],
    ["잘 맞은 제품 성분으로 추정", "내가 고른 피부 타입"],
    ["건조함 · 속당김", view.concerns.join(" · ") || "아직 없어요"],
    ["판테놀 · 세라마이드엔피", (view.prefers.length ? view.prefers : c.common).slice(0, 3).map(phrase).join(" · ") || "아직 없어요"],
    ["향료 · 에탄올", view.avoids.join(" · ") || "없어요"],
  ]);
  clearOnb();
};

/** 공통 동작이 붙은 뒤에 실행한다: 디자인이 미리 골라 둔 고민을 끈다 */
export const wireConcernReset: Wire = (root) => {
  root.querySelectorAll<HTMLElement>('[data-concern-options] button[data-on="1"]').forEach((b) => b.click());
};
