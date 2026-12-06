// Ditto 디자인 화면이 같이 쓰는 것: style 글자를 객체로 바꾸기, 이미지 주소, 화면 제목, 디자인 파일의 동작 붙이기.
import { createElement, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode, type RefObject } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router";
import "./ditto.css";
import { t, ui, useLocale } from "../i18n";

const cache = new Map<string, CSSProperties>();

/** 디자인 파일의 style 속성 글자를 그대로 받아 React style 객체로 바꾼다. */
export function css(text: string): CSSProperties {
  let hit = cache.get(text);
  if (!hit) {
    const out: Record<string, string> = {};
    // 괄호 안의 ; 는 값의 일부다
    for (const decl of text.split(/;(?![^()]*\))/)) {
      const i = decl.indexOf(":");
      if (i < 0) continue;
      const key = decl.slice(0, i).trim();
      if (!key) continue;
      const name = key.startsWith("--")
        ? key
        : key.replace(/^-ms-/, "ms-").replace(/-([a-z])/g, (_, c: string) => c.toUpperCase());
      out[name] = decl.slice(i + 1).trim();
    }
    hit = out as CSSProperties;
    cache.set(text, hit);
  }
  return hit;
}

const urls = import.meta.glob<string>("./img/*.png", { eager: true, query: "?url", import: "default" });

/** 디자인 이미지의 주소. 이름은 확장자를 뺀 파일 이름이다. */
export function img(id: string): string {
  return urls[`./img/${id}.png`] ?? "";
}

// 디자인은 1920x1080 기준이다. 창이 그보다 작거나 크면 화면 전체를 같은 비율로 줄이거나 늘려서
// 한 화면짜리 디자인이 스크롤 없이 보이게 한다. 긴 화면은 그대로 아래로 스크롤된다.
// 맨 위의 언어 띠(.ditto-language-bar)도 같은 비율로 줄어들므로, 디자인 높이에 띠의 높이를 더해 맞춘다.
function fit() {
  const html = document.documentElement;
  html.setAttribute("data-ditto-fit", ""); // 디자인 화면의 띠 크기(language.css)
  const bar = document.querySelector<HTMLElement>(".ditto-language-bar");
  // 띠의 디자인 px 높이. 계산된 값은 zoom 의 영향을 받지 않는다. 띠가 없으면 0
  const barH = bar ? parseFloat(getComputedStyle(bar).height) || 0 : 0;
  const z = Math.min(window.innerWidth / 1920, window.innerHeight / (1080 + barH));
  html.style.setProperty("zoom", String(z));
  html.style.setProperty("--ditto-zoom", String(z));
  // 화면의 최소 높이는 "창 높이에서 띠를 뺀 것"이다. zoom 이 걸리면 100vh 도 같이 늘거나 줄어서 창보다 길어진다(큰 창에서 스크롤이 생긴다).
  // 그래서 zoom 을 뺀 창 높이를 따로 넘긴다. 디자인의 min-height 가 이 값을 쓴다
  html.style.setProperty("--ditto-vh", `${window.innerHeight / z - barH}px`);
  html.style.setProperty("--ditto-bar", `${barH}px`);
}

function resetFit() {
  const html = document.documentElement;
  html.style.removeProperty("zoom");
  html.style.removeProperty("--ditto-zoom");
  html.style.removeProperty("--ditto-vh");
  html.style.removeProperty("--ditto-bar");
  html.removeAttribute("data-ditto-fit");
}

/** 디자인 화면마다 부른다: 탭 제목을 바꾸고 화면을 창 크기에 맞춘다. */
export function useTitle(title: string, responsiveBelow = 0) {
  const locale = useLocale();
  useEffect(() => {
    document.title = ui(title);
  }, [title, locale]);
  // 그리기 전에 맞춘다. useEffect 로 하면 원래 크기로 한 번 그린 뒤 화면 전체가 줄어들어,
  // 1920x1080 이 아닌 창에서 처음 열 때마다 화면이 밀린다(Lighthouse 데스크톱 기본 창에서 CLS 0.49)
  useLayoutEffect(() => {
    const resize = () => {
      if (window.innerWidth <= responsiveBelow) resetFit();
      else fit();
    };
    resize();
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      resetFit();
    };
  }, [responsiveBelow]);
}

export type WireCtx = { go: (to: string) => void };
export type Wire = (root: HTMLElement, ctx: WireCtx) => void;

/**
 * 디자인 파일의 스크립트를 옮긴 함수(wire)를 화면이 그려진 뒤 한 번 실행한다.
 * wire 는 DOM 을 직접 고친다. 서버 자료에 연결한 화면은 이 방식을 쓰지 않고 상태로 그린다.
 */
