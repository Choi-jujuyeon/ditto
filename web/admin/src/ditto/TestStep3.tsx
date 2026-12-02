// Ditto 디자인의 admin-test-3.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link, Navigate } from "react-router";
import { useTeam } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { getLaunchId, wireStep3, type Launch } from "./data-wire";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";

export default function TestStep3() {
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const id = getLaunchId();
  // 계획을 아직 승인하지 않았으면 승인해서 평가 결과를 받는다
  const launch = useQuery({
    queryKey: ["ditto-launch", id, 3],
    enabled: id !== null,
    queryFn: async () => {
      const now = await api.request<Launch>(`/admin/launch-tests/${id}`);
      return now.status === "WAITING_PLAN" ? api.request<Launch>(`/admin/launch-tests/${id}/decision`, { body: { expectedVersion: now.decisions.length, stage: "PLAN", action: "APPROVE" } }) : now;
    },
    retry: 1,
  });
  const gate = useWireGate(root, launch, { wait: "Twin 전체를 평가하고 있어요. 30초쯤 걸릴 수 있어요.", restart: "/test/1" }, (r, c) => launch.data && wireStep3(launch.data)(r, c));
  useTitle("Ditto · 관리자 · STEP 3 사전 테스트 결과");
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
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
       STEP 2 · 가상 소비자 만들기
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #7A6CFF")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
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
   <div data-body style={css("flex: 1; width: 100%; max-width: 1688px; margin: 0 auto; box-sizing: border-box; padding: 12px 64px 24px; display: flex; flex-direction: column; justify-content: center; gap: 22px")}>
    <div style={css("display: flex; align-items: flex-end; justify-content: space-between; gap: 20px")}>
     <div>
      <div style={css("font-family: 'Caprasimo', serif; font-size: 30px; line-height: 1.1; color: #7A6CFF")}>
       Test result
      </div>
      <h1 style={css("margin: 0; font-size: 48px; line-height: 1.3; font-weight: 700; color: #14194D")}>
       가상 소비자 1,000명은 이렇게 반응했어요.
      </h1>
     </div>
     <span style={css("display: inline-flex; align-items: center; font-size: 17px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 3px 12px; white-space: nowrap; display: none")}>
      샘플 데이터
     </span>
    </div>
    <div style={css("display: flex; gap: 24px; align-items: stretch")}>
     <div className="rise" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 30px 34px; display: flex; flex-direction: column; gap: 16px; flex: 1; min-width: 0; justify-content: center")}>
      <div>
       <div style={css("font-size: 32px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        소비자 유형별 구매 의향
       </div>
       <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        가상 소비자 1,000명 · 가격 $28 기준
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 22px")}>
       <div title="건성: 74%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 170px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         건성
        </div>
        <div style={css("flex: 1; height: 40px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 74%; height: 40px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         74%
        </div>
       </div>
       <div title="복합성: 59%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 170px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         복합성
        </div>
        <div style={css("flex: 1; height: 40px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 59%; height: 40px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         59%
        </div>
       </div>
       <div title="예민한 피부: 41%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 170px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         예민한 피부
        </div>
        <div style={css("flex: 1; height: 40px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 41%; height: 40px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         41%
        </div>
       </div>
       <div title="지성: 38%" style={css("display: flex; align-items: center; gap: 14px")}>
        <div style={css("flex: 0 0 170px; font-size: 22px; font-weight: 700; color: #14194D; white-space: nowrap")}>
         지성
        </div>
        <div style={css("flex: 1; height: 40px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 38%; height: 40px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 21px; font-weight: 700; color: #14194D")}>
         38%
        </div>
       </div>
      </div>
      <div style={css("box-sizing: border-box; background: #FFE8D6; border-radius: 20px; padding: 14px 20px")}>
       <div style={css("font-size: 25px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        예민한 피부에서 가장 낮아요. 원인은 향료예요.
       </div>
      </div>
     </div>
     <div style={css("flex: 0 0 520px; display: flex; flex-direction: column; gap: 16px")}>
      <div className="rise" style={css("flex: 1; box-sizing: border-box; background: #EEE5FF; border-radius: 26px; padding: 18px 26px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
       <div style={css("font-size: 25px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        예상 선호도
       </div>
       <div style={css("font-family: 'Caprasimo', serif; font-size: 60px; line-height: 1.1; color: #14194D")}>
        72%
       </div>
      </div>
      <div className="rise" style={css("flex: 1; box-sizing: border-box; background: #E1F0FF; border-radius: 26px; padding: 18px 26px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
       <div style={css("font-size: 25px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        구매 의향
       </div>
       <div style={css("font-family: 'Caprasimo', serif; font-size: 60px; line-height: 1.1; color: #14194D")}>
        58%
       </div>
      </div>
      <div className="rise" style={css("flex: 1; box-sizing: border-box; background: #FFE8D6; border-radius: 26px; padding: 18px 26px; display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
       <div style={css("font-size: 25px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        부정 반응
       </div>
       <div style={css("font-family: 'Caprasimo', serif; font-size: 60px; line-height: 1.1; color: #14194D")}>
        21%
       </div>
      </div>
      <div className="rise" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 22px 26px; display: flex; flex-direction: column; gap: 16px; ")}>
       <div style={css("display: flex; flex-direction: column; gap: 4px")}>
        <div style={css("display: flex; align-items: center; gap: 8px")}>
         <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #2FD18A")}></span>
         <div style={css("font-size: 21px; font-weight: 700; line-height: 1.4; color: #4A4F73; ")}>
          가장 많이 좋아한 이유
         </div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         PDRN · 세라마이드로 장벽이 채워질 것 같아요
        </div>
        <div style={css("font-size: 20px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
         412명이 이렇게 답했어요
        </div>
       </div>
       <div style={css("height: 1px; background: #E4E6F0")}></div>
       <div style={css("display: flex; flex-direction: column; gap: 4px")}>
        <div style={css("display: flex; align-items: center; gap: 8px")}>
         <span style={css("width: 14px; height: 14px; border-radius: 50%; background: #F0323C")}></span>
         <div style={css("font-size: 21px; font-weight: 700; line-height: 1.4; color: #4A4F73; ")}>
          가장 많이 망설인 이유
         </div>
        </div>
        <div style={css("font-size: 25px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         향료가 있어 예민한 피부에 걱정돼요
        </div>
        <div style={css("font-size: 20px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
         143명이 이렇게 답했어요
        </div>
       </div>
      </div>
     </div>
    </div>
    <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 20px")}>
     <div style={css("font-size: 18px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
      AI 사전 테스트 결과는 의사결정 참고 자료예요. 실제 반응은 달라질 수 있어요.
     </div>
     <Link className="cta" to="/test/4" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 64px; box-sizing: border-box; padding: 6px 36px; border-radius: 32px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-size: 25px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
      성분 바꿔서 다시 테스트하기
      <svg width="22" height="22" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
   </div>
  </div>
  );
}
