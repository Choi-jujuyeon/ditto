import { getLocale as activeLocale } from "@shared/i18n";
// Ditto 디자인의 try-layer.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import DittoHeader from "./DittoHeader";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { getPick, loadTryData } from "./data";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";
import { wireLayer } from "./wire";

export default function TryLayer() {
  const root = useRef<HTMLDivElement>(null);
  // 고른 두 제품의 전성분과 Twin Test(겹쳐 바르기) 결과. 한 번만 묻는다
  const data = useQuery({
    queryKey: ["try-layer", getPick().A, getPick().B],
    queryFn: async () => {
      const d = await loadTryData();
      const resultLanguage = activeLocale();
      const test = await api.request<components["schemas"]["TwinTestOut"]>("/twin/tests", { body: { kind: "COMBINATION", productId: d.B.id, withProductIds: [d.A.id] } }).catch(() => undefined);
      return { d, test, resultLanguage };
    },
    // A language change can remount this view. Reuse completed test IDs.
    staleTime: Infinity,
    refetchOnMount: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: false,
  });
  const gate = useWireGate(root, data, { wait: "내 Twin에 발라 보고 있어요. 몇 초 걸려요." }, (r, c) => data.data && wireLayer(data.data.d, data.data.test, data.data.resultLanguage)(r, c), wireU);
  useTitle("Ditto · 겹쳐 바르기 결과");
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: 2280px; box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
   <DittoHeader />
   <div data-body style={css("flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 40px; padding-bottom: 64px; display: flex; flex-direction: column; gap: 30px")}>
    <div style={css("display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 20px")}>
     <div style={css("display: flex; flex-direction: column; gap: 8px")}>
      <h1 className="pop" style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 54px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
       Result
      </h1>
      <svg width="220" height="18" viewBox="0 0 188 16" fill="none" aria-hidden="true">
       <path d="M4 9q11-10 22 0t22 0 22 0 22 0 22 0 22 0 22 0 22 0" stroke="#7A6CFF" strokeWidth="6" strokeLinecap="round" />
      </svg>
      <div style={css("font-size: 36px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       A 수분크림을 바르고, B 수분크림을 덧발랐어요
      </div>
      <div style={css("font-size: 26px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       아침 · 메이크업 전 · 보통 양
      </div>
     </div>
     <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
      <Link to="/try" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D")}>
       다시 고르기
      </Link>
     </div>
    </div>
    <div style={css("display: flex; flex-wrap: wrap; gap: 20px; justify-content: center; align-items: flex-start")}>
     <div style={css("display: flex; flex-direction: column; align-items: center; gap: 12px")}>
      <div style={css("position: relative; flex-shrink: 0; width: 390px; height: 390px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 390px; height: 390px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 50px; top: 47px")}>
         <div style={css("position: relative; width: 290px; height: 354px")}>
          <div style={css("position: absolute; left: -41px; top: 232px; width: 371px; height: 162px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 104px; top: 191px; width: 81px; height: 64px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 290px; height: 244px")}>
           <div style={css("position: absolute; left: 9px; top: 104px; width: 46px; height: 58px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 235px; top: 104px; width: 46px; height: 58px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 29px; top: 0; width: 232px; height: 244px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -12px -17px 29px rgba(80,40,110,0.32), inset 9px 12px 23px rgba(255,255,255,0.45), 0 20px 35px -14px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 37px; top: 17px; width: 74px; height: 39px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 19px; top: 141px; width: 60px; height: 44px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 153px; top: 141px; width: 60px; height: 44px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 12px; top: 122px; width: 70px; height: 68px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
            <div style={css("position: absolute; left: 151px; top: 122px; width: 70px; height: 68px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
            <div style={css("position: absolute; left: 102px; top: 214px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 121px; top: 219px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 135px; top: 209px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 172px; top: 161px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 181px; top: 171px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div className="brow" style={css("position: absolute; left: 46px; top: 66px; width: 46px; height: 13px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 139px; top: 66px; width: 46px; height: 13px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 46px; top: 90px; width: 46px; height: 46px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 7px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 13px; top: 13px; width: 21px; height: 21px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 139px; top: 90px; width: 46px; height: 46px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 7px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 13px; top: 13px; width: 21px; height: 21px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 104px; top: 122px; width: 23px; height: 49px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 97px; top: 185px; width: 37px; height: 14px; border-bottom: 3px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
          </div>
         </div>
        </div>
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center")}>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        지금 내 Twin
       </div>
       <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
        건조함 · 붉어짐 조금
       </div>
      </div>
     </div>
     <div aria-hidden="true" style={css("align-self: center; font-family: 'Caprasimo', serif; font-size: 48px; color: #7A6CFF")}>
      →
     </div>
     <div style={css("display: flex; flex-direction: column; align-items: center; gap: 12px")}>
      <div style={css("position: relative; flex-shrink: 0; width: 390px; height: 390px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 390px; height: 390px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 50px; top: 47px")}>
         <div style={css("position: relative; width: 290px; height: 354px")}>
          <div style={css("position: absolute; left: -41px; top: 232px; width: 371px; height: 162px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 104px; top: 191px; width: 81px; height: 64px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 290px; height: 244px")}>
           <div style={css("position: absolute; left: 9px; top: 104px; width: 46px; height: 58px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 235px; top: 104px; width: 46px; height: 58px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 29px; top: 0; width: 232px; height: 244px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -12px -17px 29px rgba(80,40,110,0.32), inset 9px 12px 23px rgba(255,255,255,0.45), 0 20px 35px -14px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 37px; top: 17px; width: 74px; height: 39px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 19px; top: 141px; width: 60px; height: 44px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 153px; top: 141px; width: 60px; height: 44px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div className="dewin" style={css("position: absolute; left: 28px; top: 141px; width: 46px; height: 19px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(-18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 158px; top: 141px; width: 46px; height: 19px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 93px; top: 29px; width: 51px; height: 21px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(0deg);")}></div>
            <div style={css("position: absolute; left: 102px; top: 214px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 121px; top: 219px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 135px; top: 209px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 172px; top: 161px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 181px; top: 171px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div className="brow" style={css("position: absolute; left: 46px; top: 66px; width: 46px; height: 13px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 139px; top: 66px; width: 46px; height: 13px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 46px; top: 90px; width: 46px; height: 46px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 7px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 13px; top: 13px; width: 21px; height: 21px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 139px; top: 90px; width: 46px; height: 46px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 7px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 13px; top: 13px; width: 21px; height: 21px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 104px; top: 122px; width: 23px; height: 49px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 97px; top: 185px; width: 37px; height: 14px; border-bottom: 3px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
          </div>
         </div>
        </div>
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center")}>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        A 수분크림을 바른 뒤
       </div>
       <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
        건조함이 채워졌어요
       </div>
      </div>
     </div>
     <div aria-hidden="true" style={css("align-self: center; font-family: 'Caprasimo', serif; font-size: 48px; color: #7A6CFF")}>
      →
     </div>
     <div style={css("display: flex; flex-direction: column; align-items: center; gap: 12px")}>
      <div style={css("position: relative; flex-shrink: 0; width: 390px; height: 390px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 390px; height: 390px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 50px; top: 47px")}>
         <div style={css("position: relative; width: 290px; height: 354px")}>
          <div style={css("position: absolute; left: -41px; top: 232px; width: 371px; height: 162px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 104px; top: 191px; width: 81px; height: 64px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 290px; height: 244px")}>
           <div style={css("position: absolute; left: 9px; top: 104px; width: 46px; height: 58px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 235px; top: 104px; width: 46px; height: 58px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 29px; top: 0; width: 232px; height: 244px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -12px -17px 29px rgba(80,40,110,0.32), inset 9px 12px 23px rgba(255,255,255,0.45), 0 20px 35px -14px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 37px; top: 17px; width: 74px; height: 39px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 19px; top: 141px; width: 60px; height: 44px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 153px; top: 141px; width: 60px; height: 44px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div className="dewin" style={css("position: absolute; left: 28px; top: 141px; width: 46px; height: 19px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(-18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 158px; top: 141px; width: 46px; height: 19px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(18deg);")}></div>
            <div className="dewin" style={css("position: absolute; left: 93px; top: 29px; width: 51px; height: 21px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(0deg);")}></div>
            <div style={css("position: absolute; left: 0px; top: 0px; width: 232px; height: 244px; border-radius: 50%; background: radial-gradient(circle at 45% 42%, rgba(255,255,255,0.45), rgba(255,255,255,0) 62%);")}></div>
            <div style={css("position: absolute; left: 102px; top: 214px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 121px; top: 219px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 135px; top: 209px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 172px; top: 161px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 181px; top: 171px; width: 6px; height: 6px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div className="ping" style={css("position: absolute; left: 153px; top: 136px; width: 46px; height: 46px; border-radius: 50%; border: 3px solid #FF7A1A;")}></div>
            <div style={css("position: absolute; left: 153px; top: 136px; width: 46px; height: 46px; border-radius: 50%; border: 3px solid #FF7A1A; background: rgba(255,122,26,0.12);")}></div>
            <div className="brow" style={css("position: absolute; left: 46px; top: 66px; width: 46px; height: 13px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 139px; top: 66px; width: 46px; height: 13px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 46px; top: 90px; width: 46px; height: 46px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 7px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 13px; top: 13px; width: 21px; height: 21px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 139px; top: 90px; width: 46px; height: 46px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 7px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 13px; top: 13px; width: 21px; height: 21px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 104px; top: 122px; width: 23px; height: 49px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 97px; top: 185px; width: 37px; height: 14px; border-bottom: 3px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
          </div>
         </div>
        </div>
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center")}>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        B 수분크림까지 덧바른 뒤
       </div>
       <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
        무거워지고 향료 주의
       </div>
      </div>
     </div>
    </div>
    <div className="pop" style={css("box-sizing: border-box; background: #14194D; border-radius: 32px; padding: 30px 36px; display: flex; flex-wrap: wrap; align-items: center; gap: 24px")}>
     <div aria-hidden="true" style={css("position: relative; flex-shrink: 0; width: 125px; height: 118px; --bu: 0.45px;")}>
      <div className="botshadow" style={css("position: absolute; left: 36px; bottom: 0; width: 52px; height: 8px; border-radius: 50%; background: radial-gradient(ellipse, rgba(122,108,255,0.45), rgba(122,108,255,0) 70%)")}></div>
      <div className="botorbit" style={css("position: absolute; left: 10px; top: 0; width: 104px; height: 104px")}>
       <div className="twinkle" style={css("position: absolute; left: 49px; top: -3px; width: 6px; height: 6px; border-radius: 50%; background: #FFFFFF; box-shadow: 0 0 6px #FFFFFF; animation-delay: 0s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 94px; top: 75px; width: 6px; height: 6px; border-radius: 50%; background: #FF8AC4; box-shadow: 0 0 6px #FF8AC4; animation-delay: 0.6s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 4px; top: 75px; width: 6px; height: 6px; border-radius: 50%; background: #8FD0FF; box-shadow: 0 0 6px #8FD0FF; animation-delay: 1.2s")}></div>
       <svg className="twinkle" width="10" height="10" viewBox="0 0 26 26" style={css("position: absolute; left: 89px; top: 14px; animation-delay: .9s")}>
        <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" />
       </svg>
      </div>
      <div className="botfloat" style={css("position: absolute; left: 17px; top: 7px; width: 90px; height: 90px")}>
       <div className="glow" style={css("position: absolute; left: -22px; top: -18px; width: 135px; height: 135px; border-radius: 50%; background: radial-gradient(circle, rgba(255,95,168,0.38), rgba(30,155,255,0.26) 45%, rgba(255,255,255,0) 70%); filter: blur(7px)")}></div>
       <div className="spin shard" aria-hidden="true" style={css("position: absolute; left: -25%; top: -25%; width: 150%; height: 150%; border-radius: 50%; background: conic-gradient(from 0deg, rgba(143,208,255,0) 0deg, rgba(143,208,255,0.85) 35deg, rgba(143,208,255,0) 70deg, rgba(181,140,255,0) 120deg, rgba(181,140,255,0.6) 150deg, rgba(181,140,255,0) 180deg, rgba(255,138,196,0) 220deg, rgba(255,138,196,0.75) 250deg, rgba(255,138,196,0) 285deg); -webkit-mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); filter: blur(6px); opacity: 0.6")}></div>
       <div className="botsquash" style={css("position: absolute; left: 0; top: 0; width: 90px; height: 90px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 72% 72%, #FF2D55 0%, rgba(255,45,85,0) 48%), radial-gradient(circle at 22% 72%, #2F6BFF 0%, rgba(47,107,255,0) 52%), radial-gradient(circle at 75% 22%, #B58CFF 0%, rgba(181,140,255,0) 50%), radial-gradient(circle at 50% 50%, #FF8AC4 0%, #7A6CFF 100%); box-shadow: inset -5px -7px 16px rgba(20,25,77,0.35), inset 4px 4px 14px rgba(255,255,255,0.55), 0 14px 27px -9px rgba(122,108,255,0.55)")}>
        <div className="spin" style={css("position: absolute; left: -20%; top: -20%; width: 140%; height: 140%; background: conic-gradient(from 0deg, rgba(255,255,255,0) 0deg, rgba(255,255,255,0.7) 60deg, rgba(255,95,168,0.55) 140deg, rgba(30,155,255,0.6) 220deg, rgba(255,255,255,0) 300deg); filter: blur(6px); mix-blend-mode: screen; opacity: 0.75")}></div>
        <div style={css("position: absolute; left: 16%; top: 10%; width: 34%; height: 22%; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.9), rgba(255,255,255,0) 70%); transform: rotate(-25deg)")}></div>
        <div className="boteyes" style={css("position: absolute; left: 0; top: 0; width: 90px; height: 90px")}>
         <div className="blink" style={css("position: absolute; left: 36px; top: 36px; width: 7px; height: 14px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
         <div className="blink" style={css("position: absolute; left: 48px; top: 36px; width: 7px; height: 14px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
        </div>
       </div>
      </div>
     </div>
     <div style={css("flex: 1 1 600px; display: flex; flex-direction: column; gap: 8px")}>
      <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #FFFFFF;")}>
       Ditto의 의견
      </div>
      <div style={css("font-size: 34px; font-weight: 700; line-height: 1.5; color: #FFFFFF;line-height: 1.5;")}>
       A만 발라도 건조함은 충분히 채워져요. B를 덧바르면 시어버터와 디메치콘이 겹쳐 무거워지고, B의 향료는 꼭 피하시는 성분이에요.
      </div>
     </div>
     <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
      <button type="button" data-toast="A 수분크림만 바르는 것으로 정했어요." className="cta" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
       A만 바르기
      </button>
      <Link className="cta" to="/try/compare" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
       A vs B 비교하기
       <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 10h12M11 5l5 5-5 5" />
       </svg>
      </Link>
     </div>
    </div>
    <div data-dyn="steps" style={css("display: flex; flex-direction: column; gap: 14px")}></div>
    <div data-dyn="overlap" style={css("display: flex; flex-direction: column; gap: 14px")}></div>
    <div style={css("display: flex; flex-wrap: wrap; gap: 8px; align-items: center;")}>
     <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
      근거
     </div>
     <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFD92E; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
      직접 조합 후기 없음
     </span>
     <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
      성분 비교
     </span>
     <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
      비슷한 조합 후기 [n]건
     </span>
     <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFD92E; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
      AI 추론
     </span>
    </div>
    <div style={css("box-sizing: border-box; background: #F6F7FB; border-radius: 20px; padding: 16px 20px; display: flex; flex-direction: column; gap: 8px")}>
     <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
      어떻게 판단했나요
     </div>
     <div style={css("display: flex; flex-wrap: wrap; align-items: center; gap: 6px")}>
      <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFFFFF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
       내 Twin 불러오기
      </span>
      {" → "}
      <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFFFFF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
       A·B 전성분 불러오기
      </span>
      {" → "}
      <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFFFFF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
       꼭 피함 대조
      </span>
      {" → "}
      <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFFFFF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
       성분 겹침 계산
      </span>
      {" → "}
      <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFFFFF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
       후기 찾기
      </span>
     </div>
    </div>
    <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
     <Link className="cta" to="/ingredients" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
      B 성분 자세히 보기
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
     <button type="button" data-toast="리포트에 저장했어요." data-done="저장됨" className="cta" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
      리포트에 저장
     </button>
    </div>
    <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
     성분과 후기를 바탕으로 한 예상이에요. 실제 피부 반응을 예측하거나 효과를 보장하지 않아요.
    </div>
   </div>
  </div>
  );
}
