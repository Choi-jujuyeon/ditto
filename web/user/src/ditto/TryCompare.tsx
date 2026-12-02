import { getLocale as activeLocale } from "@shared/i18n";
// Ditto 디자인의 try-compare.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import DittoHeader from "./DittoHeader";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { getPick, loadTryData } from "./data";
import { css, img, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireCompare } from "./wire";

export default function TryCompare() {
  const root = useRef<HTMLDivElement>(null);
  // 고른 두 제품의 전성분과 Twin Test(제품 하나씩) 결과. 한 번만 묻는다
  const data = useQuery({
    queryKey: ["try-compare", getPick().A, getPick().B],
    queryFn: async () => {
      const d = await loadTryData();
      const resultLanguage = activeLocale();
      const ask = (productId: string) => api.request<components["schemas"]["TwinTestOut"]>("/twin/tests", { body: { kind: "PRODUCT", productId } }).catch(() => undefined);
      const [a, b] = await Promise.all([ask(d.A.id), ask(d.B.id)]);
      return { d, a, b, resultLanguage };
    },
    // A language change can remount this view. Reuse completed test IDs.
    staleTime: Infinity,
    refetchOnMount: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: false,
  });
  const gate = useWireGate(root, data, { wait: "내 Twin에 발라 보고 있어요. 몇 초 걸려요." }, (r, c) => data.data && wireCompare(data.data.d, data.data.a, data.data.b, data.data.resultLanguage)(r, c));
  useTitle("Ditto · A vs B 비교");
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: 1900px; box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
   <DittoHeader />
   <div data-body style={css("flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 40px; padding-bottom: 64px; display: flex; flex-direction: column; gap: 30px")}>
    <div style={css("display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 20px")}>
     <div style={css("display: flex; flex-direction: column; gap: 8px")}>
      <h1 className="pop" style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 54px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
       A vs B
      </h1>
      <svg width="220" height="18" viewBox="0 0 188 16" fill="none" aria-hidden="true">
       <path d="M4 9q11-10 22 0t22 0 22 0 22 0 22 0 22 0 22 0 22 0" stroke="#7A6CFF" strokeWidth="6" strokeLinecap="round" />
      </svg>
      <div style={css("font-size: 36px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       A와 B, 내 Twin에는 뭐가 맞을까요
      </div>
      <div style={css("font-size: 26px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       수분크림 두 개를 각각 발라 봤어요.
      </div>
     </div>
     <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
      <Link to="/try" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D")}>
       다시 고르기
      </Link>
     </div>
    </div>
    <div style={css("display: flex; flex-wrap: wrap; gap: 28px; justify-content: center; align-items: center")}>
     <div style={css("position: relative; display: flex; flex-direction: column; align-items: center; gap: 12px")}>
      <div style={css("position: absolute; z-index: 3; left: 50%; top: -18px; transform: translateX(-50%); white-space: nowrap")}>
       <span style={css("display: inline-flex; align-items: center; font-size: 23px; font-weight: 700; color: #14194D; background: #FFD92E; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
        내 Twin에 더 잘 맞아요
       </span>
      </div>
      <div style={css("position: relative; flex-shrink: 0; width: 540px; height: 540px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 540px; height: 540px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #E8FBF2 50%, #BFF0DA 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 70px; top: 65px")}>
         <div style={css("position: relative; width: 400px; height: 488px")}>
          <div style={css("position: absolute; left: -56px; top: 320px; width: 512px; height: 208px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 144px; top: 264px; width: 112px; height: 88px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 400px; height: 336px")}>
           <div style={css("position: absolute; left: 12px; top: 144px; width: 64px; height: 80px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 324px; top: 144px; width: 64px; height: 80px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 40px; top: 0; width: 320px; height: 336px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -16px -24px 40px rgba(80,40,110,0.32), inset 12px 16px 32px rgba(255,255,255,0.45), 0 28px 48px -20px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 51px; top: 24px; width: 102px; height: 54px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 26px; top: 195px; width: 83px; height: 61px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 211px; top: 195px; width: 83px; height: 61px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div className="dewin" style={css("position: absolute; left: 38px; top: 195px; width: 64px; height: 27px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(-18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 218px; top: 195px; width: 64px; height: 27px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 128px; top: 40px; width: 70px; height: 30px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(0deg);")}></div>
            <div style={css("position: absolute; left: 141px; top: 296px; width: 9px; height: 9px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 166px; top: 302px; width: 9px; height: 9px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 186px; top: 289px; width: 9px; height: 9px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 236px; top: 221px; width: 9px; height: 9px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 250px; top: 235px; width: 9px; height: 9px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div className="brow" style={css("position: absolute; left: 64px; top: 91px; width: 64px; height: 19px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 192px; top: 91px; width: 64px; height: 19px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 64px; top: 124px; width: 64px; height: 64px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 5px 10px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 19px; top: 17px; width: 29px; height: 29px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 192px; top: 124px; width: 64px; height: 64px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 5px 10px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 19px; top: 17px; width: 29px; height: 29px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 144px; top: 168px; width: 32px; height: 67px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 134px; top: 255px; width: 51px; height: 19px; border-bottom: 5px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
          </div>
         </div>
        </div>
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 10px")}>
       <img src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 88px; height: 48px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
       <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        A 수분크림을 바른 Twin
       </div>
      </div>
     </div>
     <div aria-hidden="true" style={css("font-family: 'Caprasimo', serif; font-size: 64px; color: #7A6CFF")}>
      vs
     </div>
     <div style={css("display: flex; flex-direction: column; align-items: center; gap: 12px")}>
      <div style={css("position: relative; flex-shrink: 0; width: 540px; height: 540px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 540px; height: 540px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #FFF1E6 50%, #FFD6B8 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 70px; top: 65px")}>
         <div style={css("position: relative; width: 400px; height: 488px")}>
          <div style={css("position: absolute; left: -56px; top: 320px; width: 512px; height: 208px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 144px; top: 264px; width: 112px; height: 88px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 400px; height: 336px")}>
           <div style={css("position: absolute; left: 12px; top: 144px; width: 64px; height: 80px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 324px; top: 144px; width: 64px; height: 80px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 40px; top: 0; width: 320px; height: 336px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -16px -24px 40px rgba(80,40,110,0.32), inset 12px 16px 32px rgba(255,255,255,0.45), 0 28px 48px -20px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 51px; top: 24px; width: 102px; height: 54px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 26px; top: 195px; width: 83px; height: 61px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 211px; top: 195px; width: 83px; height: 61px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div className="dewin" style={css("position: absolute; left: 38px; top: 195px; width: 64px; height: 27px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(-18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 218px; top: 195px; width: 64px; height: 27px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 128px; top: 40px; width: 70px; height: 30px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(0deg);")}></div>
            <div className="ping" style={css("position: absolute; left: 211px; top: 188px; width: 64px; height: 64px; border-radius: 50%; border: 3px solid #FF7A1A;")}></div>
            <div style={css("position: absolute; left: 211px; top: 188px; width: 64px; height: 64px; border-radius: 50%; border: 3px solid #FF7A1A; background: rgba(255,122,26,0.12);")}></div>
            <div style={css("position: absolute; left: 16px; top: 168px; width: 96px; height: 94px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;opacity: .45;")}></div>
            <div className="brow" style={css("position: absolute; left: 64px; top: 91px; width: 64px; height: 19px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 192px; top: 91px; width: 64px; height: 19px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 64px; top: 124px; width: 64px; height: 64px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 5px 10px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 19px; top: 17px; width: 29px; height: 29px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 192px; top: 124px; width: 64px; height: 64px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 5px 10px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 19px; top: 17px; width: 29px; height: 29px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 144px; top: 168px; width: 32px; height: 67px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 134px; top: 255px; width: 51px; height: 19px; border-bottom: 5px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
          </div>
         </div>
        </div>
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 10px")}>
       <img src={img("bfafd58d169f37b627bd76680d8d9119")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 58px; height: 48px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
       <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        B 수분크림을 바른 Twin
       </div>
      </div>
     </div>
    </div>
    <div data-dyn="table"></div>
    <div data-dyn="reasons" style={css("display: flex; flex-wrap: wrap; gap: 20px")}></div>
    <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
     <Link className="cta" to="/report" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
      A로 정하기
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
     <Link className="cta" to="/try" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
      다른 제품과 비교
     </Link>
     <Link className="cta" to="/ingredients" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
      B 성분 자세히 보기
     </Link>
    </div>
    <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
     성분과 후기를 바탕으로 한 예상이에요. 실제 피부 반응을 예측하거나 효과를 보장하지 않아요.
    </div>
   </div>
  </div>
  );
}
