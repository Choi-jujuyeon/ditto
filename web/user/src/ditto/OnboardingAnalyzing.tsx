import { getLocale as activeLocale, t, ui } from "@shared/i18n";
// Ditto 디자인의 onboarding-analyzing.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useEffect } from "react";
import { Link, useNavigate } from "react-router";
import { useName } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { compare } from "./onb-wire";
import { getOnb } from "./onboarding-draft";
import { WATER } from "./data";
import { css, img, useTitle } from "@shared/ditto/runtime";

export default function OnboardingAnalyzing() {
  const name = useName();
  const logout = useLogoutConfirm(useSignOut());
  const navigate = useNavigate();
  useEffect(() => {
    const timer = window.setTimeout(() => navigate("/onboarding/skin"), 3000);
    return () => window.clearTimeout(timer);
  }, [navigate]);
  const draft = getOnb();
  const products = [...draft.good, ...draft.bad];
  const { common, badOnly } = compare(draft);
  const ingredients = [...new Set([...common, ...badOnly, ...products.flatMap(p => p.ing)])].filter(i => i !== WATER);
  const slots = [[530, 280], [473, 456], [323, 565], [137, 565], [-13, 456], [-70, 280], [-13, 104], [137, -5], [323, -5], [473, 104]];
  useTitle("Ditto · 성분 분석 중");
  return (
  <div style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   <img src={img("16adc4abd2b09311cefb9a71fe548764")} alt="" aria-hidden="true" className="drop" style={css("--r: -14deg; animation-delay: 0.15s; position: absolute; left: -90px; top: 380px; width: 260px; height: 85px; transform: rotate(-14deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("93a96cb1b9621e46e92f4900d5d231ea")} alt="" aria-hidden="true" className="drop" style={css("--r: -8deg; animation-delay: 0.5s; position: absolute; right: 110px; top: 260px; width: 110px; height: 133px; transform: rotate(-8deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("b6963fac444323f5f32119311f6d460c")} alt="" aria-hidden="true" className="drop" style={css("--r: 12deg; animation-delay: 0.25s; position: absolute; right: -100px; bottom: 220px; width: 260px; height: 94px; transform: rotate(12deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; display: flex; align-items: center; justify-content: space-between; gap: 24px; padding-top: 18px; padding-bottom: 18px")}>
    <Link to="/welcome" style={css("display: flex; align-items: center; gap: 8px; min-height: 44px; font-family: 'Caprasimo', serif; font-size: 30px; color: #14194D; text-decoration: none")}>
     <svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true">
      <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" stroke="#14194D" strokeWidth="2" strokeLinejoin="round" />
     </svg>
     Ditto
    </Link>
    <div role="button" tabIndex={0} aria-haspopup="dialog" onClick={logout.open} style={css("display: flex; align-items: center; gap: 10px; min-height: 48px; box-sizing: border-box; padding: 0 18px 0 6px; border-radius: 24px; background: #F6F7FB; font-size: 23px; font-weight: 700; color: #14194D; cursor: pointer")}>
     <span aria-hidden="true" style={css("display: inline-flex; align-items: center; justify-content: center; width: 36px; height: 36px; border-radius: 50%; background: #FFE3F0; font-size: 22px; font-weight: 700; color: #FF5FA8")}>
      {name.slice(0, 1)}
     </span>
     {(activeLocale() === "en" ? name : `${name}님`)}
     {logout.modal}
    </div>
   </div>
   <div aria-hidden="true" style={css("position: relative; width: 100%; height: 1px; flex-shrink: 0; background: #E4E6F0")}></div>
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding: 16px 64px 12px; display: flex; justify-content: center; align-items: flex-end; gap: 20px")}>
    <div style={css("flex: 1; max-width: 720px; display: flex; gap: 10px")}>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 20px; font-weight: 400; color: #14194D")}>
       {t("잘 맞는 제품", "Liked")}
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #7A6CFF")}></div>
      <div style={css("font-size: 20px; font-weight: 700; color: #14194D")}>
       {t("안 맞은 제품", "Didn’t like")}
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #E4E6F0")}></div>
      <div style={css("font-size: 20px; font-weight: 400; color: #4A4F73")}>
       {t("피부 타입", "Skin type")}
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #E4E6F0")}></div>
      <div style={css("font-size: 20px; font-weight: 400; color: #4A4F73")}>
       {t("고민", "Concerns")}
      </div>
     </div>
    </div>
    <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73; white-space: nowrap")}>
     약 3분
    </div>
   </div>
   <div style={css("position: relative; flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding: 0 64px 12px; display: flex; align-items: center; justify-content: center; gap: 80px")}>
    <div style={css("position: relative; flex-shrink: 0; width: 600px; height: 600px")}>
     <div className="orbit" aria-hidden="true" style={css("position: absolute; left: 0; top: 0; width: 600px; height: 600px")}>
      {ingredients.slice(0, slots.length).map((ingredient, index) => (
       <div className="counter" key={ingredient} style={{ position: "absolute", left: slots[index][0], top: slots[index][1], width: 140, display: "flex", justifyContent: "center" }}>
        <span style={css("font-size: 22px; font-weight: 700; background: #F6F7FB; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         {ui(ingredient)}
        </span>
       </div>
      ))}
     </div>
     <div aria-hidden="true" style={css("position: absolute; left: 40px; top: 40px; width: 520px; height: 520px; box-sizing: border-box; border-radius: 50%; border: 2px dashed rgba(122,108,255,0.35)")}></div>
     <div style={css("position: absolute; left: 134px; top: 162px")}>
      <div aria-hidden="true" style={css("position: relative; flex-shrink: 0; width: 332px; height: 314px; --bu: 0.92px;")}>
       <div className="botshadow" style={css("position: absolute; left: 97px; bottom: 0; width: 138px; height: 22px; border-radius: 50%; background: radial-gradient(ellipse, rgba(122,108,255,0.45), rgba(122,108,255,0) 70%)")}></div>
       <div className="botorbit" style={css("position: absolute; left: 28px; top: 0; width: 277px; height: 277px")}>
        <div className="twinkle" style={css("position: absolute; left: 132px; top: -6px; width: 13px; height: 13px; border-radius: 50%; background: #FFFFFF; box-shadow: 0 0 13px #FFFFFF; animation-delay: 0s")}></div>
        <div className="twinkle" style={css("position: absolute; left: 253px; top: 203px; width: 11px; height: 11px; border-radius: 50%; background: #FF8AC4; box-shadow: 0 0 11px #FF8AC4; animation-delay: 0.6s")}></div>
        <div className="twinkle" style={css("position: absolute; left: 11px; top: 201px; width: 15px; height: 15px; border-radius: 50%; background: #8FD0FF; box-shadow: 0 0 15px #8FD0FF; animation-delay: 1.2s")}></div>
        <svg className="twinkle" width="20" height="20" viewBox="0 0 26 26" style={css("position: absolute; left: 238px; top: 37px; animation-delay: .9s")}>
         <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" />
        </svg>
       </div>
       <div className="botfloat" style={css("position: absolute; left: 46px; top: 18px; width: 240px; height: 240px")}>
        <div className="glow" style={css("position: absolute; left: -60px; top: -48px; width: 360px; height: 360px; border-radius: 50%; background: radial-gradient(circle, rgba(255,95,168,0.38), rgba(30,155,255,0.26) 45%, rgba(255,255,255,0) 70%); filter: blur(19px)")}></div>
        <div className="ping" style={css("position: absolute; left: 0; top: 0; width: 240px; height: 240px; box-sizing: border-box; border-radius: 50%; border: 2px solid rgba(181,140,255,0.7); animation-delay: 0s")}></div>
        <div className="ping" style={css("position: absolute; left: 0; top: 0; width: 240px; height: 240px; box-sizing: border-box; border-radius: 50%; border: 2px solid rgba(181,140,255,0.7); animation-delay: 1.1s")}></div>
        <div className="spin shard" aria-hidden="true" style={css("position: absolute; left: -25%; top: -25%; width: 150%; height: 150%; border-radius: 50%; background: conic-gradient(from 0deg, rgba(143,208,255,0) 0deg, rgba(143,208,255,0.85) 35deg, rgba(143,208,255,0) 70deg, rgba(181,140,255,0) 120deg, rgba(181,140,255,0.6) 150deg, rgba(181,140,255,0) 180deg, rgba(255,138,196,0) 220deg, rgba(255,138,196,0.75) 250deg, rgba(255,138,196,0) 285deg); -webkit-mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); filter: blur(6px); opacity: 0.6")}></div>
        <div className="botsquash" style={css("position: absolute; left: 0; top: 0; width: 240px; height: 240px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 72% 72%, #FF2D55 0%, rgba(255,45,85,0) 48%), radial-gradient(circle at 22% 72%, #2F6BFF 0%, rgba(47,107,255,0) 52%), radial-gradient(circle at 75% 22%, #B58CFF 0%, rgba(181,140,255,0) 50%), radial-gradient(circle at 50% 50%, #FF8AC4 0%, #7A6CFF 100%); box-shadow: inset -14px -19px 43px rgba(20,25,77,0.35), inset 12px 12px 36px rgba(255,255,255,0.55), 0 36px 72px -24px rgba(122,108,255,0.55)")}>
         <div className="spin" style={css("position: absolute; left: -20%; top: -20%; width: 140%; height: 140%; background: conic-gradient(from 0deg, rgba(255,255,255,0) 0deg, rgba(255,255,255,0.7) 60deg, rgba(255,95,168,0.55) 140deg, rgba(30,155,255,0.6) 220deg, rgba(255,255,255,0) 300deg); filter: blur(17px); mix-blend-mode: screen; opacity: 0.75")}></div>
         <div style={css("position: absolute; left: 16%; top: 10%; width: 34%; height: 22%; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.9), rgba(255,255,255,0) 70%); transform: rotate(-25deg)")}></div>
         <div className="boteyes" style={css("position: absolute; left: 0; top: 0; width: 240px; height: 240px")}>
          <div className="blink" style={css("position: absolute; left: 95px; top: 96px; width: 18px; height: 38px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
          <div className="blink" style={css("position: absolute; left: 127px; top: 96px; width: 18px; height: 38px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
         </div>
        </div>
       </div>
      </div>
     </div>
    </div>
    <div style={css("min-width: 0; display: flex; flex-direction: column; gap: 24px; max-width: 560px")}>
     <h1 className="pop" style={css("margin: 0; font-size: 60px; font-weight: 700; color: #14194D; text-align: left")}>
      성분을 분석하고 있어요
     </h1>
     <div style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 28px; padding: 24px 32px; display: flex; flex-direction: column; gap: 14px")}>
      <div style={css("display: flex; align-items: center; gap: 12px; opacity: 1")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        {t(`제품 ${products.length}개의 전성분을 불러왔어요`, `Loaded ingredient lists for ${products.length} ${products.length === 1 ? "product" : "products"}`)}
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px; opacity: 1")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        {t(`잘 맞은 제품 ${draft.good.length}개의 공통 성분 ${common.length}개를 찾았어요`, `Shared ingredients across products you liked: ${common.length}`)}
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px; opacity: 1")}>
       <div style={css("display: inline-flex; align-items: center; gap: 6px; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 12px 18px")}>
        <span className="dot1" style={css("width: 9px; height: 9px; border-radius: 5px; background: #7A6CFF")}></span>
        <span className="dot2" style={css("width: 9px; height: 9px; border-radius: 5px; background: #7A6CFF")}></span>
        <span className="dot3" style={css("width: 9px; height: 9px; border-radius: 5px; background: #7A6CFF")}></span>
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        {draft.bad.length ? t(`안 맞은 제품에만 있는 성분 ${badOnly.length}개를 찾았어요`, `Ingredients unique to products you disliked: ${badOnly.length}`) : ui("안 맞은 제품은 넣지 않았어요")}
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px; opacity: 0.45")}>
       <span style={css("width: 20px; height: 20px; border-radius: 10px; border: 2px solid #B9BDD3")}></span>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        {ui("피부 타입은 다음 화면에서 골라 주세요")}
       </div>
      </div>
     </div>
    </div>
   </div>

  </div>
  );
}
