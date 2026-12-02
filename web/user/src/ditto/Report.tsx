import { RecentTests } from "./RecentTests";
import { twinSummary } from "../sample-copy";
// Ditto 디자인의 report.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import DittoHeader from "./DittoHeader";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { loadTryData } from "./data";
import { twinView } from "./twin-data";
import { wireReport } from "./twin-wire";
import { css, img, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";

export default function Report() {
  const root = useRef<HTMLDivElement>(null);
  // 내 제품의 전성분, Twin 기준, 발라 본 기록
  const data = useQuery({
    queryKey: ["report"],
    queryFn: async () => {
      const [d, tests] = await Promise.all([loadTryData(), api.request<components["schemas"]["TwinTestList"]>("/twin/tests")]);
      return { d, tests: tests.items };
    },
    retry: false,
  });
  const gate = useWireGate(root, data, {}, (r, c) => data.data && wireReport(twinView(data.data.d.twin), twinSummary(data.data.d.twin), data.data.d.mine)(r, c), wireU);
  useTitle("Ditto · 잘 맞았던 제품 리포트");
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: 2050px; box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
   <DittoHeader />
   <div data-body style={css("flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 40px; padding-bottom: 64px; display: flex; flex-direction: column; gap: 30px")}>
    <div style={css("display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 20px")}>
     <div style={css("display: flex; flex-direction: column; gap: 8px")}>
      <h1 className="pop" style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 54px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
       Report
      </h1>
      <svg width="220" height="18" viewBox="0 0 188 16" fill="none" aria-hidden="true">
       <path d="M4 9q11-10 22 0t22 0 22 0 22 0 22 0 22 0 22 0 22 0" stroke="#B58CFF" strokeWidth="6" strokeLinecap="round" />
      </svg>
      <div style={css("font-size: 36px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       나에게 잘 맞았던 제품
      </div>
      <div style={css("font-size: 26px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       등록한 제품 4개의 성분으로 만든 리포트예요.
      </div>
     </div>
     <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
      <button type="button" data-print="" className="cta" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
       리포트 저장
      </button>
     </div>
    </div>
    <div className="rise" style={css("animation-delay: 0.07s; box-sizing: border-box; background: linear-gradient(150deg, #EEF4FF 0%, #F3ECFF 100%); border-radius: 40px; padding: 36px 44px; display: flex; flex-wrap: wrap; align-items: center; gap: 40px")}>
     <div style={css("position: relative; flex-shrink: 0; width: 320px; height: 320px")}>
      <div style={css("position: absolute; left: 0; top: 0; width: 320px; height: 320px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
       <div className="float" style={css("position: absolute; left: 40px; top: 38px")}>
        <div style={css("position: relative; width: 240px; height: 293px")}>
         <div style={css("position: absolute; left: -34px; top: 192px; width: 307px; height: 141px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
         <div style={css("position: absolute; left: 86px; top: 158px; width: 67px; height: 53px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
         <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 240px; height: 202px")}>
          <div style={css("position: absolute; left: 7px; top: 86px; width: 38px; height: 48px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
          <div style={css("position: absolute; left: 194px; top: 86px; width: 38px; height: 48px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
          <div style={css("position: absolute; left: 24px; top: 0; width: 192px; height: 202px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -10px -14px 24px rgba(80,40,110,0.32), inset 7px 10px 19px rgba(255,255,255,0.45), 0 17px 29px -12px rgba(20,25,77,0.45)")}>
           <div style={css("position: absolute; left: 31px; top: 14px; width: 61px; height: 32px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
           <div style={css("position: absolute; left: 15px; top: 117px; width: 50px; height: 36px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
           <div style={css("position: absolute; left: 127px; top: 117px; width: 50px; height: 36px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
           <div className="dewin" style={css("position: absolute; left: 23px; top: 117px; width: 38px; height: 16px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(-18deg);")}></div>
           <div className="dewin" style={css("position: absolute; left: 131px; top: 117px; width: 38px; height: 16px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(18deg);")}></div>
           <div className="dewin" style={css("position: absolute; left: 77px; top: 24px; width: 42px; height: 18px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.95), rgba(255,255,255,0) 70%); transform: rotate(0deg);")}></div>
           <div style={css("position: absolute; left: 84px; top: 177px; width: 5px; height: 5px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 100px; top: 181px; width: 5px; height: 5px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 111px; top: 173px; width: 5px; height: 5px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 142px; top: 133px; width: 5px; height: 5px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div style={css("position: absolute; left: 150px; top: 141px; width: 5px; height: 5px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
           <div className="brow" style={css("position: absolute; left: 38px; top: 54px; width: 38px; height: 11px")}>
            <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
           </div>
           <div className="brow" style={css("position: absolute; left: 115px; top: 54px; width: 38px; height: 11px")}>
            <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
           </div>
           <div className="blink" style={css("position: absolute; left: 38px; top: 75px; width: 38px; height: 38px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 6px rgba(20,25,77,0.3)")}>
            <div className="look" style={css("position: absolute; left: 11px; top: 10px; width: 18px; height: 18px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
             <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
            </div>
           </div>
           <div className="blink" style={css("position: absolute; left: 115px; top: 75px; width: 38px; height: 38px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 3px 6px rgba(20,25,77,0.3)")}>
            <div className="look" style={css("position: absolute; left: 11px; top: 10px; width: 18px; height: 18px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
             <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
            </div>
           </div>
           <div style={css("position: absolute; left: 86px; top: 101px; width: 19px; height: 40px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
           <div style={css("position: absolute; left: 81px; top: 153px; width: 31px; height: 12px; border-bottom: 3px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
          </div>
         </div>
        </div>
       </div>
      </div>
     </div>
     <div style={css("flex: 1 1 600px; display: flex; flex-direction: column; gap: 12px")}>
      <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 30px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
       Summary
      </div>
      <div style={css("font-size: 39px; font-weight: 700; line-height: 1.5; color: #14194D;line-height: 1.45;")}>
       보습·장벽 성분이 든 제품이 잘 맞았어요.
       <br />
       향료와 에탄올이 든 제품에서는 따가움과 붉어짐이 있었어요.
      </div>
      <div style={css("display: flex; flex-wrap: wrap; gap: 8px; ")}>
       <span style={css("display: inline-flex; align-items: center; font-size: 22px; font-weight: 700; color: #14194D; background: #EEE5FF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
        건성 · 조금 예민함
       </span>
       <span style={css("display: inline-flex; align-items: center; font-size: 22px; font-weight: 700; color: #14194D; background: #FFD92E; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
        AI 추론
       </span>
      </div>
     </div>
    </div>
    <div style={css("display: flex; flex-direction: column; gap: 14px")}>
     <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
      잘 맞았던 제품
     </div>
     <div style={css("display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px")}>
      <div className="rise" style={css("animation-delay: 0.14s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 26px; display: flex; flex-direction: column; gap: 12px; ")}>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
         1
        </div>
        <img src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 147px; height: 80px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1")}>
         <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          A 수분크림
         </div>
         <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
          잘 맞아요
         </span>
        </div>
       </div>
       <div style={css("font-size: 26px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        보습·장벽 성분이 건조함과 속당김에 맞았어요
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #EEE5FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #B58CFF")}></span>
         세라마이드엔피
         <span style={css("font-weight: 400; color: #4A4F73")}>
          장벽
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
         판테놀
         <span style={css("font-weight: 400; color: #4A4F73")}>
          진정
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
         스쿠알란
         <span style={css("font-weight: 400; color: #4A4F73")}>
          보습
         </span>
        </span>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          보습
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          진정
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          가벼움
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
        </div>
       </div>
      </div>
      <div className="rise" style={css("animation-delay: 0.21s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 26px; display: flex; flex-direction: column; gap: 12px; ")}>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
         2
        </div>
        <img src={img("f30a849aa505621d6481bcd869e54776")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 45px; height: 80px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1")}>
         <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          C 토너
         </div>
         <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
          잘 맞아요
         </span>
        </div>
       </div>
       <div style={css("font-size: 26px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        진정 성분이 붉어짐 고민과 맞았어요
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
         병풀추출물
         <span style={css("font-weight: 400; color: #4A4F73")}>
          진정
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
         판테놀
         <span style={css("font-weight: 400; color: #4A4F73")}>
          진정
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
         알란토인
         <span style={css("font-weight: 400; color: #4A4F73")}>
          진정
         </span>
        </span>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          보습
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          진정
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          가벼움
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
        </div>
       </div>
      </div>
      <div className="rise" style={css("animation-delay: 0.28s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 26px; display: flex; flex-direction: column; gap: 12px; ")}>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
         3
        </div>
        <img src={img("dabb731a2d79e690682a1159d3476695")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 119px; height: 80px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1")}>
         <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          A 쿠션
         </div>
         <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
          잘 맞아요
         </span>
        </div>
       </div>
       <div style={css("font-size: 26px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        메이크업 중에도 보습 성분이 받쳐 줬어요
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
         히알루론산
         <span style={css("font-weight: 400; color: #4A4F73")}>
          보습
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
         판테놀
         <span style={css("font-weight: 400; color: #4A4F73")}>
          진정
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
         글리세린
         <span style={css("font-weight: 400; color: #4A4F73")}>
          보습
         </span>
        </span>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          보습
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #1E9BFF")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          진정
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #2FD18A")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 60px")}>
         <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
          가벼움
         </div>
        </div>
        <div style={css("display: flex; gap: 4px")}>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #FFD92E")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
         <div style={css("width: 26px; height: 12px; border-radius: 6px; background: #E4E6F0")}></div>
        </div>
       </div>
      </div>
     </div>
    </div>
    <div style={css("display: flex; flex-wrap: wrap; gap: 24px; align-items: flex-start")}>
     <div style={css("flex: 1.3 1 600px; display: flex; flex-direction: column; gap: 14px")}>
      <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       잘 맞은 제품에 자주 있던 성분
      </div>
      <div className="rise" style={css("animation-delay: 0.35s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 28px; display: flex; flex-direction: column; gap: 14px; ")}>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
          판테놀
          <span style={css("font-weight: 400; color: #4A4F73")}>
           진정
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 100%; height: 22px; border-radius: 11px; background: #2FD18A")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         3 / 3
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
          글리세린
          <span style={css("font-weight: 400; color: #4A4F73")}>
           보습
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 100%; height: 22px; border-radius: 11px; background: #1E9BFF")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         3 / 3
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #B9BDD3")}></span>
          디메치콘
          <span style={css("font-weight: 400; color: #4A4F73")}>
           사용감
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 67%; height: 22px; border-radius: 11px; background: #B9BDD3")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         2 / 3
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #EEE5FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #B58CFF")}></span>
          세라마이드엔피
          <span style={css("font-weight: 400; color: #4A4F73")}>
           장벽
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 33%; height: 22px; border-radius: 11px; background: #B58CFF")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         1 / 3
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
          히알루론산
          <span style={css("font-weight: 400; color: #4A4F73")}>
           보습
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 33%; height: 22px; border-radius: 11px; background: #1E9BFF")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         1 / 3
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
          병풀추출물
          <span style={css("font-weight: 400; color: #4A4F73")}>
           진정
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 33%; height: 22px; border-radius: 11px; background: #2FD18A")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         1 / 3
        </div>
       </div>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 240px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
          <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #1E9BFF")}></span>
          스쿠알란
          <span style={css("font-weight: 400; color: #4A4F73")}>
           보습
          </span>
         </span>
        </div>
        <div style={css("flex: 1; height: 22px; border-radius: 11px; background: #F6F7FB; overflow: hidden")}>
         <div className="grow" style={css("width: 33%; height: 22px; border-radius: 11px; background: #1E9BFF")}></div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
         1 / 3
        </div>
       </div>
      </div>
     </div>
     <div style={css("flex: 1 1 440px; display: flex; flex-direction: column; gap: 14px")}>
      <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       안 맞았던 제품
      </div>
      <div className="rise" style={css("animation-delay: 0.42s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 26px; display: flex; flex-direction: column; gap: 12px; ")}>
       <div style={css("display: flex; align-items: center; gap: 14px")}>
        <img src={img("7a273c2402ad1193d9201275355a5220")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 30px; height: 72px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1")}>
         <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          A 세럼
         </div>
         <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
          <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFE3F0; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
           따가웠어요
          </span>
          <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFE3F0; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
           붉어졌어요
          </span>
         </div>
        </div>
       </div>
       <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
        의심되는 성분
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #FFE1E3; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #F0323C")}></span>
         향료
         <span style={css("font-weight: 400; color: #4A4F73")}>
          꼭 피함
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #FF7A1A")}></span>
         에탄올
         <span style={css("font-weight: 400; color: #4A4F73")}>
          주의
         </span>
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 22px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #FF7A1A")}></span>
         리모넨
         <span style={css("font-weight: 400; color: #4A4F73")}>
          알레르기 주의
         </span>
        </span>
       </div>
       <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
        나이아신아마이드는 잘 맞은 A 쿠션에도 있어서 원인에서 뺐어요.
       </div>
       <div>
        <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFD92E; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
         AI 추론
        </span>
       </div>
      </div>
      <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       발라 본 기록
      </div>
      <div className="rise" style={css("animation-delay: 0.49s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; overflow: hidden; display: flex; flex-direction: column")}>
       <RecentTests tests={data.data?.tests.slice(0, 2) ?? []} />
      </div>
     </div>
    </div>
    <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
     성분과 후기를 바탕으로 한 예상이에요. 실제 피부 반응을 예측하거나 효과를 보장하지 않아요.
    </div>
   </div>
  </div>
  );
}
