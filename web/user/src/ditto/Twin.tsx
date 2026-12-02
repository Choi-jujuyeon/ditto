import { productName } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale, t } from "@shared/i18n";
// Ditto 디자인의 twin.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
// 프로필 카드와 내 제품은 서버 자료다 (GET /twin, GET /routine).
import { useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, Navigate } from "react-router";
import DittoHeader from "./DittoHeader";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { shortName } from "./data";
import { productImage, twinView } from "./twin-data";
import { wireTwinRest } from "./twin-wire";
import { css, img, useTitle, useWireGate } from "@shared/ditto/runtime";

type S = components["schemas"];

const STATUS_WORDS = { IN_USE: "쓰는 중", OWNED: "갖고만 있음", STOPPED: "그만 씀" } as const;

export default function Twin() {
  useTitle("Ditto · 내 Twin 홈");
  const twin = useQuery({ queryKey: ["twin"], queryFn: () => api.request<S["Twin"]>("/twin"), retry: false });
  const routine = useQuery({ queryKey: ["routine"], queryFn: () => api.request<S["RoutineList"]>("/routine"), retry: 1 });
  const { skinText, concerns, prefers, avoids } = twinView(twin.data);
  const products = (routine.data?.items ?? []).map((it) => ({
    id: it.id,
    full: it.product ? productName(it.product) : phrase(it.customName ?? ""),
    name: shortName(it.product ? productName(it.product) : phrase(it.customName ?? ""), activeLocale() === "en" ? 20 : 14),
    image: productImage(it.category),
    stopped: it.status === "STOPPED",
    status: phrase(STATUS_WORDS[it.status]),
  }));
  // 자료를 불러오면 얼굴 카드와 미니 리포트를 채운다.
  const root = useRef<HTMLDivElement>(null);
  const gate = useWireGate(
    root,
    [twin, routine],
    {},
    wireTwinRest(twinView(twin.data), (routine.data?.items ?? []).map((it) => ({ name: it.product ? productName(it.product) : phrase(it.customName ?? ""), category: it.category }))),
  );
  // Twin 이 없으면 만들러 간다
  if (twin.error instanceof ApiError && twin.error.status === 404) return <Navigate to="/onboarding" replace />;
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
   <DittoHeader />
   <div data-body style={css("flex: 1; width: 100%; max-width: 1920px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 20px; padding-bottom: 24px; display: flex; flex-direction: column; justify-content: center; gap: 30px")}>
    <div style={css("width: 100%; max-width: 1640px; margin: 0 auto; display: flex; flex-wrap: nowrap; gap: 40px; align-items: center; justify-content: space-between")}>
     <div style={css("flex: 0 0 340px; zoom: 0.88; display: flex; flex-direction: column; gap: 18px")}>
      <div className="rise" style={css("animation-delay: 0.07s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; padding: 26px; display: flex; flex-direction: column; gap: 10px; ")}>
       <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
        내 피부 Twin
       </div>
       <div style={css("font-size: 39px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        {skinText}
       </div>
       <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
        고민
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 8px; ")}>
        {concerns.map((c) => (
        <span key={c} style={css("display: inline-flex; align-items: center; font-size: 22px; font-weight: 700; color: #14194D; background: #FFE3F0; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
         {c}
        </span>
        ))}
        {concerns.length === 0 && (
        <span style={css("font-size: 22px; color: #4A4F73")}>아직 없어요</span>
        )}
       </div>
       <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
        {t("잘 맞는 성분", "Works for me")}
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
        {prefers.map((c) => (
        <span key={c} style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #2FD18A")}></span>
         {c}
        </span>
        ))}
        {prefers.length === 0 && (
        <span style={css("font-size: 22px; color: #4A4F73")}>아직 없어요</span>
        )}
       </div>
       <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
        꼭 피함
       </div>
       <div style={css("display: flex; flex-wrap: wrap; gap: 6px; ")}>
        {avoids.map((c) => (
        <span key={c} style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 21px; font-weight: 700; color: #14194D; background: #FFE1E3; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #F0323C")}></span>
         {c}
        </span>
        ))}
        {avoids.length === 0 && (
        <span style={css("font-size: 22px; color: #4A4F73")}>아직 없어요</span>
        )}
       </div>
      </div>
      <div style={css("font-size: 26px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       내 제품
      </div>
      <div className="rise" style={css("animation-delay: 0.14s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; overflow: hidden; display: flex; flex-direction: column")}>
       {products.map((it, i) => (
       <div key={it.id} style={css(i === 0 ? "padding: 10px 18px;  display: flex; align-items: center; gap: 12px" : "padding: 10px 18px; border-top: 1.5px solid #E4E6F0; display: flex; align-items: center; gap: 12px")}>
        <img src={img(it.image.id)} alt="" aria-hidden="true" style={{ ...css("flex-shrink: 0; height: 44px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));"), width: it.image.width }} />
        <div style={css("flex: 1; min-width: 0")}>
         <div title={it.full} style={css(activeLocale() === "en" ? "font-size: 22px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap; overflow: hidden; text-overflow: ellipsis" : "font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap")}>
          {it.name}
         </div>
        </div>
        <span style={css(it.stopped ? "display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFE3F0; border-radius: 12px; padding: 4px 11px; white-space: nowrap" : "display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
         {it.status}
        </span>
       </div>
       ))}
       {products.length === 0 && (
       <div style={css("padding: 10px 18px;  display: flex; align-items: center; gap: 12px")}>
        <span style={css("font-size: 22px; color: #4A4F73")}>아직 등록한 제품이 없어요</span>
       </div>
       )}
      </div>
     </div>
     <div style={css("flex: 0 0 700px; display: flex; flex-direction: column; align-items: center; gap: 18px")}>
      <div style={css("position: relative; flex-shrink: 0; width: 660px; height: 660px")}>
       <div style={css("position: absolute; left: 0; top: 0; width: 660px; height: 660px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EEF4FF 45%, #E2D8FF 100%); box-shadow: inset 0 -40px 80px rgba(181,140,255,0.25), 0 40px 80px -40px rgba(20,25,77,0.35)")}>
        <div className="float" style={css("position: absolute; left: 90px; top: 79px")}>
         <div style={css("position: relative; width: 480px; height: 586px")}>
          <div style={css("position: absolute; left: -67px; top: 384px; width: 614px; height: 242px; border-radius: 50% 50% 0 0 / 60% 60% 0 0; background: radial-gradient(ellipse at 50% 0%, #4B4F8C 0%, #262B63 45%, #14194D 100%); box-shadow: inset 0 16px 34px rgba(181,140,255,0.4);")}></div>
          <div style={css("position: absolute; left: 173px; top: 317px; width: 134px; height: 106px; border-radius: 0 0 40% 40%; background: linear-gradient(90deg, #D99486, #B9788A);")}></div>
          <div className="tilt" style={css("position: absolute; left: 0; top: 0; width: 480px; height: 403px")}>
           <div style={css("position: absolute; left: 14px; top: 173px; width: 77px; height: 96px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 389px; top: 173px; width: 77px; height: 96px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #F7CDB8 0%, #DE9C90 60%, #A86F86 100%);")}></div>
           <div style={css("position: absolute; left: 48px; top: 0; width: 384px; height: 403px; border-radius: 50%; background: radial-gradient(circle at 88% 62%, rgba(30,155,255,0.42), rgba(30,155,255,0) 38%), radial-gradient(circle at 14% 82%, rgba(255,95,168,0.32), rgba(255,95,168,0) 40%), radial-gradient(circle at 34% 28%, #FFF1EA 0%, #F7CDB8 34%, #E3A595 70%, #B9788A 100%); box-shadow: inset -19px -29px 48px rgba(80,40,110,0.32), inset 14px 19px 38px rgba(255,255,255,0.45), 0 34px 58px -24px rgba(20,25,77,0.45)")}>
            <div style={css("position: absolute; left: 61px; top: 28px; width: 123px; height: 65px; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.6), rgba(255,255,255,0) 70%); transform: rotate(-25deg);")}></div>
            <div style={css("position: absolute; left: 31px; top: 234px; width: 100px; height: 73px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 253px; top: 234px; width: 100px; height: 73px; border-radius: 50%; background: radial-gradient(circle, rgba(255,110,140,0.42), rgba(255,110,140,0) 70%);")}></div>
            <div style={css("position: absolute; left: 19px; top: 202px; width: 115px; height: 113px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
            <div style={css("position: absolute; left: 250px; top: 202px; width: 115px; height: 113px; background-image: radial-gradient(rgba(255,255,255,0.85) 1.4px, rgba(255,255,255,0) 2px); background-size: 9px 9px; -webkit-mask-image: radial-gradient(circle, #000 30%, transparent 70%); mask-image: radial-gradient(circle, #000 30%, transparent 70%); border-radius: 50%;")}></div>
            <div style={css("position: absolute; left: 169px; top: 355px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 200px; top: 363px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 223px; top: 347px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 284px; top: 266px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div style={css("position: absolute; left: 300px; top: 282px; width: 11px; height: 11px; border-radius: 50%; background: rgba(240,50,60,0.55); box-shadow: 0 0 6px rgba(240,50,60,0.4);")}></div>
            <div className="brow" style={css("position: absolute; left: 77px; top: 109px; width: 77px; height: 22px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(-7deg)")}></div>
            </div>
            <div className="brow" style={css("position: absolute; left: 230px; top: 109px; width: 77px; height: 22px")}>
             <div style={css("width: 100%; height: 100%; border-radius: 999px; background: linear-gradient(180deg, #3B4060, #151935); box-shadow: 0 2px 4px rgba(0,0,0,0.25); transform: rotate(7deg)")}></div>
            </div>
            <div className="blink" style={css("position: absolute; left: 77px; top: 149px; width: 77px; height: 77px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 6px 12px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 22px; top: 21px; width: 35px; height: 35px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div className="blink" style={css("position: absolute; left: 230px; top: 149px; width: 77px; height: 77px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #FFFFFF 0%, #F1F1F7 55%, #C9CCE0 100%); box-shadow: 0 6px 12px rgba(20,25,77,0.3)")}>
             <div className="look" style={css("position: absolute; left: 22px; top: 21px; width: 35px; height: 35px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #4A4F73, #0B0E2A 70%)")}>
              <div style={css("position: absolute; left: 20%; top: 16%; width: 30%; height: 30%; border-radius: 50%; background: #FFFFFF")}></div>
             </div>
            </div>
            <div style={css("position: absolute; left: 173px; top: 202px; width: 38px; height: 81px; border-radius: 45%; background: linear-gradient(90deg, #FAD9CB, #E4A796 65%, #C98584); box-shadow: inset -2px -3px 6px rgba(80,40,110,0.22), 0 4px 8px rgba(120,60,80,0.18);")}></div>
            <div style={css("position: absolute; left: 161px; top: 306px; width: 61px; height: 23px; border-bottom: 6px solid #A24E64; border-radius: 0 0 50% 50%;")}></div>
           </div>
           <div style={css("position: absolute; left: 225px; top: 71px; width: 30px; height: 30px")}>
            <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #B58CFF;")}></div>
            <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #B58CFF; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
             1
            </div>
           </div>
           <div style={css("position: absolute; left: 364px; top: 211px; width: 30px; height: 30px")}>
            <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #FF5FA8;")}></div>
            <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #FF5FA8; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
             2
            </div>
           </div>
           <div style={css("position: absolute; left: 110px; top: 263px; width: 30px; height: 30px")}>
            <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #1E9BFF;")}></div>
            <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #1E9BFF; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
             3
            </div>
           </div>
           <div style={css("position: absolute; left: 225px; top: 350px; width: 30px; height: 30px")}>
            <div className="ping" style={css("position: absolute; left: 0px; top: 0px; width: 30px; height: 30px; border-radius: 50%; background: #FF7A1A;")}></div>
            <div style={css("position: absolute; left: 0; top: 0; width: 30px; height: 30px; box-sizing: border-box; border-radius: 50%; background: #FF7A1A; border: 3px solid #FFFFFF; box-shadow: 0 4px 10px rgba(20,25,77,0.3); display: flex; align-items: center; justify-content: center; font-size: 21px; font-weight: 700; color: #14194D")}>
             4
            </div>
           </div>
          </div>
         </div>
        </div>
       </div>
       <div className="rise" style={css("position: absolute; z-index: 3; left: -24px; top: 20px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #B58CFF; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
         1
        </span>
        <div style={css("display: flex; flex-direction: column; gap: 2px")}>
         <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          T존 · 유분 적음
         </div>
         <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
          건성 추정 · AI
         </div>
        </div>
       </div>
       <div className="rise" style={css("position: absolute; z-index: 3; left: 434px; top: 20px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #FF5FA8; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
         2
        </span>
        <div style={css("display: flex; flex-direction: column; gap: 2px")}>
         <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          눈가 · 속당김
         </div>
         <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
          내 고민
         </div>
        </div>
       </div>
       <div className="rise" style={css("position: absolute; z-index: 3; left: -24px; top: 480px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #1E9BFF; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
         3
        </span>
        <div style={css("display: flex; flex-direction: column; gap: 2px")}>
         <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          볼 · 건조함
         </div>
         <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
          내 고민
         </div>
        </div>
       </div>
       <div className="rise" style={css("position: absolute; z-index: 3; left: 434px; top: 480px; box-sizing: border-box; width: 230px; background: rgba(255,255,255,0.94); border: 1.5px solid #E4E6F0; box-shadow: 0 14px 30px rgba(20,25,77,0.14); border-radius: 20px; padding: 12px 16px; display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 26px; height: 26px; border-radius: 13px; background: #FF7A1A; display: inline-flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 700; color: #14194D")}>
         4
        </span>
        <div style={css("display: flex; flex-direction: column; gap: 2px")}>
         <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
          턱 · 붉어짐 조금
         </div>
         <div style={css("font-size: 20px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
          내 고민
         </div>
        </div>
       </div>
      </div>
      <div style={css("font-size: 22px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       고민과 성분 분석으로 추정한 지금의 피부예요.
      </div>
     </div>
     <div style={css("flex: 0 0 340px; zoom: 0.88; display: flex; flex-direction: column; gap: 18px")}>
      <div style={css("font-size: 26px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
       잘 맞았던 제품 리포트
      </div>
      <div className="rise" style={css("animation-delay: 0.21s; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 24px; overflow: hidden; display: flex; flex-direction: column")}>
       <div style={css("padding: 10px 18px;  display: flex; align-items: center; gap: 12px")}>
        <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 26px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
         1
        </div>
        <img src={img("47c7fde7df7a3320a717a4f73a00d72f")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 81px; height: 44px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1; min-width: 0")}>
         <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap")}>
          A 수분크림
         </div>
        </div>
        <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #EEE5FF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
         보습·장벽
        </span>
       </div>
       <div style={css("padding: 10px 18px; border-top: 1.5px solid #E4E6F0; display: flex; align-items: center; gap: 12px")}>
        <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 26px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
         2
        </div>
        <img src={img("f30a849aa505621d6481bcd869e54776")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 24px; height: 44px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1; min-width: 0")}>
         <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap")}>
          C 토너
         </div>
        </div>
        <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
         진정
        </span>
       </div>
       <div style={css("padding: 10px 18px; border-top: 1.5px solid #E4E6F0; display: flex; align-items: center; gap: 12px")}>
        <div style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 26px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
         3
        </div>
        <img src={img("dabb731a2d79e690682a1159d3476695")} alt="" aria-hidden="true" style={css("flex-shrink: 0; width: 66px; height: 44px; filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
        <div style={css("flex: 1; min-width: 0")}>
         <div style={css("font-size: 25px; font-weight: 700; line-height: 1.5; color: #14194D; white-space: nowrap")}>
          A 쿠션
         </div>
        </div>
        <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #E1F0FF; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
         메이크업 중 보습
        </span>
       </div>
      </div>
      <Link to="/report" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D")}>
       리포트 전체 보기
      </Link>
     </div>
    </div>
   </div>
  </div>
  );
}
