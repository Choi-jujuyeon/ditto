import { ui as phrase, getLocale as activeLocale, t } from "@shared/i18n";
// Ditto 디자인의 onboarding-bad.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import { useName } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { wireProducts } from "./onb-wire";
import { css, img, useTitle, useWire } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";

export default function OnboardingBad() {
  const name = useName();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  useWire(root, wireProducts("bad"), wireU);
  useTitle("Ditto · 온보딩 2 안 맞은 제품");
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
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
   <div style={css("position: relative; flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding: 8px 64px 20px; display: grid; grid-template-columns: minmax(0, 4fr) minmax(0, 6fr); gap: 48px; align-items: center")}>
    <section aria-label="Ditto의 질문" style={css("min-width: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 26px")}>
     <div aria-hidden="true" style={css("position: relative; flex-shrink: 0; width: 180px; height: 170px; margin-top: -10px; --bu: 0.5px;")}>
      <div className="botshadow" style={css("position: absolute; left: 52px; bottom: 0; width: 75px; height: 12px; border-radius: 50%; background: radial-gradient(ellipse, rgba(122,108,255,0.45), rgba(122,108,255,0) 70%)")}></div>
      <div className="botorbit" style={css("position: absolute; left: 15px; top: 0; width: 150px; height: 150px")}>
       <div className="twinkle" style={css("position: absolute; left: 72px; top: -3px; width: 7px; height: 7px; border-radius: 50%; background: #FFFFFF; box-shadow: 0 0 7px #FFFFFF; animation-delay: 0s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 137px; top: 109px; width: 6px; height: 6px; border-radius: 50%; background: #FF8AC4; box-shadow: 0 0 6px #FF8AC4; animation-delay: 0.6s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 6px; top: 108px; width: 8px; height: 8px; border-radius: 50%; background: #8FD0FF; box-shadow: 0 0 8px #8FD0FF; animation-delay: 1.2s")}></div>
       <svg className="twinkle" width="11" height="11" viewBox="0 0 26 26" style={css("position: absolute; left: 129px; top: 20px; animation-delay: .9s")}>
        <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" />
       </svg>
      </div>
      <div className="botfloat" style={css("position: absolute; left: 25px; top: 10px; width: 130px; height: 130px")}>
       <div className="glow" style={css("position: absolute; left: -32px; top: -26px; width: 195px; height: 195px; border-radius: 50%; background: radial-gradient(circle, rgba(255,95,168,0.38), rgba(30,155,255,0.26) 45%, rgba(255,255,255,0) 70%); filter: blur(10px)")}></div>
       <div className="spin shard" aria-hidden="true" style={css("position: absolute; left: -25%; top: -25%; width: 150%; height: 150%; border-radius: 50%; background: conic-gradient(from 0deg, rgba(143,208,255,0) 0deg, rgba(143,208,255,0.85) 35deg, rgba(143,208,255,0) 70deg, rgba(181,140,255,0) 120deg, rgba(181,140,255,0.6) 150deg, rgba(181,140,255,0) 180deg, rgba(255,138,196,0) 220deg, rgba(255,138,196,0.75) 250deg, rgba(255,138,196,0) 285deg); -webkit-mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); filter: blur(6px); opacity: 0.6")}></div>
       <div className="botsquash" style={css("position: absolute; left: 0; top: 0; width: 130px; height: 130px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 72% 72%, #FF2D55 0%, rgba(255,45,85,0) 48%), radial-gradient(circle at 22% 72%, #2F6BFF 0%, rgba(47,107,255,0) 52%), radial-gradient(circle at 75% 22%, #B58CFF 0%, rgba(181,140,255,0) 50%), radial-gradient(circle at 50% 50%, #FF8AC4 0%, #7A6CFF 100%); box-shadow: inset -8px -10px 23px rgba(20,25,77,0.35), inset 6px 6px 20px rgba(255,255,255,0.55), 0 20px 39px -13px rgba(122,108,255,0.55)")}>
        <div className="spin" style={css("position: absolute; left: -20%; top: -20%; width: 140%; height: 140%; background: conic-gradient(from 0deg, rgba(255,255,255,0) 0deg, rgba(255,255,255,0.7) 60deg, rgba(255,95,168,0.55) 140deg, rgba(30,155,255,0.6) 220deg, rgba(255,255,255,0) 300deg); filter: blur(9px); mix-blend-mode: screen; opacity: 0.75")}></div>
        <div style={css("position: absolute; left: 16%; top: 10%; width: 34%; height: 22%; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.9), rgba(255,255,255,0) 70%); transform: rotate(-25deg)")}></div>
        <div className="boteyes" style={css("position: absolute; left: 0; top: 0; width: 130px; height: 130px")}>
         <div className="blink" style={css("position: absolute; left: 51px; top: 52px; width: 10px; height: 21px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
         <div className="blink" style={css("position: absolute; left: 69px; top: 52px; width: 10px; height: 21px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
        </div>
       </div>
      </div>
     </div>
     <div className="pop" style={css("position: relative; width: 100%; box-sizing: border-box; display: flex; flex-direction: column; align-items: center")}>
      <h1 style={css("margin: 0; font-size: 55px; line-height: 1.35; font-weight: 700; color: #14194D; text-align: center; word-break: keep-all")}>
       반대로,
       <br />
       써 보고 안 맞았던
       <br />
       제품도 있나요?
      </h1>
     </div>
    </section>
    <div style={css("min-width: 0; display: flex; flex-direction: column; gap: 20px")}>
     <section data-onboarding-search="" aria-label="제품 검색" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 18px 44px rgba(20,25,77,0.08); border-radius: 32px; padding: 20px 24px; display: flex; flex-direction: column; gap: 10px")}>
      <div style={css("display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end")}>
       <div style={css("flex: 1 1 320px")}>
        <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
         <label htmlFor="ps" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
          제품 검색
         </label>
         <input id="ps" type="text" placeholder="안 맞았던 제품 이름이나 브랜드" defaultValue="" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
        </div>
       </div>
       <button type="button" data-photo="" data-soon="" className="cta" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 44px; font-size: 22px; padding: 4px 18px;")}>
        사진으로 찾기
       </button>
       <button type="button" data-soon="" className="cta" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 44px; font-size: 22px; padding: 4px 18px;")}>
        직접 입력
       </button>
      </div>
     </section>
     <aside aria-label="내가 등록한 정보" style={css("box-sizing: border-box; background: #F6F7FB; border-radius: 36px; padding: 22px 24px; display: flex; flex-direction: column; gap: 12px")}>
      <div>
       <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
        내가 등록한 정보
       </div>
       <div style={css("font-size: 42px; font-weight: 700; line-height: 1.3; color: #14194D;")}>
        {phrase("안 맞은 제품 ")}
        <span style={css("color: #FF5FA8")}>
         1개
        </span>
       </div>
      </div>
      <div style={css("box-sizing: border-box; background: #FFFFFF; border-radius: 24px; padding: 16px 20px; display: flex; flex-direction: column; gap: 10px; box-shadow: 0 10px 30px rgba(20,25,77,0.06)")}>
       <div style={css("display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px")}>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         안 맞은 제품에만 들어 있는 성분
        </div>
        <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 25px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 16px; padding: 8px 16px; white-space: nowrap")}>
         <span style={css("width: 12px; height: 12px; border-radius: 6px; background: #FF7A1A")}></span>
         에탄올
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 25px; font-weight: 700; color: #14194D; background: #FFE1E3; border-radius: 16px; padding: 8px 16px; white-space: nowrap")}>
         <span style={css("width: 12px; height: 12px; border-radius: 6px; background: #F0323C")}></span>
         향료
        </span>
       </div>
      </div>
      <div className="rise" style={css("animation-delay: 0.07s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 22px; padding: 16px 18px 18px; display: flex; flex-direction: column; gap: 12px; ")}>
       <div style={css("display: flex; align-items: center; gap: 16px")}>
        <img src={img("7a273c2402ad1193d9201275355a5220")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 36px; height: 84px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1; min-width: 0")}>
         <div style={css("display: flex; align-items: center; gap: 8px")}>
          <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
           A 세럼
          </div>
          <span style={css("display: inline-flex; align-items: center; font-size: 18px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 4px 11px; white-space: nowrap; display: none")}>
           샘플
          </span>
         </div>
         <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
          A사 · 세럼
         </div>
        </div>
        <button type="button" data-remove="" aria-label="A 세럼 빼기" style={css("min-width: 44px; min-height: 44px; font-family: inherit; font-size: 29px; color: #4A4F73; background: none; border: none")}>
         ×
        </button>
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #FF7A1A")}></span>
         에탄올
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #FFF6C7; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #FFD92E")}></span>
         나이아신아마이드
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
         글리세린
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #FFE1E3; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #F0323C")}></span>
         향료
        </span>
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 8px")}>
        <button type="button" style={css("min-height: 44px; font-family: inherit; font-size: 22px; font-weight: 400; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 22px; padding: 0 16px")}>
         잘 맞아요
        </button>
        <button type="button" style={css("min-height: 44px; font-family: inherit; font-size: 22px; font-weight: 400; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 22px; padding: 0 16px")}>
         보통
        </button>
        <button type="button" style={css("min-height: 44px; font-family: inherit; font-size: 22px; font-weight: 700; color: #14194D; background: #FFE3F0; border: 2.5px solid #14194D; border-radius: 22px; padding: 0 16px")}>
         안 맞아요
        </button>
       </div>
       <div style={css("display: flex; flex-direction: column; gap: 8px")}>
        <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
         어땠어요?
        </div>
        <div style={css("display: flex; flex-wrap: wrap; gap: 8px")}>
         {["따가웠어요", "붉어졌어요", "트러블", "건조해졌어요", "번들거렸어요", "무거웠어요"].map(reaction => (
          <button key={reaction} type="button" data-reaction={reaction} aria-pressed={false} className="onboarding-reaction">
           <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M3.5 9.5l3.5 3.5 7.5-8" />
           </svg>
           {phrase(reaction)}
          </button>
         ))}
        </div>
       </div>
      </div>
     </aside>
    </div>
   </div>
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 0; padding-bottom: 28px")}>
    <Link className="cta" to="/onboarding/good" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #F6F7FB; color: #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
     이전
    </Link>
    <div style={css("display: flex; gap: 12px")}>
     <Link className="cta" to="/onboarding/analyzing" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 64px; font-size: 26px;")}>
      안 맞은 제품은 없어요
     </Link>
     <Link className="cta" to="/onboarding/analyzing" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 64px; font-size: 29px; padding: 6px 40px;")}>
      분석하기
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
   </div>
  </div>
  );
}
