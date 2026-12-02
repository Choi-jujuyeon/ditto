// Ditto 디자인의 admin-test-1.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link } from "react-router";
import { useTeam } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery } from "@tanstack/react-query";
import { getOverview, wireStep1 } from "./data-wire";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";
import { wireU } from "@shared/ditto/wire";

export default function TestStep1() {
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const overview = useQuery({ queryKey: ["ditto-overview"], queryFn: getOverview, retry: 1 });
  const gate = useWireGate(root, overview, {}, (r, c) => overview.data && wireStep1(overview.data)(r, c), wireU);
  useTitle("Ditto · 관리자 · STEP 1 신제품 정보 입력");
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
      <div style={css("height: 8px; border-radius: 4px; background: #7A6CFF")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
       STEP 1 · 제품 정보 입력
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #E4E6F0")}></div>
      <div style={css("font-size: 19px; font-weight: 400; color: #4A4F73; white-space: nowrap")}>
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
      AI pre-test
     </div>
     <h1 style={css("margin: 0; font-size: 50px; line-height: 1.3; font-weight: 700; color: #14194D")}>
      고른 아이디어(Idea A)를 확인하고, 필요하면 고쳐 주세요.
     </h1>
    </div>
    <div className="rise" style={css("width: 100%; max-width: 1100px; margin: 0 auto; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 32px 36px; display: flex; flex-direction: column; gap: 20px")}>
     <div style={css("display: flex; gap: 16px")}>
      <div style={css("display: flex; flex-direction: column; gap: 6px; min-width: 0; flex: 1")}>
       <div style={css("font-size: 21px; font-weight: 700; color: #4A4F73")}>
        타깃 국가
       </div>
       <div style={css("display: flex; align-items: center; min-height: 64px; box-sizing: border-box; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 0 20px; white-space: nowrap")}>
        미국
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px; min-width: 0; flex: 1")}>
       <div style={css("font-size: 21px; font-weight: 700; color: #4A4F73")}>
        제품 유형
       </div>
       <div style={css("display: flex; align-items: center; min-height: 64px; box-sizing: border-box; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 0 20px; white-space: nowrap")}>
        수분크림
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px; min-width: 0; flex: 1")}>
       <div style={css("font-size: 21px; font-weight: 700; color: #4A4F73")}>
        예상 판매 가격
       </div>
       <div data-price="" contentEditable suppressContentEditableWarning role="textbox" aria-label="예상 판매 가격(달러)" style={css("display: flex; align-items: center; min-height: 64px; box-sizing: border-box; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 0 20px; white-space: nowrap")}>
        $28
       </div>
      </div>
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 6px; min-width: 0; flex: 1")}>
      <div style={css("font-size: 21px; font-weight: 700; color: #4A4F73")}>
       타깃 소비자
      </div>
      <div style={css("display: flex; align-items: center; min-height: 64px; box-sizing: border-box; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 20px; padding: 0 20px; white-space: nowrap")}>
       20~30대 · 건성 · 예민한 피부
      </div>
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 8px")}>
      <div style={css("display: flex; align-items: center; justify-content: space-between")}>
       <div style={css("font-size: 21px; font-weight: 700; color: #4A4F73")}>
        구성 성분
       </div>
       <div style={css("font-size: 19px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        트렌드에서 가져온 성분은 보라색이에요
       </div>
      </div>
      <div style={css("display: flex; flex-wrap: wrap; gap: 10px")}>
       <span data-item="" style={css("display: inline-flex; align-items: center; gap: 10px; min-height: 56px; box-sizing: border-box; font-size: 25px; font-weight: 700; color: #14194D; background: #EEE5FF; border: 2.5px solid #14194D; border-radius: 28px; padding: 0 20px; white-space: nowrap")}>
        PDRN
        <button type="button" data-remove="" aria-label="PDRN 빼기" style={css("min-width: 32px; min-height: 44px; font-family: inherit; font-size: 22px; color: #4A4F73; background: none; border: none; padding: 0; cursor: pointer")}>
         ×
        </button>
       </span>
       <span data-item="" style={css("display: inline-flex; align-items: center; gap: 10px; min-height: 56px; box-sizing: border-box; font-size: 25px; font-weight: 700; color: #14194D; background: #EEE5FF; border: 2.5px solid #14194D; border-radius: 28px; padding: 0 20px; white-space: nowrap")}>
        세라마이드엔피
        <button type="button" data-remove="" aria-label="세라마이드엔피 빼기" style={css("min-width: 32px; min-height: 44px; font-family: inherit; font-size: 22px; color: #4A4F73; background: none; border: none; padding: 0; cursor: pointer")}>
         ×
        </button>
       </span>
       <span data-item="" style={css("display: inline-flex; align-items: center; gap: 10px; min-height: 56px; box-sizing: border-box; font-size: 25px; font-weight: 700; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 28px; padding: 0 20px; white-space: nowrap")}>
        글리세린
        <button type="button" data-remove="" aria-label="글리세린 빼기" style={css("min-width: 32px; min-height: 44px; font-family: inherit; font-size: 22px; color: #4A4F73; background: none; border: none; padding: 0; cursor: pointer")}>
         ×
        </button>
       </span>
       <span data-item="" style={css("display: inline-flex; align-items: center; gap: 10px; min-height: 56px; box-sizing: border-box; font-size: 25px; font-weight: 700; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 28px; padding: 0 20px; white-space: nowrap")}>
        판테놀
        <button type="button" data-remove="" aria-label="판테놀 빼기" style={css("min-width: 32px; min-height: 44px; font-family: inherit; font-size: 22px; color: #4A4F73; background: none; border: none; padding: 0; cursor: pointer")}>
         ×
        </button>
       </span>
       <span data-item="" style={css("display: inline-flex; align-items: center; gap: 10px; min-height: 56px; box-sizing: border-box; font-size: 25px; font-weight: 700; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 28px; padding: 0 20px; white-space: nowrap")}>
        향료
        <button type="button" data-remove="" aria-label="향료 빼기" style={css("min-width: 32px; min-height: 44px; font-family: inherit; font-size: 22px; color: #4A4F73; background: none; border: none; padding: 0; cursor: pointer")}>
         ×
        </button>
       </span>
       <span role="button" tabIndex={0} data-soon="" style={css("display: inline-flex; align-items: center; min-height: 56px; box-sizing: border-box; font-size: 23px; font-weight: 700; color: #14194D; border: 1.5px dashed #7A6CFF; border-radius: 28px; padding: 0 20px; cursor: pointer")}>
        + 성분 추가
       </span>
      </div>
     </div>
    </div>
    <div style={css("display: flex; justify-content: center")}>
     <Link className="cta" to="/test/2" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 64px; box-sizing: border-box; padding: 6px 36px; border-radius: 32px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-size: 25px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
      가상 소비자 1,000명 만들기
      <svg width="22" height="22" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
   </div>
  </div>
  );
}