export function useWire(root: RefObject<HTMLElement | null>, ...wires: Wire[]) {
  const navigate = useNavigate();
  const done = useRef(false);
  // 그리기 전에 실행한다. 온보딩처럼 sessionStorage 값으로 바로 채우는 화면에서 디자인의 예시 글자가 한 프레임 보이지 않게
  useLayoutEffect(() => {
    if (done.current || !root.current) return;
    done.current = true;
    for (const wire of wires) wire(root.current, { go: (to) => navigate(to) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}

/** useWire 와 같지만 자료가 준비된(ready) 뒤에 한 번 실행한다. 서버 자료로 화면을 채우는 wire 에 쓴다. */
export function useWireWhen(root: RefObject<HTMLElement | null>, ready: boolean, ...wires: Wire[]) {
  const navigate = useNavigate();
  const done = useRef(false);
  useEffect(() => {
    if (!ready || done.current || !root.current) return;
    done.current = true;
    for (const wire of wires) wire(root.current, { go: (to) => navigate(to) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);
}

/** 화면이 기다리는 요청 하나. react-query 의 useQuery 결과를 그대로 넘긴다 */
export type Load = { isSuccess: boolean; isError: boolean; isFetching: boolean; refetch: () => unknown };

export type GateOpt = {
  /** 기다리는 동안의 한 줄. 없으면 "불러오는 중이에요" */
  wait?: string;
  /** 실패했을 때 "처음부터 다시" 버튼이 갈 주소. 없으면 그 버튼을 그리지 않는다 */
  restart?: string;
  /** 위쪽 메뉴 줄의 높이(디자인 px). 안내 줄은 그 아래 영역의 가운데에 선다. 메뉴가 없는 화면은 0 */
  top?: number;
};

const FONT = "'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif";
const GATE_BUTTON = "display: inline-flex; align-items: center; justify-content: center; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; white-space: nowrap; cursor: pointer; pointer-events: auto";

/**
 * useWireWhen 대신 쓴다. 요청이 모두 성공하기 전에는 디자인의 예시 내용이 보이지 않게 한다.
 * - root 에 data-wait 를 달아 data-body 가 붙은 묶음(위쪽 메뉴 줄을 뺀 본문)을 visibility: hidden 으로 둔다(ditto.css). 자리는 그대로 차지한다.
 * - 기다리는 동안 한 줄 안내, 실패하면 오류 한 줄과 "다시 시도"(restart 가 있으면 "처음부터 다시"도).
 * - 성공하면 wire 를 먼저 실행하고 그 뒤에 data-wait 를 뗀다. 그리기 전(useLayoutEffect)에 하므로 예시 글자가 한 프레임도 보이지 않는다.
 * 돌려주는 안내 줄을 화면 안 아무 곳에나 그린다. document.body 로 옮겨 그려지므로 wire 가 찾는 DOM 에 섞이지 않는다.
 */
export function useWireGate(root: RefObject<HTMLElement | null>, load: Load | Load[], opt: GateOpt, ...wires: Wire[]): ReactNode {
  const navigate = useNavigate();
  const done = useRef(false);
  const [open, setOpen] = useState(false);
  const list = Array.isArray(load) ? load : [load];
  const ok = list.every((l) => l.isSuccess);
  // 다시 시도하는 동안(isFetching)은 기다리는 줄을 보인다
  const failed = !ok && list.some((l) => l.isError) && !list.some((l) => l.isFetching);
  useLayoutEffect(() => {
    const el = root.current;
    if (!el || done.current) return;
    if (!ok) {
      el.setAttribute("data-wait", "");
      return;
    }
    done.current = true;
    for (const wire of wires) wire(el, { go: (to) => navigate(to) });
    el.removeAttribute("data-wait");
    setOpen(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ok]);
  if (open || ok) return null;
  const children: ReactNode[] = [
    createElement(
      "div",
      { key: "t", style: css("font-size: 26px; font-weight: 700; line-height: 1.5; color: #14194D; text-align: center") },
      failed ? t("불러오지 못했어요. 잠시 뒤에 다시 해 주세요.", "We couldn’t load this. Please try again.")
        : (opt.wait ? ui(opt.wait) : t("불러오는 중이에요", "Loading…")),
    ),
  ];
  if (failed) {
    const buttons: ReactNode[] = [
      createElement("button", { key: "r", type: "button", className: "cta", style: css(GATE_BUTTON), onClick: () => list.forEach((l) => !l.isSuccess && l.refetch()) }, t("다시 시도", "Try again")),
    ];
    const to = opt.restart;
    if (to) buttons.push(createElement("button", { key: "s", type: "button", className: "cta", style: css(GATE_BUTTON), onClick: () => navigate(to) }, t("처음부터 다시", "Start over")));
    children.push(createElement("div", { key: "b", style: css("display: flex; gap: 12px") }, buttons));
  }
  return createPortal(
    createElement(
      "div",
      {
        role: failed ? "alert" : "status",
        // 메뉴 줄은 언어 띠 아래에 있으므로 띠의 높이(--ditto-bar)만큼 더 내려 선다
        style: css(`position: fixed; left: 0; right: 0; top: calc(${opt.top ?? 82}px + var(--ditto-bar, 0px)); bottom: 0; z-index: 40; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 24px; padding: 0 64px; box-sizing: border-box; pointer-events: none; font-family: ${FONT}; color: #14194D`),
      },
      children,
    ),
    document.body,
  );
}
