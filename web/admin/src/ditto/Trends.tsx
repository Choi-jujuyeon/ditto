import { ui } from "@shared/i18n";
// Ditto 디자인의 admin.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import { useTeam } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery } from "@tanstack/react-query";
import { getOverview, wireTrends } from "./data-wire";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";

export default function Trends() {
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const overview = useQuery({ queryKey: ["ditto-overview"], queryFn: getOverview, retry: 1 });
  const gate = useWireGate(root, overview, {}, (r, c) => overview.data && wireTrends(overview.data)(r, c), wireU);
  useTitle("Ditto · 관리자 · 글로벌 성분 트렌드");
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
      <Link to="/" style={css("display: inline-flex; align-items: center; min-height: 48px; padding: 0 18px; border-radius: 24px; font-size: 23px; font-weight: 700; color: #14194D; background: #E1F0FF; text-decoration: none; white-space: nowrap")}>
       글로벌 성분 트렌드
      </Link>
      <Link to="/test/1" style={css("display: inline-flex; align-items: center; min-height: 48px; padding: 0 18px; border-radius: 24px; font-size: 23px; font-weight: 400; color: #14194D; background: transparent; text-decoration: none; white-space: nowrap")}>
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
   <div data-body style={css("flex: 1; width: 100%; max-width: 1828px; margin: 0 auto; box-sizing: border-box; padding: 20px 64px 24px; display: flex; flex-direction: column; justify-content: center; gap: 22px")}>
    <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 20px")}>
     <div style={css("display: flex; align-items: center; gap: 16px")}>
      <h1 style={css("margin: 0; font-size: 42px; line-height: 1.3; font-weight: 700; color: #14194D; white-space: nowrap")}>
       글로벌 성분 트렌드
      </h1>
      <span style={css("display: inline-flex; align-items: center; font-size: 17px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 3px 12px; white-space: nowrap; display: none")}>
       샘플 데이터
      </span>
      <div style={css("display: flex; gap: 10px; margin-left: 12px")}>
       <div role="button" tabIndex={0} data-toast="미국 · 수분크림 · 최근 6개월 기준이에요." style={css("display: flex; align-items: center; gap: 10px; min-height: 48px; box-sizing: border-box; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 0 18px; font-size: 21px; color: #14194D; white-space: nowrap; cursor: pointer")}>
        <span style={css("color: #4A4F73")}>
         국가
        </span>
        <b style={css("font-weight: 700")}>
         미국
        </b>
        <span aria-hidden="true" style={css("color: #4A4F73")}>
         ▾
        </span>
       </div>
       <div role="button" tabIndex={0} data-toast="미국 · 수분크림 · 최근 6개월 기준이에요." style={css("display: flex; align-items: center; gap: 10px; min-height: 48px; box-sizing: border-box; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 0 18px; font-size: 21px; color: #14194D; white-space: nowrap; cursor: pointer")}>
        <span style={css("color: #4A4F73")}>
         제품 유형
        </span>
        <b style={css("font-weight: 700")}>
         수분크림
        </b>
        <span aria-hidden="true" style={css("color: #4A4F73")}>
         ▾
        </span>
       </div>
       <div role="button" tabIndex={0} data-toast="미국 · 수분크림 · 최근 6개월 기준이에요." style={css("display: flex; align-items: center; gap: 10px; min-height: 48px; box-sizing: border-box; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 0 18px; font-size: 21px; color: #14194D; white-space: nowrap; cursor: pointer")}>
        <span style={css("color: #4A4F73")}>
         기간
        </span>
        <b style={css("font-weight: 700")}>
         최근 6개월
        </b>
        <span aria-hidden="true" style={css("color: #4A4F73")}>
         ▾
        </span>
       </div>
      </div>
     </div>
     <Link className="cta" to="/ideas" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 60px; box-sizing: border-box; padding: 0 30px; border-radius: 30px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-size: 25px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
      신제품 AI 사전 테스트
      <svg width="22" height="22" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
    <div style={css("display: flex; gap: 16px")}>
     <div style={css("flex: 1; min-width: 0; box-sizing: border-box; background: #F6F7FB; border-radius: 22px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
      <div>
       <div style={css("font-size: 20px; font-weight: 700; line-height: 1.4; color: #4A4F73; ")}>
        분석한 사용자 Twin
       </div>
       <div style={css("font-size: 18px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        미국 · 수분크림 사용
       </div>
      </div>
      <div style={css("font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
       12,480
      </div>
     </div>
     <div style={css("flex: 1; min-width: 0; box-sizing: border-box; background: #F6F7FB; border-radius: 22px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
      <div>
       <div style={css("font-size: 20px; font-weight: 700; line-height: 1.4; color: #4A4F73; ")}>
        제품 사용 반응
       </div>
       <div style={css("font-size: 18px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        잘 맞아요 · 안 맞아요 기록
       </div>
      </div>
      <div style={css("font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
       38,200
      </div>
     </div>
     <div style={css("flex: 1; min-width: 0; box-sizing: border-box; background: #F6F7FB; border-radius: 22px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
      <div>
       <div style={css("font-size: 20px; font-weight: 700; line-height: 1.4; color: #4A4F73; ")}>
        분석한 제품
       </div>
       <div style={css("font-size: 18px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        전성분 기준
       </div>
      </div>
      <div style={css("font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
       1,260
      </div>
     </div>
     <div style={css("flex: 1; min-width: 0; box-sizing: border-box; background: #F6F7FB; border-radius: 22px; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
      <div>
       <div style={css("font-size: 20px; font-weight: 700; line-height: 1.4; color: #4A4F73; ")}>
        분석한 성분
       </div>
       <div style={css("font-size: 18px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        시장 + Twin 데이터
       </div>
      </div>
      <div style={css("font-family: 'Caprasimo', serif; font-size: 40px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
       842
      </div>
     </div>
    </div>
    <div style={css("display: flex; gap: 20px; align-items: stretch")}>
     <div className="rise" style={css("flex: 1.7; min-width: 0; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 20px 24px 16px; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("display: flex; align-items: flex-start; justify-content: space-between; gap: 20px")}>
       <div>
        <div style={css("font-size: 27px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         시장에서 뜨는 성분
        </div>
        <div style={css("font-size: 19px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
         미국 · 수분크림 · 관심도 지수 (0~100)
        </div>
       </div>
       <div style={css("display: flex; gap: 18px; padding-top: 8px")}>
        <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 20px; color: #14194D")}>
         <span style={css("width: 22px; height: 4px; border-radius: 2px; background: #7A6CFF")}></span>
         PDRN
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 20px; color: #14194D")}>
         <span style={css("width: 22px; height: 4px; border-radius: 2px; background: #FF7A1A")}></span>
         세라마이드
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 8px; font-size: 20px; color: #14194D")}>
         <span style={css("width: 22px; height: 4px; border-radius: 2px; background: #1E9BFF")}></span>
         판테놀
        </span>
       </div>
      </div>
      <svg viewBox="0 0 1060 246" width="100%" role="img" aria-label="미국 수분크림 성분 관심도 추이, 6월부터 11월" style={css("display: block")}>
       <line x1="60" x2="900" y1="206" y2="206" stroke="#E4E6F0" strokeWidth="1" />
       <text x="48" y="213" textAnchor="end" fontFamily="DM Sans, sans-serif" fontSize="18" fill="#4A4F73">
        60
       </text>
       <line x1="60" x2="900" y1="111" y2="111" stroke="#E4E6F0" strokeWidth="1" />
       <text x="48" y="118" textAnchor="end" fontFamily="DM Sans, sans-serif" fontSize="18" fill="#4A4F73">
        80
       </text>
       <line x1="60" x2="900" y1="16" y2="16" stroke="#E4E6F0" strokeWidth="1" />
       <text x="48" y="23" textAnchor="end" fontFamily="DM Sans, sans-serif" fontSize="18" fill="#4A4F73">
        100
       </text>
       <text x="60" y="240" textAnchor="middle" fontSize="20" fill="#4A4F73">
        6월
       </text>
       <text x="228" y="240" textAnchor="middle" fontSize="20" fill="#4A4F73">
        7월
       </text>
       <text x="396" y="240" textAnchor="middle" fontSize="20" fill="#4A4F73">
        8월
       </text>
       <text x="564" y="240" textAnchor="middle" fontSize="20" fill="#4A4F73">
        9월
       </text>
       <text x="732" y="240" textAnchor="middle" fontSize="20" fill="#4A4F73">
        10월
       </text>
       <text x="900" y="240" textAnchor="middle" fontSize="20" fill="#4A4F73">
        11월
       </text>
       <polyline points="60,140 228,120 396,106 564,87 732,68 900,54" fill="none" stroke="#7A6CFF" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
       <circle cx="60" cy="140" r="5" fill="#7A6CFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         PDRN · 6월: 74
        </title>
       </circle>
       <circle cx="228" cy="120" r="5" fill="#7A6CFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         PDRN · 7월: 78
        </title>
       </circle>
       <circle cx="396" cy="106" r="5" fill="#7A6CFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         PDRN · 8월: 81
        </title>
       </circle>
       <circle cx="564" cy="87" r="5" fill="#7A6CFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         PDRN · 9월: 85
        </title>
       </circle>
       <circle cx="732" cy="68" r="5" fill="#7A6CFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         PDRN · 10월: 89
        </title>
       </circle>
       <circle cx="900" cy="54" r="7" fill="#7A6CFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         PDRN · 11월: 92
        </title>
       </circle>
       <text x="916" y="62" fontSize="22" fontWeight="700" fill="#14194D">
        PDRN 92
       </text>
       <polyline points="60,111 228,106 396,101 564,97 732,97 900,92" fill="none" stroke="#FF7A1A" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
       <circle cx="60" cy="111" r="5" fill="#FF7A1A" stroke="#FFFFFF" strokeWidth="2">
        <title>
         세라마이드 · 6월: 80
        </title>
       </circle>
       <circle cx="228" cy="106" r="5" fill="#FF7A1A" stroke="#FFFFFF" strokeWidth="2">
        <title>
         세라마이드 · 7월: 81
        </title>
       </circle>
       <circle cx="396" cy="101" r="5" fill="#FF7A1A" stroke="#FFFFFF" strokeWidth="2">
        <title>
         세라마이드 · 8월: 82
        </title>
       </circle>
       <circle cx="564" cy="97" r="5" fill="#FF7A1A" stroke="#FFFFFF" strokeWidth="2">
        <title>
         세라마이드 · 9월: 83
        </title>
       </circle>
       <circle cx="732" cy="97" r="5" fill="#FF7A1A" stroke="#FFFFFF" strokeWidth="2">
        <title>
         세라마이드 · 10월: 83
        </title>
       </circle>
       <circle cx="900" cy="92" r="7" fill="#FF7A1A" stroke="#FFFFFF" strokeWidth="2">
        <title>
         세라마이드 · 11월: 84
        </title>
       </circle>
       <text x="916" y="100" fontSize="22" fontWeight="700" fill="#14194D">
        세라마이드 84
       </text>
       <polyline points="60,116 228,120 396,120 564,125 732,125 900,125" fill="none" stroke="#1E9BFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
       <circle cx="60" cy="116" r="5" fill="#1E9BFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         판테놀 · 6월: 79
        </title>
       </circle>
       <circle cx="228" cy="120" r="5" fill="#1E9BFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         판테놀 · 7월: 78
        </title>
       </circle>
       <circle cx="396" cy="120" r="5" fill="#1E9BFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         판테놀 · 8월: 78
        </title>
       </circle>
       <circle cx="564" cy="125" r="5" fill="#1E9BFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         판테놀 · 9월: 77
        </title>
       </circle>
       <circle cx="732" cy="125" r="5" fill="#1E9BFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         판테놀 · 10월: 77
        </title>
       </circle>
       <circle cx="900" cy="125" r="7" fill="#1E9BFF" stroke="#FFFFFF" strokeWidth="2">
        <title>
         판테놀 · 11월: 77
        </title>
       </circle>
       <text x="916" y="133" fontSize="22" fontWeight="700" fill="#14194D">
        판테놀 77
       </text>
      </svg>
     </div>
     <div className="rise" style={css("flex: 1; min-width: 0; box-sizing: border-box; background: #EEE5FF; border-radius: 28px; padding: 20px 26px; display: flex; flex-direction: column; justify-content: center")}>
      <div style={css("display: flex; align-items: baseline; justify-content: space-between; gap: 10px; padding-bottom: 10px")}>
       <div style={css("font-size: 27px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        신제품 기회 성분
       </div>
       <div style={css("font-size: 19px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        6개월 관심도 변화
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 2px; padding: 0 0 14px; ")}>
       <div style={css("display: flex; align-items: baseline; justify-content: space-between; gap: 10px")}>
        <div style={css("font-size: 46px; font-weight: 700; line-height: 1.15; color: #14194D")}>
         PDRN
        </div>
        <div style={css("font-family: 'Caprasimo', serif; font-size: 38px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
         +18
        </div>
       </div>
       <div style={css("font-size: 20px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
        건성 · 예민한 피부 Twin에도 잘 맞아요.
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 2px; padding: 14px 0; border-top: 1.5px solid rgba(20,25,77,0.12);")}>
       <div style={css("display: flex; align-items: baseline; justify-content: space-between; gap: 10px")}>
        <div style={css("font-size: 30px; font-weight: 700; line-height: 1.15; color: #14194D")}>
         세라마이드
        </div>
        <div style={css("font-family: 'Caprasimo', serif; font-size: 28px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
         +4
        </div>
       </div>
       <div style={css("font-size: 20px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
        건성 Twin의 86%가 잘 맞았어요.
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 2px; padding: 14px 0 0; border-top: 1.5px solid rgba(20,25,77,0.12);")}>
       <div style={css("display: flex; align-items: baseline; justify-content: space-between; gap: 10px")}>
        <div style={css("font-size: 30px; font-weight: 700; line-height: 1.15; color: #14194D")}>
         판테놀
        </div>
        <div style={css("font-family: 'Caprasimo', serif; font-size: 28px; line-height: 1.1; color: #14194D; white-space: nowrap")}>
         −2
        </div>
       </div>
       <div style={css("font-size: 20px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
        예민한 피부 Twin의 83%가 잘 맞았어요.
       </div>
      </div>
     </div>
    </div>
    <div style={css("display: flex; gap: 20px; align-items: stretch")}>
     <div className="rise" style={css("flex: 1.7; min-width: 0; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 20px 24px 16px; display: flex; flex-direction: column; gap: 10px")}>
      <div style={css("display: flex; align-items: flex-start; justify-content: space-between; gap: 12px")}>
       <div>
        <div style={css("font-size: 27px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         피부 타입별로 잘 맞은 성분
        </div>
        <div style={css("font-size: 19px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
         {ui("사용자 Twin에서 '잘 맞아요'로 기록된 비율 (%)")}
        </div>
       </div>
       <span style={css("font-size: 17px; font-weight: 700; color: #14194D; background: #DDF8EC; border-radius: 12px; padding: 4px 12px; white-space: nowrap")}>
        동의 · 비식별 데이터
       </span>
      </div>
      <div style={css("display: grid; grid-template-columns: 130px repeat(5, minmax(0, 1fr)); gap: 4px; align-items: center")}>
       <div></div>
       <div data-col-head="" style={css("text-align: center; font-size: 18px; font-weight: 700; color: #4A4F73; white-space: nowrap")}>
        PDRN
       </div>
       <div data-col-head="" style={css("text-align: center; font-size: 18px; font-weight: 700; color: #4A4F73; white-space: nowrap")}>
        세라마이드
       </div>
       <div data-col-head="" style={css("text-align: center; font-size: 18px; font-weight: 700; color: #4A4F73; white-space: nowrap")}>
        판테놀
       </div>
       <div data-col-head="" style={css("text-align: center; font-size: 18px; font-weight: 700; color: #4A4F73; white-space: nowrap")}>
        나이아신아마이드
       </div>
       <div data-col-head="" style={css("text-align: center; font-size: 18px; font-weight: 700; color: #4A4F73; white-space: nowrap")}>
        향료
       </div>
       <div style={css("font-size: 20px; font-weight: 700; color: #14194D; white-space: nowrap")}>
        건성
       </div>
       <div title="건성 · PDRN: 78%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.86); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        78
       </div>
       <div title="건성 · 세라마이드: 86%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.95); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        86
       </div>
       <div title="건성 · 판테놀: 74%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.82); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        74
       </div>
       <div title="건성 · 나이아신아마이드: 52%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.56); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        52
       </div>
       <div title="건성 · 향료: 31%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.32); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        31
       </div>
       <div style={css("font-size: 20px; font-weight: 700; color: #14194D; white-space: nowrap")}>
        복합성
       </div>
       <div title="복합성 · PDRN: 69%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.76); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        69
       </div>
       <div title="복합성 · 세라마이드: 71%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.78); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        71
       </div>
       <div title="복합성 · 판테놀: 70%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.77); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        70
       </div>
       <div title="복합성 · 나이아신아마이드: 63%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.69); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        63
       </div>
       <div title="복합성 · 향료: 38%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.40); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        38
       </div>
       <div style={css("font-size: 20px; font-weight: 700; color: #14194D; white-space: nowrap")}>
        지성
       </div>
       <div title="지성 · PDRN: 58%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.63); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        58
       </div>
       <div title="지성 · 세라마이드: 49%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.53); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        49
       </div>
       <div title="지성 · 판테놀: 66%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.72); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        66
       </div>
       <div title="지성 · 나이아신아마이드: 72%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.79); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        72
       </div>
       <div title="지성 · 향료: 35%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.37); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        35
       </div>
       <div style={css("font-size: 20px; font-weight: 700; color: #14194D; white-space: nowrap")}>
        예민한 피부
       </div>
       <div title="예민한 피부 · PDRN: 74%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.82); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        74
       </div>
       <div title="예민한 피부 · 세라마이드: 81%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.90); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        81
       </div>
       <div title="예민한 피부 · 판테놀: 83%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.92); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #FFFFFF")}>
        83
       </div>
       <div title="예민한 피부 · 나이아신아마이드: 41%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.44); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        41
       </div>
       <div title="예민한 피부 · 향료: 12%" style={css("display: flex; align-items: center; justify-content: center; height: 38px; border-radius: 10px; background: rgba(122,108,255,0.10); font-family: 'DM Sans', sans-serif; font-size: 20px; font-weight: 700; color: #14194D")}>
        12
       </div>
      </div>
      <div style={css("font-size: 20px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
       예민한 피부는 판테놀 · 세라마이드에 반응이 좋고, 향료는 12%만 잘 맞았어요.
      </div>
     </div>
     <div className="rise" style={css("flex: 1; min-width: 0; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 20px 24px 16px; display: flex; flex-direction: column; gap: 12px")}>
      <div>
       <div style={css("font-size: 27px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        사용자가 피하는 성분
       </div>
       <div style={css("font-size: 19px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        {ui("Twin에 '꼭 피함'으로 등록된 비율")}
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 14px")}>
       <div title="향료: 46%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 110px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         향료
        </div>
        <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 92%; height: 22px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         46%
        </div>
       </div>
       <div title="에탄올: 38%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 110px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         에탄올
        </div>
        <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 76%; height: 22px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         38%
        </div>
       </div>
       <div title="리모넨: 21%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 110px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         리모넨
        </div>
        <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 42%; height: 22px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         21%
        </div>
       </div>
       <div title="실리콘: 14%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 110px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         실리콘
        </div>
        <div style={css("flex: 1; height: 22px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 28%; height: 22px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         14%
        </div>
       </div>
      </div>
      <div style={css("font-size: 20px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
       무향 제품이 유리해요.
      </div>
     </div>
    </div>
   </div>
  </div>
  );
}
