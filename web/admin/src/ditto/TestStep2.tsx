// Ditto 디자인의 admin-test-2.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link, Navigate } from "react-router";
import { useTeam } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery } from "@tanstack/react-query";
import { getLaunchId, getOverview, getTrends, wireStep2 } from "./data-wire";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";

export default function TestStep2() {
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const id = getLaunchId();
  const data = useQuery({ queryKey: ["ditto-step2"], queryFn: async () => ({ o: await getOverview(), t: await getTrends() }), retry: 1 });
  const gate = useWireGate(root, data, { restart: "/test/1" }, (r, c) => data.data && id && wireStep2(data.data.o, data.data.t, id)(r, c));
  useTitle("Ditto · 관리자 · STEP 2 가상 소비자 만들기");
  if (!id) return <Navigate to="/test/1" replace />;
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   {gate}
   <div style={css("position: relative; width: 100%; max-width: 1920px; margin: 0 auto; box-sizing: border-box; padding: 16px 64px; display: flex; align-items: center; justify-content: space-between; gap: 24px")}>
    <div style={css("display: flex; align-items: center; gap: 28px")}>
     <Link to="/" style={css("display: flex; align-items: center; gap: 8px; min-height: 44px; font-family: 'Caprasimo', serif; font-size: 30px; color: #14194D; text-decoration: none")}>
      <svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true">
       <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" stroke="#14194D" strokeWidth="2" strokeLinejoin="round" />
      </svg>
      Ditto
     </Link>
     <span style={css("font-size: 18px; font-weight: 700; color: #FFFFFF; background: #14194D; border-radius: 12px; padding: 4px 12px; white-space: nowrap")}>
      기업용 · CMO
     </span>
     <div style={css("display: flex; gap: 4px")}>
      <Link to="/" style={css("display: inline-flex; align-items: center; min-height: 48px; padding: 0 18px; border-radius: 24px; font-size: 23px; font-weight: 400; color: #14194D; background: transparent; text-decoration: none; white-space: nowrap")}>
       글로벌 성분 트렌드
      </Link>
      <Link to="/test/1" style={css("display: inline-flex; align-items: center; min-height: 48px; padding: 0 18px; border-radius: 24px; font-size: 23px; font-weight: 700; color: #14194D; background: #E1F0FF; text-decoration: none; white-space: nowrap")}>
       신제품 AI 사전 테스트
      </Link>
     </div>
    </div>
    <div role="button" tabIndex={0} aria-haspopup="dialog" onClick={logout.open} style={css("display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 0 18px 0 6px; border-radius: 24px; background: #F6F7FB; font-size: 21px; font-weight: 700; color: #14194D; cursor: pointer")}>
     <span aria-hidden="true" style={css("display: inline-flex; align-items: center; justify-content: center; width: 36px; height: 36px; border-radius: 50%; background: #E1F0FF; font-size: 18px")}>
      {team.slice(0, 1)}
     </span>
     {team}
     {logout.modal}
    </div>
   </div>
   <div aria-hidden="true" style={css("width: 100%; height: 1px; flex-shrink: 0; background: #E4E6F0")}></div>
   <div data-body style={css("flex-shrink: 0; width: 100%; box-sizing: border-box; padding: 20px 64px 0")}>
    <div style={css("width: 100%; max-width: 1100px; margin: 0 auto; display: flex; gap: 12px")}>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
       STEP 1 · 제품 정보 입력
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #7A6CFF")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
       STEP 2 · 가상 소비자 만들기
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #E4E6F0")}></div>
      <div style={css("font-size: 19px; font-weight: 400; color: #4A4F73; white-space: nowrap")}>
       STEP 3 · AI 사전 테스트
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #E4E6F0")}></div>
      <div style={css("font-size: 19px; font-weight: 400; color: #4A4F73; white-space: nowrap")}>
       STEP 4 · 개선 · 재검증
      </div>
     </div>
    </div>
   </div>
   <div data-body style={css("flex: 1; width: 100%; max-width: 1768px; margin: 0 auto; box-sizing: border-box; padding: 12px 64px 24px; display: flex; flex-direction: column; justify-content: center; gap: 22px")}>
    <div style={css("display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center")}>
     <div style={css("font-family: 'Caprasimo', serif; font-size: 30px; line-height: 1.1; color: #7A6CFF")}>
      Virtual consumers
     </div>
     <h1 style={css("margin: 0; font-size: 50px; line-height: 1.3; font-weight: 700; color: #14194D")}>
      타깃 시장을 닮은 가상 소비자가 준비됐어요.
     </h1>
     <div style={css("display: flex; align-items: center; gap: 10px")}>
      <div style={css("font-size: 23px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
       미국 · 20~30대 · 수분크림 소비자 기준
      </div>
      <span style={css("display: inline-flex; align-items: center; font-size: 17px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 3px 12px; white-space: nowrap; display: none")}>
       샘플 데이터
      </span>
     </div>
    </div>
    <div style={css("width: 100%; max-width: 1400px; margin: 0 auto; display: flex; gap: 24px; align-items: stretch")}>
     <div className="pop" style={css("flex: 0 0 600px; box-sizing: border-box; background: #F6F7FB; border-radius: 28px; padding: 30px 32px; display: flex; flex-direction: column; justify-content: center; gap: 16px")}>
      <div style={css("display: flex; align-items: baseline; gap: 12px")}>
       <span style={css("font-family: 'Caprasimo', serif; font-size: 96px; line-height: 1; color: #14194D")}>
        1,000
       </span>
       <div style={css("font-size: 34px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        명
       </div>
      </div>
      <div aria-hidden="true" style={css("display: grid; grid-template-columns: repeat(25, 14px); gap: 7px; justify-content: space-between")}>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.35")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.80")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.61")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.41")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.87")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.68")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.48")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.94")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.74")}></span>
       <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #7A6CFF; opacity: 0.54")}></span>
      </div>
      <div style={css("font-size: 19px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
       점 하나가 4명이에요.
      </div>
     </div>
     <div style={css("flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 20px")}>
      <div className="rise" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 26px 30px; display: flex; flex-direction: column; gap: 16px; ")}>
       <div style={css("font-size: 28px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        피부 유형
       </div>
       <div style={css("display: flex; flex-direction: column; gap: 14px")}>
        <div title="건성: 31%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          건성
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 78%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          31%
         </div>
        </div>
        <div title="복합성: 29%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          복합성
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 72%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          29%
         </div>
        </div>
        <div title="지성: 24%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          지성
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 60%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          24%
         </div>
        </div>
        <div title="예민한 피부: 16%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          예민한 피부
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 40%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          16%
         </div>
        </div>
       </div>
      </div>
      <div className="rise" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 26px 30px; display: flex; flex-direction: column; gap: 16px; ")}>
       <div style={css("font-size: 28px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        주요 고민
       </div>
       <div style={css("display: flex; flex-direction: column; gap: 14px")}>
        <div title="건조함: 44%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          건조함
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 88%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          44%
         </div>
        </div>
        <div title="붉어짐: 27%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          붉어짐
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 54%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          27%
         </div>
        </div>
        <div title="트러블: 18%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          트러블
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 36%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          18%
         </div>
        </div>
        <div title="탄력: 11%" style={css("display: flex; align-items: center; gap: 14px")}>
         <div style={css("flex: 0 0 160px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
          탄력
         </div>
         <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
          <div className="grow" style={css("width: 22%; height: 22px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
         </div>
         <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
          11%
         </div>
        </div>
       </div>
      </div>
     </div>
    </div>
    <div style={css("display: flex; justify-content: center; gap: 12px")}>
     <Link className="cta" to="/test/1" style={css("display: inline-flex; align-items: center; justify-content: center; min-height: 60px; box-sizing: border-box; padding: 6px 30px; border-radius: 30px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-size: 24px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
      조건 바꾸기
     </Link>
     <Link className="cta" to="/test/3" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 64px; box-sizing: border-box; padding: 6px 36px; border-radius: 32px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-size: 25px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
      AI 사전 테스트 시작
      <svg width="22" height="22" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
   </div>
  </div>
  );
}
