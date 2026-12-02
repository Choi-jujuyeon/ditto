// 디자인에 없는 로그아웃. 화면 위쪽의 이름을 누르면 "로그아웃하시겠어요?" 창이 뜬다.
// 모양(둥근 흰 카드, 남색 알약 버튼)은 디자인의 카드와 버튼을 따른다.
import { useEffect, useState, type MouseEvent, type ReactNode } from "react";
import { css } from "./runtime";
import { t, useLocale } from "../i18n";

const BUTTON = "display: inline-flex; align-items: center; justify-content: center; min-height: 56px; box-sizing: border-box; padding: 6px 32px; border-radius: 28px; font-family: inherit; font-size: 26px; font-weight: 700; cursor: pointer";

/** open 을 이름 칩의 onClick 에 걸고, modal 을 화면 안 아무 곳에나 그린다. */
export function useLogoutConfirm(signOut: () => void): { open: (e: MouseEvent) => void; modal: ReactNode } {
  const [shown, setShown] = useState(false);
  useLocale();
  useEffect(() => {
    if (!shown) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShown(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [shown]);

  const modal = shown ? (
    <div
      onClick={(e) => {
        e.stopPropagation(); // 이름 칩 안에 그려질 수 있다. 칩까지 올라가면 다시 열린다
        setShown(false);
      }}
      style={css("position: fixed; inset: 0; z-index: 60; display: flex; align-items: center; justify-content: center; background: rgba(20,25,77,0.35); cursor: default")}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="logout-title"
        onClick={(e) => e.stopPropagation()}
        style={css("box-sizing: border-box; width: 520px; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 24px 60px rgba(20,25,77,0.25); border-radius: 28px; padding: 40px 40px 32px; display: flex; flex-direction: column; align-items: center; gap: 28px; color: #14194D")}
      >
        <div id="logout-title" style={css("font-size: 34px; font-weight: 700; line-height: 1.4")}>
          {t("로그아웃하시겠어요?", "Sign out of Ditto?")}
        </div>
        <div style={css("display: flex; gap: 12px")}>
          <button type="button" className="cta" onClick={() => setShown(false)} style={css(`${BUTTON}; background: #F6F7FB; border: none; color: #14194D`)}>
            {t("취소", "Cancel")}
          </button>
          <button type="button" className="cta" autoFocus onClick={signOut} style={css(`${BUTTON}; background: #14194D; border: none; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6)`)}>
            {t("로그아웃", "Sign out")}
          </button>
        </div>
      </div>
    </div>
  ) : null;

  return {
    open: (e) => {
      e.preventDefault();
      setShown(true);
    },
    modal,
  };
}
