import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// Ditto 디자인의 onboarding.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { Link } from "react-router";
import { useName } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { css, img, useTitle } from "@shared/ditto/runtime";

export default function Onboarding() {
  const name = useName();
  const logout = useLogoutConfirm(useSignOut());
  useTitle("Ditto · 온보딩 시작");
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
   <div style={css("position: relative; flex: 1; width: 100%; max-width: 1180px; margin: 0 auto; box-sizing: border-box; padding: 40px 64px 40px; display: flex; flex-direction: column; align-items: center; gap: 26px")}>
    <div style={css("flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 30px; width: 100%")}>
     <div aria-hidden="true" style={css("position: relative; flex-shrink: 0; width: 360px; height: 340px")}>
      <div className="botshadow" style={css("position: absolute; left: 105px; bottom: 0; width: 150px; height: 24px; border-radius: 50%; background: radial-gradient(ellipse, rgba(122,108,255,0.45), rgba(122,108,255,0) 70%)")}></div>
      <div className="botorbit" style={css("position: absolute; left: 30px; top: 0; width: 300px; height: 300px")}>
       <div className="twinkle" style={css("position: absolute; left: 143px; top: -7px; width: 14px; height: 14px; border-radius: 50%; background: #FFFFFF; box-shadow: 0 0 14px #FFFFFF; animation-delay: 0s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 274px; top: 219px; width: 12px; height: 12px; border-radius: 50%; background: #FF8AC4; box-shadow: 0 0 12px #FF8AC4; animation-delay: 0.6s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 12px; top: 217px; width: 16px; height: 16px; border-radius: 50%; background: #8FD0FF; box-shadow: 0 0 16px #8FD0FF; animation-delay: 1.2s")}></div>
       <svg className="twinkle" width="22" height="22" viewBox="0 0 26 26" style={css("position: absolute; left: 258px; top: 40px; animation-delay: .9s")}>
        <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" />
       </svg>
      </div>
      <div className="botfloat" style={css("position: absolute; left: 50px; top: 20px; width: 260px; height: 260px")}>
       <div className="glow" style={css("position: absolute; left: -65px; top: -52px; width: 390px; height: 390px; border-radius: 50%; background: radial-gradient(circle, rgba(255,95,168,0.38), rgba(30,155,255,0.26) 45%, rgba(255,255,255,0) 70%); filter: blur(21px)")}></div>
       <div className="spin shard" aria-hidden="true" style={css("position: absolute; left: -25%; top: -25%; width: 150%; height: 150%; border-radius: 50%; background: conic-gradient(from 0deg, rgba(143,208,255,0) 0deg, rgba(143,208,255,0.85) 35deg, rgba(143,208,255,0) 70deg, rgba(181,140,255,0) 120deg, rgba(181,140,255,0.6) 150deg, rgba(181,140,255,0) 180deg, rgba(255,138,196,0) 220deg, rgba(255,138,196,0.75) 250deg, rgba(255,138,196,0) 285deg); -webkit-mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); filter: blur(6px); opacity: 0.6")}></div>
       <div className="botsquash" style={css("position: absolute; left: 0; top: 0; width: 260px; height: 260px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 72% 72%, #FF2D55 0%, rgba(255,45,85,0) 48%), radial-gradient(circle at 22% 72%, #2F6BFF 0%, rgba(47,107,255,0) 52%), radial-gradient(circle at 75% 22%, #B58CFF 0%, rgba(181,140,255,0) 50%), radial-gradient(circle at 50% 50%, #FF8AC4 0%, #7A6CFF 100%); box-shadow: inset -16px -21px 47px rgba(20,25,77,0.35), inset 13px 13px 39px rgba(255,255,255,0.55), 0 39px 78px -26px rgba(122,108,255,0.55)")}>
        <div className="spin" style={css("position: absolute; left: -20%; top: -20%; width: 140%; height: 140%; background: conic-gradient(from 0deg, rgba(255,255,255,0) 0deg, rgba(255,255,255,0.7) 60deg, rgba(255,95,168,0.55) 140deg, rgba(30,155,255,0.6) 220deg, rgba(255,255,255,0) 300deg); filter: blur(18px); mix-blend-mode: screen; opacity: 0.75")}></div>
        <div style={css("position: absolute; left: 16%; top: 10%; width: 34%; height: 22%; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.9), rgba(255,255,255,0) 70%); transform: rotate(-25deg)")}></div>
        <div className="boteyes" style={css("position: absolute; left: 0; top: 0; width: 260px; height: 260px")}>
         <div className="blink" style={css("position: absolute; left: 103px; top: 104px; width: 20px; height: 42px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
         <div className="blink" style={css("position: absolute; left: 138px; top: 104px; width: 20px; height: 42px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
        </div>
       </div>
      </div>
     </div>
     <div className="pop" style={css("position: relative; width: 100%; max-width: 1000px; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 24px 60px rgba(20,25,77,0.10); border-radius: 40px; padding: 44px 52px 36px; display: flex; flex-direction: column; align-items: center; gap: 26px")}>
      <div aria-hidden="true" style={css("position: absolute; left: 50%; top: -13px; width: 24px; height: 24px; margin-left: -12px; background: #FFFFFF; border-left: 1.5px solid #E4E6F0; border-top: 1.5px solid #E4E6F0; transform: rotate(45deg)")}></div>
      <div style={css("display: flex; flex-direction: column; gap: 14px; align-items: center; text-align: center")}>
       <div style={css("font-size: 31px; font-weight: 700; line-height: 1.4; color: #7A6CFF")}>
        {phrase("안녕하세요, 저는 ")}
        <span style={css("font-family: 'Caprasimo', serif; font-weight: 400")}>
         Ditto
        </span>
        예요
       </div>
       <h1 style={css("margin: 0; font-size: 65px; line-height: 1.3; font-weight: 700; color: #14194D; word-break: keep-all")}>
        써 본 화장품이 내 피부를 알려 줘요.
       </h1>
       <div style={css("font-size: 31px; font-weight: 400; line-height: 1.5; color: #4A4F73; word-break: keep-all")}>
        몇 개만 알려 주시면, 나를 닮은 피부 Twin을 만들어 드릴게요.
       </div>
      </div>
      <Link className="cta" to="/onboarding/good" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 64px; font-size: 29px; padding: 6px 40px;")}>
       좋아요, 시작할게요
       <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 10h12M11 5l5 5-5 5" />
       </svg>
      </Link>
      <div style={css("margin-top: -10px; font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       약 3분이면 끝나요
      </div>
     </div>
    </div>
   </div>
  </div>
  );
}
 