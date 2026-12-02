// Ditto 디자인의 admin-ideas.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { ui } from "@shared/i18n";
import { Link } from "react-router";
import { useTeam } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery } from "@tanstack/react-query";
import { getOverview, wireIdeasData } from "./data-wire";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";
import { wireIdeas } from "./wire";

export default function Ideas() {
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const overview = useQuery({ queryKey: ["ditto-overview"], queryFn: getOverview, retry: 1 });
  const gate = useWireGate(root, overview, {}, (r, c) => overview.data && wireIdeasData(overview.data)(r, c), wireIdeas, wireU);
  useTitle("Ditto · 관리자 · 분석 결과와 신제품 아이디어");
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
   <div data-body style={css("flex: 1; width: 100%; max-width: 1768px; margin: 0 auto; box-sizing: border-box; padding: 20px 64px 24px; display: flex; flex-direction: column; justify-content: center; gap: 22px")}>
    <div style={css("display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center")}>
     <div style={css("font-family: 'Caprasimo', serif; font-size: 30px; line-height: 1.1; color: #7A6CFF")}>
      From the trend data
     </div>
     <h1 style={css("margin: 0; font-size: 50px; line-height: 1.3; font-weight: 700; color: #14194D")}>
      트렌드 분석 결과, 이런 신제품이 유망해요.
     </h1>
     <div style={css("display: flex; align-items: center; gap: 10px")}>
      <div style={css("font-size: 23px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
       대시보드 데이터로 Ditto가 뽑은 아이디어 3개예요. 테스트할 하나를 골라 주세요.
      </div>
      <span style={css("display: inline-flex; align-items: center; font-size: 17px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 3px 12px; white-space: nowrap; display: none")}>
       샘플 데이터
      </span>
     </div>
    </div>
    <div role="group" aria-label="신제품 가설" style={css("display: flex; gap: 20px; align-items: stretch")}>
     <button type="button" data-hyp="a" aria-pressed="true" style={css("flex: 1 1 0; min-width: 0; box-sizing: border-box; font-family: inherit; text-align: left; color: #14194D; background: #EEE5FF; border: 3px solid #14194D; border-radius: 30px; padding: 26px 28px; display: flex; flex-direction: column; gap: 14px; cursor: pointer")}>
      <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 10px")}>
       <span style={css("font-family: 'Caprasimo', serif; font-size: 24px; color: #7A6CFF")}>
        Idea A
       </span>
       <span data-mark="" style={css("display: inline-flex; align-items: center; gap: 6px; font-size: 20px; font-weight: 700")}>
        <svg data-check="" width="26" height="26" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
         <path d="M3.5 9.5l3.5 3.5 7.5-8" />
        </svg>
        선택됨
       </span>
      </div>
      <div style={css("font-size: 34px; font-weight: 700; line-height: 1.3")}>
       장벽을 채우는 무향 수분크림
      </div>
      <div style={css("display: flex; flex-wrap: wrap; gap: 8px")}>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        PDRN
       </span>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        세라마이드
       </span>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        무향
       </span>
      </div>
      <div style={css("font-size: 21px; color: #4A4F73")}>
       {ui("타깃 · ")}
       <b style={css("font-weight: 700; color: #14194D")}>
        건성 · 예민한 피부
       </b>
      </div>
      <div style={css("height: 1.5px; background: rgba(20,25,77,0.12)")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #4A4F73")}>
       대시보드에서 본 근거
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px")}>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         PDRN 관심도 6개월간 +18
        </div>
       </div>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         건성 Twin의 86%가 세라마이드에 잘 맞음
        </div>
       </div>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         향료를 피하는 사용자 46%
        </div>
       </div>
      </div>
     </button>
     <button type="button" data-hyp="b" aria-pressed="false" style={css("flex: 1 1 0; min-width: 0; box-sizing: border-box; font-family: inherit; text-align: left; color: #14194D; background: #FFFFFF; border: 3px solid #E4E6F0; border-radius: 30px; padding: 26px 28px; display: flex; flex-direction: column; gap: 14px; cursor: pointer")}>
      <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 10px")}>
       <span style={css("font-family: 'Caprasimo', serif; font-size: 24px; color: #7A6CFF")}>
        Idea B
       </span>
       <span data-mark="" style={css("display: none; align-items: center; gap: 6px; font-size: 20px; font-weight: 700")}>
        <svg data-check="" width="26" height="26" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
         <path d="M3.5 9.5l3.5 3.5 7.5-8" />
        </svg>
        선택됨
       </span>
      </div>
      <div style={css("font-size: 34px; font-weight: 700; line-height: 1.3")}>
       예민한 피부용 진정 크림
      </div>
      <div style={css("display: flex; flex-wrap: wrap; gap: 8px")}>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        판테놀
       </span>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        세라마이드
       </span>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        무향
       </span>
      </div>
      <div style={css("font-size: 21px; color: #4A4F73")}>
       {ui("타깃 · ")}
       <b style={css("font-weight: 700; color: #14194D")}>
        예민한 피부
       </b>
      </div>
      <div style={css("height: 1.5px; background: rgba(20,25,77,0.12)")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #4A4F73")}>
       대시보드에서 본 근거
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px")}>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         예민한 피부 Twin의 83%가 판테놀에 잘 맞음
        </div>
       </div>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         향료는 12%만 잘 맞음
        </div>
       </div>
      </div>
     </button>
     <button type="button" data-hyp="c" aria-pressed="false" style={css("flex: 1 1 0; min-width: 0; box-sizing: border-box; font-family: inherit; text-align: left; color: #14194D; background: #FFFFFF; border: 3px solid #E4E6F0; border-radius: 30px; padding: 26px 28px; display: flex; flex-direction: column; gap: 14px; cursor: pointer")}>
      <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 10px")}>
       <span style={css("font-family: 'Caprasimo', serif; font-size: 24px; color: #7A6CFF")}>
        Idea C
       </span>
       <span data-mark="" style={css("display: none; align-items: center; gap: 6px; font-size: 20px; font-weight: 700")}>
        <svg data-check="" width="26" height="26" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
         <path d="M3.5 9.5l3.5 3.5 7.5-8" />
        </svg>
        선택됨
       </span>
      </div>
      <div style={css("font-size: 34px; font-weight: 700; line-height: 1.3")}>
       지성 피부용 가벼운 수분 젤
      </div>
      <div style={css("display: flex; flex-wrap: wrap; gap: 8px")}>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        나이아신아마이드
       </span>
       <span style={css("display: inline-flex; align-items: center; min-height: 42px; box-sizing: border-box; font-size: 22px; font-weight: 700; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 21px; padding: 0 16px; white-space: nowrap")}>
        판테놀
       </span>
      </div>
      <div style={css("font-size: 21px; color: #4A4F73")}>
       {ui("타깃 · ")}
       <b style={css("font-weight: 700; color: #14194D")}>
        지성 · 복합성
       </b>
      </div>
      <div style={css("height: 1.5px; background: rgba(20,25,77,0.12)")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #4A4F73")}>
       대시보드에서 본 근거
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px")}>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         지성 Twin의 72%가 나이아신아마이드에 잘 맞음
        </div>
       </div>
       <div style={css("display: flex; gap: 10px; align-items: flex-start")}>
        <span style={css("flex-shrink: 0; width: 8px; height: 8px; border-radius: 50%; background: #7A6CFF; margin-top: 12px")}></span>
        <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #14194D; ")}>
         세라마이드는 49%로 낮음
        </div>
       </div>
      </div>
     </button>
    </div>
    <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 20px")}>
     <Link to="/test/1" style={css("font-size: 23px; font-weight: 700; color: #14194D")}>
      가설 없이 직접 입력하기
     </Link>
     <div style={css("display: flex; gap: 12px")}>
      <Link className="cta" to="/" style={css("display: inline-flex; align-items: center; justify-content: center; min-height: 60px; box-sizing: border-box; padding: 6px 30px; border-radius: 30px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-size: 24px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
       대시보드로
      </Link>
      <Link data-go="" className="cta" to="/test/1" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 64px; box-sizing: border-box; padding: 6px 36px; border-radius: 32px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-size: 25px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
       <span data-go-label="">
        Idea A로 테스트 준비하기
       </span>
       <svg width="22" height="22" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 10h12M11 5l5 5-5 5" />
       </svg>
      </Link>
     </div>
    </div>
   </div>
  </div>
  );
}
