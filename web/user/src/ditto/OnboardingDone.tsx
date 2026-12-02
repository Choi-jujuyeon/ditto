import { getLocale as activeLocale, t } from "@shared/i18n";
// Ditto 디자인의 onboarding-done.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import { useName } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { wireDone } from "./onb-wire";
import { twinView } from "./twin-data";
import { css, img, useTitle, useWireGate } from "@shared/ditto/runtime";

export default function OnboardingDone() {
  const name = useName();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const twin = useQuery({ queryKey: ["twin"], queryFn: () => api.request<components["schemas"]["Twin"]>("/twin"), retry: false });
  const gate = useWireGate(root, twin, { top: 0 }, wireDone(twinView(twin.data)));
  useTitle("Ditto · Twin 탄생");
  return (
  <div ref={root} data-body style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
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
   <div style={css("position: relative; flex: 1; width: 100%; max-width: 1180px; margin: 0 auto; box-sizing: border-box; padding: 0 64px 8px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px")}>
    <img src={img("7189d9c5d19956bad749ec88b1fa96eb")} alt="" aria-hidden="true" className="drop" style={css("--r: -10deg; animation-delay: 0.6s; position: absolute; left: 18%; top: 120px; width: 160px; height: 103px; transform: rotate(-10deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
    <img src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" aria-hidden="true" className="drop" style={css("--r: 10deg; animation-delay: 0.8s; position: absolute; right: 18%; top: 150px; width: 150px; height: 82px; transform: rotate(10deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
    <img src={img("c64580593156b10935f077b8f707d011")} alt="" aria-hidden="true" className="drop" style={css("--r: 8deg; animation-delay: 1.0s; position: absolute; left: 24%; top: 640px; width: 90px; height: 56px; transform: rotate(8deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
    <div style={css("position: relative; zoom: 0.82")}>
     <div aria-hidden="true" style={css("position: absolute; z-index: 2; right: -40px; top: -10px; width: 130px; height: 130px; display: flex; align-items: center; justify-content: center")}>
      <svg className="spin" width="130" height="130" viewBox="0 0 130 130" style={css("position: absolute; left: 0; top: 0")}>
       <polygon points="127.0,65.0 110.6,75.4 120.9,91.9 101.6,94.2 103.7,113.5 85.3,107.2 78.8,125.4 65.0,111.8 51.2,125.4 44.7,107.2 26.3,113.5 28.4,94.2 9.1,91.9 19.4,75.4 3.0,65.0 19.4,54.6 9.1,38.1 28.4,35.8 26.3,16.5 44.7,22.8 51.2,4.6 65.0,18.2 78.8,4.6 85.3,22.8 103.7,16.5 101.6,35.8 120.9,38.1 110.6,54.6" fill="#FFD92E" stroke="#14194D" strokeWidth="2.5" strokeLinejoin="round" />
      </svg>
      <div style={css("position: relative; font-family: 'Caprasimo', serif; font-size: 18px; color: #14194D; transform: rotate(-10deg)")}>
       HELLO TWIN
      </div>
     </div>
     <div style={css("position: relative; flex-shrink: 0; width: 700px; height: 700px")}>
      <div style={css("position: absolute; left: 0; top: 0; width: 700px; height: 700px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
       <div className="float" style={css("position: absolute; left: 100px; top: 84px")}>
        <div style={css("position: relative; width: 500px; height: 610px")}>
         <div style={css("position: absolute; left: -70px; top: 400px; width: 640px; height: 250px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
         <div style={css("position: absolute; left: 180px; top: 330px; width: 140px; height: 110px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
         <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 500px; height: 420px")}>
          <div style={css("position: absolute; left: 15px; top: 180px; width: 80px; height: 100px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
          <div style={css("position: absolute; left: 405px; top: 180px; width: 80px; height: 100px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
          <div style={css("position: absolute; left: 50px; top: 0; width: 400px; height: 420px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -20px -30px 50px rgba(80,40,110,0.32), inset 15px 20px 40px rgba(255,255,255,0.45), 0 35px 60px -25px rgba(20,25,77,0.45)")}>
           <div style={css("position: absolute; left: 64px; top: 29px; width: 128px; height: 67px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
           <div style={css("position: absolute; left: 32px; top: 244px; width: 104px; height: 76px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
           <div style={css("position: absolute; left: 264px; top: 244px; width: 104px; height: 76px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
           <div style={css("position: absolute; left: 20px; top: 210px; width: 120px; height: 118px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
           <div style={css("position: absolute; left: 260px; top: 210px; width: 120px; height: 118px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
           <div style={css("position: absolute; left: 176px; top: 370px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 208px; top: 378px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 232px; top: 361px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 296px; top: 277px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 312px; top: 294px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div className="brow" style={css("position: absolute; left: 80px; top: 113px; width: 80px; height: 23px")}>
            <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
           </div>
           <div className="brow" style={css("position: absolute; left: 240px; top: 113px; width: 80px; height: 23px")}>
            <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
           </div>
           <div className="blink" style={css("position: absolute; left: 80px; top: 155px; width: 80px; height: 80px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 6px 12px rgba(20,25,77,0.3)")}>
            <div className="look" style={css("position: absolute; left: 23px; top: 22px; width: 37px; height: 37px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
             <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
            </div>
           </div>
           <div className="blink" style={css("position: absolute; left: 240px; top: 155px; width: 80px; height: 80px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 6px 12px rgba(20,25,77,0.3)")}>
            <div className="look" style={css("position: absolute; left: 23px; top: 22px; width: 37px; height: 37px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
             <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
            </div>
           </div>
           <div style={css("position: absolute; left: 180px; top: 210px; width: 40px; height: 84px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
           <div style={css("position: absolute; left: 168px; top: 319px; width: 64px; height: 24px; border-bottom: 6px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
          </div>
          <div style={css("position: absolute; left: 235px; top: 85px; width: 30px; height: 30px")}>
           <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #B58CFF;")}></div>
           <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #B58CFF; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
            1
           </div>
          </div>
          <div style={css("position: absolute; left: 115px; top: 265px; width: 30px; height: 30px")}>
           <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #FF5FA8;")}></div>
           <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #FF5FA8; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
            2
           </div>
          </div>
          <div style={css("position: absolute; left: 345px; top: 245px; width: 30px; height: 30px")}>
           <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #2FD18A;")}></div>
           <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #2FD18A; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
            3
           </div>
          </div>
          <div style={css("position: absolute; left: 235px; top: 355px; width: 30px; height: 30px")}>
           <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #FF7A1A;")}></div>
           <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #FF7A1A; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
            4
           </div>
          </div>
         </div>
        </div>
       </div>
      </div>
      <div className="rise" style={css("position: absolute; z-index: 3; left: -30px; top: 40px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
       <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #B58CFF; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
        1
       </span>
       <div style={css("display: flex; flex-direction: column; gap: 2px")}>
        <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         건성 · 조금 예민함
        </div>
        <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
         잘 맞은 제품 성분으로 추정
        </div>
       </div>
      </div>
      <div className="rise" style={css("position: absolute; z-index: 3; left: 500px; top: 40px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
       <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #FF5FA8; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
        2
       </span>
       <div style={css("display: flex; flex-direction: column; gap: 2px")}>
        <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap")}>
         건조함 · 속당김
        </div>
        <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
         내가 고른 고민
        </div>
       </div>
      </div>
      <div className="rise" style={css("position: absolute; z-index: 3; left: -30px; top: 470px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
       <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #2FD18A; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
        3
       </span>
       <div style={css("display: flex; flex-direction: column; gap: 2px")}>
        <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         {t("잘 맞는 성분", "Works for me")}
        </div>
        <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
         판테놀 · 세라마이드엔피
        </div>
       </div>
      </div>
      <div className="rise" style={css("position: absolute; z-index: 3; left: 500px; top: 470px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
       <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #FF7A1A; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
        4
       </span>
       <div style={css("display: flex; flex-direction: column; gap: 2px")}>
        <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         꼭 피함
        </div>
        <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
         향료 · 에탄올
        </div>
       </div>
      </div>
     </div>
    </div>
    <div style={css("display: flex; align-items: center; gap: 16px")}>
     <div aria-hidden="true" style={css("position: relative; flex-shrink: 0; width: 111px; height: 105px; --bu: 0.45px;")}>
      <div className="botshadow" style={css("position: absolute; left: 32px; bottom: 0; width: 46px; height: 8px; border-radius: 50%; background: radial-gradient(ellipse, rgba(122,108,255,0.45), rgba(122,108,255,0) 70%)")}></div>
      <div className="botorbit" style={css("position: absolute; left: 9px; top: 0; width: 92px; height: 92px")}>
       <div className="twinkle" style={css("position: absolute; left: 43px; top: -3px; width: 6px; height: 6px; border-radius: 50%; background: #FFFFFF; box-shadow: 0 0 6px #FFFFFF; animation-delay: 0s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 83px; top: 66px; width: 6px; height: 6px; border-radius: 50%; background: #FF8AC4; box-shadow: 0 0 6px #FF8AC4; animation-delay: 0.6s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 3px; top: 66px; width: 6px; height: 6px; border-radius: 50%; background: #8FD0FF; box-shadow: 0 0 6px #8FD0FF; animation-delay: 1.2s")}></div>
       <svg className="twinkle" width="10" height="10" viewBox="0 0 26 26" style={css("position: absolute; left: 79px; top: 12px; animation-delay: .9s")}>
        <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" />
       </svg>
      </div>
      <div className="botfloat" style={css("position: absolute; left: 15px; top: 6px; width: 80px; height: 80px")}>
       <div className="glow" style={css("position: absolute; left: -20px; top: -16px; width: 120px; height: 120px; border-radius: 50%; background: radial-gradient(circle, rgba(255,95,168,0.38), rgba(30,155,255,0.26) 45%, rgba(255,255,255,0) 70%); filter: blur(6px)")}></div>
       <div className="spin shard" aria-hidden="true" style={css("position: absolute; left: -25%; top: -25%; width: 150%; height: 150%; border-radius: 50%; background: conic-gradient(from 0deg, rgba(143,208,255,0) 0deg, rgba(143,208,255,0.85) 35deg, rgba(143,208,255,0) 70deg, rgba(181,140,255,0) 120deg, rgba(181,140,255,0.6) 150deg, rgba(181,140,255,0) 180deg, rgba(255,138,196,0) 220deg, rgba(255,138,196,0.75) 250deg, rgba(255,138,196,0) 285deg); -webkit-mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); filter: blur(6px); opacity: 0.6")}></div>
       <div className="botsquash" style={css("position: absolute; left: 0; top: 0; width: 80px; height: 80px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 72% 72%, #FF2D55 0%, rgba(255,45,85,0) 48%), radial-gradient(circle at 22% 72%, #2F6BFF 0%, rgba(47,107,255,0) 52%), radial-gradient(circle at 75% 22%, #B58CFF 0%, rgba(181,140,255,0) 50%), radial-gradient(circle at 50% 50%, #FF8AC4 0%, #7A6CFF 100%); box-shadow: inset -5px -6px 14px rgba(20,25,77,0.35), inset 4px 4px 12px rgba(255,255,255,0.55), 0 12px 24px -8px rgba(122,108,255,0.55)")}>
        <div className="spin" style={css("position: absolute; left: -20%; top: -20%; width: 140%; height: 140%; background: conic-gradient(from 0deg, rgba(255,255,255,0) 0deg, rgba(255,255,255,0.7) 60deg, rgba(255,95,168,0.55) 140deg, rgba(30,155,255,0.6) 220deg, rgba(255,255,255,0) 300deg); filter: blur(6px); mix-blend-mode: screen; opacity: 0.75")}></div>
        <div style={css("position: absolute; left: 16%; top: 10%; width: 34%; height: 22%; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.9), rgba(255,255,255,0) 70%); transform: rotate(-25deg)")}></div>
        <div className="boteyes" style={css("position: absolute; left: 0; top: 0; width: 80px; height: 80px")}>
         <div className="blink" style={css("position: absolute; left: 32px; top: 32px; width: 6px; height: 13px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
         <div className="blink" style={css("position: absolute; left: 42px; top: 32px; width: 6px; height: 13px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
        </div>
       </div>
      </div>
     </div>
     <div>
      <div style={css("font-size: 55px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       내 피부 Twin이 생겼어요
      </div>
      <div style={css("font-size: 27px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       이제 새 제품을 사기 전에, Twin 얼굴에 먼저 발라 볼 수 있어요.
      </div>
     </div>
    </div>
   </div>
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 0; padding-bottom: 28px")}>
    <span></span>
    <div style={css("display: flex; gap: 12px")}>
     <Link className="cta" to="/try" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 64px; font-size: 26px;")}>
      바로 발라 보기
     </Link>
     <Link className="cta" to="/twin" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 64px; font-size: 29px; padding: 6px 40px;")}>
      내 Twin 보러 가기
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
   </div>
  </div>
  );
}
