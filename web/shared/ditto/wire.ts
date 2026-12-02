// 디자인 파일마다 들어 있던 공통 스크립트(wireU)를 옮긴 것: 알림 한 줄, 지우기, 고르는 버튼 묶음.
import type { Wire } from "./runtime";
import { koKey, ui, t } from "../i18n";

const TOAST_STYLE =
  "position:absolute;left:50%;top:104px;transform:translateX(-50%);z-index:50;background:#14194D;color:#FFFFFF;font-size:23px;font-weight:700;padding:14px 28px;border-radius:28px;box-shadow:0 14px 30px rgba(20,25,77,0.3);white-space:nowrap;transition:opacity .2s";
const SKIP = ["data-toast", "data-remove", "data-mode", "data-change", "data-pick", "data-hyp", "data-own"];
// 켜진 버튼은 테두리가 굵고 남색이다
const ON = /(2\.5|3)px solid (#14194D|rgb\(20, 25, 77\))/;
const MULTI = ["따가웠어요", "건조함"];

/**
 * 버튼을 누르면 그 자리가 입력 칸으로 바뀐다. Enter 를 누르면 onAdd 로 값을 넘기고 다시 버튼으로 돌아온다.
 * 디자인의 "+ 직접 추가", "+ 성분 추가"에 쓴다. 입력 칸은 버튼의 모양을 그대로 쓴다.
 */
export function inlineAdd(button: HTMLElement, placeholder: string, onAdd: (value: string) => void) {
  button.style.cursor = "pointer";
  button.addEventListener("click", () => {
    const input = document.createElement("input");
    input.type = "text";
    input.placeholder = placeholder;
    input.style.cssText = `${button.style.cssText};cursor:text;outline:none;font-family:inherit;min-width:0;width:${Math.max(button.offsetWidth, 180)}px;text-align:center`;
    const done = (save: boolean) => {
      const v = input.value.trim();
      input.remove();
      button.style.display = shown;
      if (save && v) onAdd(v);
    };
    const shown = button.style.display;
    button.style.display = "none";
    button.insertAdjacentElement("afterend", input);
    input.focus();
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.isComposing) done(true);
      if (e.key === "Escape") done(false);
    });
    input.addEventListener("blur", () => input.isConnected && done(true));
  });
}

const timers = new WeakMap<HTMLElement, number>();

/**
 * 모델을 부르는 버튼: 요청하는 동안 글자를 label 로 바꾸고 다시 눌리지 않게 한다(aria-busy, 흐리게).
 * 글자 노드만 바꾸므로 화살표 같은 꾸밈은 그대로다. 돌려주는 함수를 부르면 원래대로 돌아가고,
 * 글자를 넘기면 그 글자로 바꾼 채 눌리지 않게 둔다.
 */
export function busy(el: HTMLElement, label: string): (keep?: string) => void {
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: (n) => ((n.nodeValue ?? "").trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP) });
  const node = walk.nextNode();
  const old = node?.nodeValue ?? "";
  const was = { pe: el.style.pointerEvents, op: el.style.opacity, ws: el.style.whiteSpace };
  if (node) node.nodeValue = ui(label);
  el.setAttribute("aria-busy", "true");
  el.style.pointerEvents = "none";
  el.style.opacity = "0.6";
  el.style.whiteSpace = "nowrap";
  return (keep) => {
    el.removeAttribute("aria-busy");
    if (keep !== undefined) {
      if (node) node.nodeValue = ui(keep);
      el.setAttribute("aria-disabled", "true");
      return;
    }
    if (node) node.nodeValue = old;
    el.style.pointerEvents = was.pe;
    el.style.opacity = was.op;
    el.style.whiteSpace = was.ws;
  };
}

/** 화면 위쪽에 알림 한 줄을 잠깐 띄운다. root 는 화면의 맨 바깥 요소다. */
export function toast(root: HTMLElement, msg: string) {
  let box = root.querySelector<HTMLElement>("[data-toastbox]");
  if (!box) {
    box = document.createElement("div");
    box.setAttribute("data-toastbox", "");
    box.setAttribute("role", "status");
    box.style.cssText = TOAST_STYLE;
    root.appendChild(box);
  }
  const t = box;
  t.textContent = ui(msg);
  t.style.opacity = "1";
  window.clearTimeout(timers.get(root));
  timers.set(
    root,
    window.setTimeout(() => {
      t.style.opacity = "0";
    }, 2400),
  );
}

