import { t } from "@shared/i18n";
// 디자인 파일(admin-ideas)에 들어 있던 스크립트를 옮긴 것: 아이디어 하나를 고른다.
import type { Wire } from "@shared/ditto/runtime";

export const wireIdeas: Wire = (root) => {
  const btns = root.querySelectorAll<HTMLElement>("[data-hyp]");
  const set = (key: string) => {
    btns.forEach((b) => {
      const on = b.getAttribute("data-hyp") === key;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.style.background = on ? "#EEE5FF" : "#FFFFFF";
      b.style.borderColor = on ? "#14194D" : "#E4E6F0";
      const mark = b.querySelector<HTMLElement>("[data-mark]");
      if (mark) mark.style.display = on ? "inline-flex" : "none";
    });
    const label = root.querySelector("[data-go-label]");
    if (label) label.textContent = t(`Idea ${key.toUpperCase()}로 테스트 준비하기`, `Prepare a test with Idea ${key.toUpperCase()}`);
  };
  btns.forEach((b) => b.addEventListener("click", () => set(b.getAttribute("data-hyp") ?? "")));
};
