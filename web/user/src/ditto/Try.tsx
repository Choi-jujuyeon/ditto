import { getLocale as activeLocale, t } from "@shared/i18n";
// Ditto 디자인의 try.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useLayoutEffect, useRef } from "react";
import { Link } from "react-router";
import DittoHeader from "./DittoHeader";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { searchProducts } from "./data";
import { css, img, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";
import { wireTry, type TryDraft } from "./wire";

// Carry product selections only across a language change on the current page.
let languageDraft: TryDraft | null = null;

export default function Try() {
  const draft = useRef<TryDraft | null>(null);
  useLayoutEffect(() => {
    const initialLanguage = activeLocale();
    return () => { languageDraft = initialLanguage !== activeLocale() ? draft.current : null; };
  }, []);
  const root = useRef<HTMLDivElement>(null);
  // 내 제품(루틴)과 카탈로그 첫 상품들. 검색은 wire 가 서버에 묻는다
  const lists = useQuery({
    queryKey: ["try-lists"],
    queryFn: async () => {
      const [routine, catalog] = await Promise.all([api.request<components["schemas"]["RoutineList"]>("/routine"), searchProducts("", 20)]);
      return { mine: routine.items.flatMap((it) => (it.product ? [it.product] : [])), catalog: catalog.items };
    },
    retry: 1,
  });
  const gate = useWireGate(root, lists, {}, wireTry(lists.data?.mine ?? [], lists.data?.catalog ?? [], () => languageDraft, next => { draft.current = next; }), wireU);
  useTitle("Ditto · 발라 보기 고르기");
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
   <DittoHeader />
   <div data-body style={css("flex: 1; width: 100%; max-width: 1920px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 16px; padding-bottom: 20px; display: flex; flex-direction: column; justify-content: center; gap: 22px")}>
    <div style={css("display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center")}>
     <div style={css("font-family: 'Caprasimo', serif; font-size: 30px; color: #7A6CFF")}>
      Try before you buy
     </div>
     <h1 style={css("margin: 0; font-size: 50px; line-height: 1.3; font-weight: 700; color: #14194D")}>
      요즘 핫한 그 제품, 나한테도 맞을까?
     </h1>
     <div style={css("font-size: 24px; line-height: 1.4; color: #4A4F73")}>
      사기 전에 내 Twin 얼굴에 먼저 발라 보고 정해요.
     </div>
    </div>
    <div style={css("width: 100%; max-width: 1640px; margin: 0 auto; display: flex; align-items: center; justify-content: space-between; gap: 40px")}>
     <section aria-label="발라 볼 방법과 제품 고르기" style={css("flex: 0 0 440px; display: flex; flex-direction: column; gap: 12px")}>
      <div style={css("display: flex; align-items: center; gap: 10px")}>
       <span style={css("font-family: 'Caprasimo', serif; font-size: 26px; color: #7A6CFF")}>
        1
       </span>
       <span style={css("font-size: 23px; font-weight: 700; color: #14194D")}>
        어떻게 발라 볼까요?
       </span>
      </div>
      <div role="group" aria-label="발라 보는 방법" style={css("display: flex; gap: 10px")}>
       <button type="button" data-mode="layer" aria-pressed="false" style={css("flex: 1; min-width: 0; min-height: 84px; box-sizing: border-box; font-family: inherit; text-align: left; color: #14194D; background: #FFFFFF; border: 2.5px solid #E4E6F0; border-radius: 22px; padding: 10px 14px; display: flex; flex-direction: column; gap: 2px; cursor: pointer")}>
        <span style={css("font-size: 23px; font-weight: 700; white-space: nowrap")}>
         같이 바르기
        </span>
        <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
         A 위에 B를 덧발라요
        </span>
       </button>
       <button type="button" data-mode="compare" aria-pressed="false" style={css("flex: 1; min-width: 0; min-height: 84px; box-sizing: border-box; font-family: inherit; text-align: left; color: #14194D; background: #FFFFFF; border: 2.5px solid #E4E6F0; border-radius: 22px; padding: 10px 14px; display: flex; flex-direction: column; gap: 2px; cursor: pointer")}>
        <span style={css("font-size: 23px; font-weight: 700; white-space: nowrap")}>
         {t("A vs B 비교", "A vs B")}
        </span>
        <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
         둘 중 뭐가 나을까요
        </span>
       </button>
      </div>
      <div data-hint="" style={css("font-size: 20px; line-height: 1.5; color: #4A4F73")}>
       방법을 고르면 제품을 고를 수 있어요.
      </div>
      <div data-step2="" style={css("display: none; flex-direction: column; gap: 12px; margin-top: 6px")}>
       <div style={css("display: flex; align-items: center; gap: 10px")}>
        <span style={css("font-family: 'Caprasimo', serif; font-size: 26px; color: #7A6CFF")}>
         2
        </span>
        <span data-step2-title="" style={css("font-size: 23px; font-weight: 700; color: #14194D")}>
         제품 두 개를 골라요
        </span>
       </div>
       <div data-slot="A" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 10px 12px; display: flex; align-items: center; gap: 12px")}>
        <span style={css("flex-shrink: 0; width: 34px; height: 34px; border-radius: 50%; background: #14194D; color: #FFFFFF; display: inline-flex; align-items: center; justify-content: center; font-family: 'Caprasimo', serif; font-size: 18px")}>
         A
        </span>
        <span style={css("flex-shrink: 0; width: 76px; height: 44px; display: inline-flex; align-items: center; justify-content: center")}>
         <img data-img="" src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" style={css("max-width: 76px; max-height: 44px; filter: drop-shadow(0 8px 12px rgba(20,25,77,0.16));")} />
        </span>
        <div style={css("flex: 1; min-width: 0")}>
         <div data-role="" style={css("font-size: 18px; line-height: 1.3; color: #4A4F73; white-space: nowrap")}></div>
         <div data-name="" style={css("font-size: 23px; font-weight: 700; line-height: 1.3; color: #14194D; white-space: nowrap")}>
          A 수분크림
         </div>
        </div>
        <button type="button" data-change="A" aria-expanded="false" style={css("min-height: 44px; font-family: inherit; font-size: 19px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #14194D; border-radius: 22px; padding: 0 14px; white-space: nowrap; cursor: pointer")}>
         바꾸기
        </button>
       </div>
       <div data-join="" style={css("align-self: center; font-family: 'Caprasimo', serif; font-size: 24px; line-height: 1; color: #7A6CFF; margin: -6px 0")}>
        +
       </div>
       <div data-slot="B" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 10px 12px; display: flex; align-items: center; gap: 12px")}>
        <span style={css("flex-shrink: 0; width: 34px; height: 34px; border-radius: 50%; background: #14194D; color: #FFFFFF; display: inline-flex; align-items: center; justify-content: center; font-family: 'Caprasimo', serif; font-size: 18px")}>
         B
        </span>
        <span style={css("flex-shrink: 0; width: 76px; height: 44px; display: inline-flex; align-items: center; justify-content: center")}>
         <img data-img="" src={img("bfafd58d169f37b627bd76680d8d9119")} alt="" style={css("max-width: 76px; max-height: 44px; filter: drop-shadow(0 8px 12px rgba(20,25,77,0.16));")} />
        </span>
        <div style={css("flex: 1; min-width: 0")}>
         <div data-role="" style={css("font-size: 18px; line-height: 1.3; color: #4A4F73; white-space: nowrap")}></div>
         <div data-name="" style={css("font-size: 23px; font-weight: 700; line-height: 1.3; color: #14194D; white-space: nowrap")}>
          B 수분크림
         </div>
        </div>
        <button type="button" data-change="B" aria-expanded="false" style={css("min-height: 44px; font-family: inherit; font-size: 19px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #14194D; border-radius: 22px; padding: 0 14px; white-space: nowrap; cursor: pointer")}>
         바꾸기
        </button>
       </div>
       <div data-picker="" style={css("display: none; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 20px; border: 2.5px solid #7A6CFF; padding: 12px 8px 8px; flex-direction: column; gap: 2px")}>
        <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 0 8px 4px")}>
         <div data-picker-title="" style={css("font-size: 20px; font-weight: 700; color: #14194D")}></div>
         <span style={css("display: inline-flex; align-items: center; font-size: 15px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 3px 10px; display: none")}>
          샘플
         </span>
        </div>
        <div style={css("padding: 0 4px 6px")}>
         <label htmlFor="pk" style={css("position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0)")}>
          제품 검색
         </label>
         <input id="pk" data-search="" type="text" placeholder="제품 이름이나 브랜드 검색" style={css("box-sizing: border-box; width: 100%; min-height: 50px; font-family: inherit; font-size: 21px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 16px; padding: 0 16px")} />
        </div>
        <div data-none="" style={css("display: none; padding: 8px 12px; font-size: 20px; color: #4A4F73")}>
         찾는 제품이 없어요. 다른 이름으로 검색해 보세요.
        </div>
        <div data-list="A" style={css("display: none; flex-direction: column; gap: 2px")}>
         <button type="button" data-pick="A" data-name="A 수분크림" data-src={img("47c7fde7df7a3320a717a4f73a00d72f")} style={css("display: flex; align-items: center; gap: 10px; width: 100%; min-height: 50px; box-sizing: border-box; padding: 2px 10px; border-radius: 14px; background: #FFFFFF; border: none; font-family: inherit; text-align: left; cursor: pointer")}>
          <span style={css("flex-shrink: 0; width: 48px; display: inline-flex; justify-content: center")}>
           <img src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" style={css("width: 48px; height: 26px")} />
          </span>
          <span style={css("flex: 1; min-width: 0; font-size: 21px; font-weight: 700; color: #14194D; white-space: nowrap")}>
           A 수분크림
          </span>
          <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
           내 제품
          </span>
         </button>
         <button type="button" data-pick="A" data-name="A 쿠션" data-src={img("dabb731a2d79e690682a1159d3476695")} style={css("display: flex; align-items: center; gap: 10px; width: 100%; min-height: 50px; box-sizing: border-box; padding: 2px 10px; border-radius: 14px; background: #FFFFFF; border: none; font-family: inherit; text-align: left; cursor: pointer")}>
          <span style={css("flex-shrink: 0; width: 48px; display: inline-flex; justify-content: center")}>
           <img src={img("dabb731a2d79e690682a1159d3476695")} alt="" style={css("width: 48px; height: 32px")} />
          </span>
          <span style={css("flex: 1; min-width: 0; font-size: 21px; font-weight: 700; color: #14194D; white-space: nowrap")}>
           A 쿠션
          </span>
          <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
           내 제품
          </span>
         </button>
         <button type="button" data-pick="A" data-name="C 토너" data-src={img("f30a849aa505621d6481bcd869e54776")} style={css("display: flex; align-items: center; gap: 10px; width: 100%; min-height: 50px; box-sizing: border-box; padding: 2px 10px; border-radius: 14px; background: #FFFFFF; border: none; font-family: inherit; text-align: left; cursor: pointer")}>
          <span style={css("flex-shrink: 0; width: 48px; display: inline-flex; justify-content: center")}>
           <img src={img("f30a849aa505621d6481bcd869e54776")} alt="" style={css("width: 20px; height: 36px")} />
          </span>
          <span style={css("flex: 1; min-width: 0; font-size: 21px; font-weight: 700; color: #14194D; white-space: nowrap")}>
           C 토너
          </span>
          <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
           내 제품
          </span>
         </button>
        </div>
        <div data-list="B" style={css("display: none; flex-direction: column; gap: 2px")}>
         <button type="button" data-pick="B" data-name="B 수분크림" data-src={img("bfafd58d169f37b627bd76680d8d9119")} style={css("display: flex; align-items: center; gap: 10px; width: 100%; min-height: 50px; box-sizing: border-box; padding: 2px 10px; border-radius: 14px; background: #FFFFFF; border: none; font-family: inherit; text-align: left; cursor: pointer")}>
          <span style={css("flex-shrink: 0; width: 48px; display: inline-flex; justify-content: center")}>
           <img src={img("bfafd58d169f37b627bd76680d8d9119")} alt="" style={css("width: 44px; height: 36px")} />
          </span>
          <span style={css("flex: 1; min-width: 0; font-size: 21px; font-weight: 700; color: #14194D; white-space: nowrap")}>
           B 수분크림
          </span>
          <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
           요즘 1위
          </span>
         </button>
         <button type="button" data-pick="B" data-name="E 세럼" data-src={img("7a273c2402ad1193d9201275355a5220")} style={css("display: flex; align-items: center; gap: 10px; width: 100%; min-height: 50px; box-sizing: border-box; padding: 2px 10px; border-radius: 14px; background: #FFFFFF; border: none; font-family: inherit; text-align: left; cursor: pointer")}>
          <span style={css("flex-shrink: 0; width: 48px; display: inline-flex; justify-content: center")}>
           <img src={img("7a273c2402ad1193d9201275355a5220")} alt="" style={css("width: 16px; height: 36px")} />
          </span>
          <span style={css("flex: 1; min-width: 0; font-size: 21px; font-weight: 700; color: #14194D; white-space: nowrap")}>
           E 세럼
          </span>
          <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
           요즘 2위
          </span>
         </button>
         <button type="button" data-pick="B" data-name="F 쿠션" data-src={img("dabb731a2d79e690682a1159d3476695")} style={css("display: flex; align-items: center; gap: 10px; width: 100%; min-height: 50px; box-sizing: border-box; padding: 2px 10px; border-radius: 14px; background: #FFFFFF; border: none; font-family: inherit; text-align: left; cursor: pointer")}>
          <span style={css("flex-shrink: 0; width: 48px; display: inline-flex; justify-content: center")}>
           <img src={img("dabb731a2d79e690682a1159d3476695")} alt="" style={css("width: 48px; height: 32px")} />
          </span>
          <span style={css("flex: 1; min-width: 0; font-size: 21px; font-weight: 700; color: #14194D; white-space: nowrap")}>
           F 쿠션
          </span>
          <span style={css("font-size: 18px; color: #4A4F73; white-space: nowrap")}>
           요즘 3위
          </span>
         </button>
        </div>
       </div>
      </div>
     </section>
     <div style={css("flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 14px")}>
      <div style={css("position: relative; flex-shrink: 0; width: 600px; height: 600px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 600px; height: 600px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 80px; top: 72px")}>
         <div style={css("position: relative; width: 440px; height: 537px")}>
          <div style={css("position: absolute; left: -62px; top: 352px; width: 563px; height: 225px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 158px; top: 290px; width: 123px; height: 97px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 440px; height: 370px")}>
           <div style={css("position: absolute; left: 13px; top: 158px; width: 70px; height: 88px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 356px; top: 158px; width: 70px; height: 88px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 44px; top: 0; width: 352px; height: 370px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -18px -26px 44px rgba(80,40,110,0.32), inset 13px 18px 35px rgba(255,255,255,0.45), 0 31px 53px -22px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 56px; top: 26px; width: 113px; height: 59px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 28px; top: 214px; width: 92px; height: 67px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 232px; top: 214px; width: 92px; height: 67px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 18px; top: 185px; width: 106px; height: 103px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
            <div style={css("position: absolute; left: 229px; top: 185px; width: 106px; height: 103px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
            <div style={css("position: absolute; left: 155px; top: 325px; width: 10px; height: 10px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 183px; top: 333px; width: 10px; height: 10px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 204px; top: 318px; width: 10px; height: 10px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 260px; top: 244px; width: 10px; height: 10px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 275px; top: 259px; width: 10px; height: 10px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div className="brow" style={css("position: absolute; left: 70px; top: 100px; width: 70px; height: 20px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 211px; top: 100px; width: 70px; height: 20px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 70px; top: 137px; width: 70px; height: 70px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 5px 11px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 20px; top: 19px; width: 32px; height: 32px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 211px; top: 137px; width: 70px; height: 70px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 5px 11px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 20px; top: 19px; width: 32px; height: 32px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 158px; top: 185px; width: 35px; height: 74px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 148px; top: 281px; width: 56px; height: 21px; border-bottom: 5px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
          </div>
         </div>
        </div>
       </div>
       <div aria-hidden="true" style={css("position: absolute; left: -16px; top: -16px; width: 632px; height: 632px; box-sizing: border-box; border-radius: 50%; border: 3px dashed rgba(122,108,255,0.5)")}></div>
       <img data-float="A" src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" aria-hidden="true" className="drop" style={css("--r: -12deg; animation-delay: 0.2s; position: absolute; left: -60px; top: 110px; width: 170px; height: auto; transform: rotate(-12deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
       <img data-float="B" src={img("bfafd58d169f37b627bd76680d8d9119")} alt="" aria-hidden="true" className="float" style={css("--r: 12deg; animation-delay: 0.4s; position: absolute; right: -60px; top: 140px; width: auto; max-width: 170px; height: 141px; transform: rotate(12deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
      </div>
      <div data-plan="" style={css("font-size: 23px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 18px; padding: 8px 20px")}>
       먼저 어떻게 발라 볼지 골라 주세요
      </div>
      <Link data-go="" className="cta" aria-disabled="true" to="/try/layer" style={css("opacity: 0.35; pointer-events: none; display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 68px; box-sizing: border-box; padding: 6px 44px; border-radius: 34px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 27px; font-weight: 700; text-decoration: none")}>
       <span data-go-label="">
        결과 보기
       </span>
       <svg width="22" height="22" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 10h12M11 5l5 5-5 5" />
       </svg>
      </Link>
     </div>
     <aside aria-label="바르기 전에 미리 본 성분" style={css("flex: 0 0 420px; display: flex; flex-direction: column; gap: 16px")}>
      <div className="rise" style={css("animation-delay: 0.14s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 22px 24px; display: flex; flex-direction: column; gap: 12px")}>
       <div data-prev-title="" style={css("font-size: 20px; font-weight: 700; color: #4A4F73")}>
        B 수분크림 · 전성분으로 미리 보면
       </div>
       <div data-prev-body="" style={css("display: flex; flex-direction: column; gap: 12px")}>
        <div style={css("display: flex; align-items: center; gap: 10px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 21px; font-weight: 700; color: #14194D; background: #FFE1E3; border-radius: 16px; padding: 6px 14px; white-space: nowrap")}>
          <span style={css("width: 12px; height: 12px; border-radius: 6px; background: #F0323C")}></span>
          향료
         </span>
         <span style={css("font-size: 20px; color: #4A4F73")}>
          꼭 피하는 성분이에요
         </span>
        </div>
        <div style={css("display: flex; align-items: center; gap: 10px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 21px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 16px; padding: 6px 14px; white-space: nowrap")}>
          <span style={css("width: 12px; height: 12px; border-radius: 6px; background: #FF7A1A")}></span>
          리모넨
         </span>
         <span style={css("font-size: 20px; color: #4A4F73")}>
          알레르기 주의 성분
         </span>
        </div>
        <div style={css("display: flex; align-items: center; gap: 10px")}>
         <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 21px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 16px; padding: 6px 14px; white-space: nowrap")}>
          <span style={css("width: 12px; height: 12px; border-radius: 6px; background: #B9BDD3")}></span>
          시어버터 · 디메치콘
         </span>
         <span style={css("font-size: 20px; color: #4A4F73")}>
          무겁게 느낄 수 있어요
         </span>
        </div>
       </div>
       <div data-prev-empty="" style={css("display: none; font-size: 21px; line-height: 1.5; color: #14194D")}>
        결과 화면에서 전성분 분석을 보여 드려요.
       </div>
       <div style={css("font-size: 18px; line-height: 1.5; color: #4A4F73; text-wrap: balance")}>
        성분과 내 Twin 정보로 본 추정이에요. 실제 피부 반응은 다를 수 있어요.
       </div>
      </div>
      <div className="rise" style={css("animation-delay: 0.21s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 18px 24px 20px; display: flex; flex-direction: column; gap: 10px")}>
       <div style={css("font-size: 20px; font-weight: 700; color: #4A4F73")}>
        언제 쓸 건가요
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 8px; ")}>
        <button type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #EEE5FF; border: 2.5px solid #14194D; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
         <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3.5 9.5l3.5 3.5 7.5-8" />
         </svg>
         아침
        </button>
        <button type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
         저녁
        </button>
       </div>
      </div>
     </aside>
    </div>
   </div>
  </div>
  );
}