export const wireU: Wire = (root) => {
  root.querySelectorAll<HTMLElement>("[data-toast]").forEach((b) =>
    b.addEventListener("click", (e) => {
      e.preventDefault();
      toast(root, b.getAttribute("data-toast") ?? "");
      const done = b.getAttribute("data-done");
      if (done) b.textContent = done;
    }),
  );

  root.querySelectorAll<HTMLElement>("[data-remove]").forEach((b) =>
    b.addEventListener("click", () => {
      const card = b.closest("[data-item]") ?? b.closest(".rise") ?? b.parentElement;
      const box = card?.parentElement;
      if (!card || !box) return;
      card.remove();
      const aside = box.closest("aside");
      if (!aside) return;
      const n = aside.querySelectorAll("[data-remove]").length;
      aside.querySelectorAll("span").forEach((s) => {
        if (/^\d+(개| items?)$/.test((s.textContent ?? "").trim())) s.textContent = t(`${n}개`, `${n} ${n === 1 ? "item" : "items"}`);
      });
    }),
  );

  const groups = new Map<HTMLElement, HTMLButtonElement[]>();
  root.querySelectorAll("button").forEach((b) => {
    if (SKIP.some((a) => b.hasAttribute(a)) || !b.parentElement) return;
    const list = groups.get(b.parentElement) ?? [];
    list.push(b);
    groups.set(b.parentElement, list);
  });
  groups.forEach((bs) => wireGroup(root, bs));
};

const isOn = (b: HTMLElement) => ON.test(b.getAttribute("style") ?? "");
const text = (b: HTMLElement) => koKey(b.textContent ?? "");

/** 나란히 놓인 버튼 묶음을 고르는 버튼으로 만든다. 켜진 모양과 꺼진 모양은 묶음 안의 버튼에서 읽는다. */
export function wireGroup(root: HTMLElement, bs: HTMLButtonElement[]) {
    if (bs.length < 2) return;
    const onB = bs.find(isOn);
    const offB = bs.find((b) => !isOn(b));
    if (!onB || !offB) return;
    const clean = (c: string) => c.replace(/animation-delay:[^;]*;?/g, "");
    const onStyle = clean(onB.style.cssText);
    const offStyle = clean(offB.style.cssText);
    const svg = onB.querySelector("svg");
    const check = svg && !offB.querySelector("svg") ? svg.outerHTML : null;
    const direct = svg !== null && svg.parentElement === onB;
    const multi = bs.some((b) => MULTI.includes(text(b)));
    const limit = bs.some((b) => text(b) === "속당김") ? 3 : 99;
    const set = (b: HTMLElement, on: boolean) => {
      b.style.cssText = `${on ? onStyle : offStyle};animation:none`;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.setAttribute("data-on", on ? "1" : "0");
      if (!check) return;
      const cur = b.querySelector("svg");
      if (on && !cur) {
        if (direct) b.insertAdjacentHTML("afterbegin", check);
        else (b.firstElementChild ?? b).insertAdjacentHTML("beforeend", check);
      }
      if (!on && cur) cur.remove();
    };
    bs.forEach((b) => {
      b.setAttribute("data-on", isOn(b) ? "1" : "0");
      b.setAttribute("aria-pressed", isOn(b) ? "true" : "false");
      b.style.cursor = "pointer";
    });
    bs.forEach((b) =>
      b.addEventListener("click", () => {
        const on = b.getAttribute("data-on") === "1";
        if (multi) {
          if (!on && bs.filter((x) => x.getAttribute("data-on") === "1").length >= limit) {
            toast(root, t("세 개까지 고를 수 있어요.", "Choose up to three."));
            return;
          }
          set(b, !on);
        } else {
          bs.forEach((x) => set(x, x === b));
        }
      }),
    );
}
