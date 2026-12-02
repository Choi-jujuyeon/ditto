// Ditto 디자인의 admin-test-4.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useRef } from "react";
import { Link, Navigate } from "react-router";
import { useTeam } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { getLaunchId, wireStep4, type Launch } from "./data-wire";
import ProposalRevision from "./ProposalRevision";
import { css, useTitle, useWireGate } from "@shared/ditto/runtime";
import { t } from "@shared/i18n";

export default function TestStep4() {
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const id = getLaunchId();
  const cache = useQueryClient();
  const queryKey = ["ditto-launch", id, 4] as const;
  const decide = (now: Launch, stage: "PLAN" | "PROPOSAL" | "CONFIRM") => api.request<Launch>(`/admin/launch-tests/${id}/decision`, { body: { expectedVersion: now.decisions.length, stage, action: "APPROVE" } });
  // 제안을 아직 받아들이지 않았으면 받아들여서 고친 안의 재평가 결과를 받는다
  const launch = useQuery({
    queryKey,
    enabled: id !== null,
    queryFn: async () => {
      let now = await api.request<Launch>(`/admin/launch-tests/${id}`);
      if (now.status === "WAITING_PLAN") now = await decide(now, "PLAN");
      if (now.status === "WAITING_PROPOSAL") now = await decide(now, "PROPOSAL");
      return now;
    },
    retry: 1,
  });
  const gate = useWireGate(root, launch, { wait: "고친 안을 같은 Twin으로 다시 평가하고 있어요. 30초쯤 걸릴 수 있어요.", restart: "/test/1" }, (r, c) => launch.data && wireStep4(launch.data, async () => {
    // 화면이 가진 상태는 오래됐을 수 있다(두 번 누름, 다른 창). 서버의 지금 상태를 보고 정한다
    let now = await api.request<Launch>(`/admin/launch-tests/${id}`);
    if (now.status === "WAITING_PROPOSAL") now = await decide(now, "PROPOSAL");
    if (now.status !== "CONFIRMED") now = await decide(now, "CONFIRM");
    cache.setQueryData(queryKey, now);
  })(r, c));
  const revision = launch.data?.allowedActions.includes("REJECT") ? launch.data : undefined;
  useTitle("Ditto · 관리자 · STEP 4 개선과 재검증");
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
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
       STEP 3 · AI 사전 테스트
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #7A6CFF")}></div>
      <div style={css("font-size: 19px; font-weight: 700; color: #14194D; white-space: nowrap")}>
       STEP 4 · 개선 · 재검증
      </div>
     </div>
    </div>
   </div>
   <div data-body style={css("flex: 1; width: 100%; max-width: 1688px; margin: 0 auto; box-sizing: border-box; padding: 12px 64px 24px; display: flex; flex-direction: column; justify-content: center; gap: 22px")}>
    <div style={css("display: flex; align-items: flex-end; justify-content: space-between; gap: 20px")}>
     <div>
      <div style={css("font-family: 'Caprasimo', serif; font-size: 30px; line-height: 1.1; color: #7A6CFF")}>
       {"Improve & re-test"}
      </div>
      <h1 style={css("margin: 0; font-size: 48px; line-height: 1.3; font-weight: 700; color: #14194D")}>
       성분을 바꾸니 반응이 이렇게 달라졌어요.
      </h1>
     </div>
     <span style={css("display: inline-flex; align-items: center; font-size: 17px; font-weight: 700; color: #14194D; background: #F6F7FB; border-radius: 12px; padding: 3px 12px; white-space: nowrap; display: none")}>
      샘플 데이터
     </span>
    </div>
    <div style={css("display: flex; gap: 24px; align-items: stretch")}>
     <div style={css("flex: 0 0 500px; display: flex; flex-direction: column; gap: 16px")}>
      <div style={css("align-self: flex-end; max-width: 92%; box-sizing: border-box; background: #14194D; border-radius: 26px 26px 6px 26px; padding: 18px 24px; font-size: 25px; line-height: 1.45; color: #FFFFFF")}>
       PDRN 원가가 너무 높아요. 향료 반응도 줄이고 싶어요.
      </div>
      <div className="pop" style={css("flex: 1; box-sizing: border-box; background: #F6F7FB; border-radius: 26px 26px 26px 6px; padding: 24px 26px; display: flex; flex-direction: column; justify-content: center; gap: 14px")}>
       <div style={css("font-size: 21px; font-weight: 700; line-height: 1.4; color: #7A6CFF; ")}>
        Ditto의 제안
       </div>
       <div style={css("font-size: 30px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        성분 두 가지를 바꿔 봤어요.
       </div>
       <div style={css("display: flex; flex-direction: column; gap: 10px")}>
        <span style={css("display: inline-flex; align-items: center; gap: 6px; min-height: 44px; box-sizing: border-box; font-size: 21px; font-weight: 700; color: #14194D; background: #EEE5FF; border: 2.5px solid #14194D; border-radius: 22px; padding: 0 16px; white-space: nowrap")}>
         PDRN → 베타글루칸
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 6px; min-height: 44px; box-sizing: border-box; font-size: 21px; font-weight: 700; color: #14194D; background: #EEE5FF; border: 2.5px solid #14194D; border-radius: 22px; padding: 0 16px; white-space: nowrap")}>
         향료 제거
        </span>
       </div>
       <div style={css("font-size: 21px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
        같은 가상 소비자 1,000명으로 다시 테스트했어요.
       </div>
      </div>
     </div>
     <div className="rise" style={css("box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 10px 30px rgba(20,25,77,0.06); border-radius: 28px; padding: 30px 34px; display: flex; flex-direction: column; gap: 16px; flex: 1; min-width: 0; justify-content: center; gap: 22px")}>
      <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 12px")}>
       <div style={css("font-size: 32px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
        개선 전후 비교
       </div>
       <div style={css("display: flex; gap: 20px; font-size: 21px; color: #14194D")}>
        <span style={css("display: inline-flex; align-items: center; gap: 8px")}>
         <span style={css("width: 16px; height: 16px; border-radius: 3px; background: #7A6CFF")}></span>
         A안 · 기존
        </span>
        <span style={css("display: inline-flex; align-items: center; gap: 8px")}>
         <span style={css("width: 16px; height: 16px; border-radius: 3px; background: #FF7A1A")}></span>
         B안 · 개선
        </span>
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px")}>
       <div style={css("display: flex; align-items: baseline; justify-content: space-between")}>
        <div style={css("font-size: 26px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         구매 의향
        </div>
        <div style={css("font-size: 22px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         8%p 높아짐
        </div>
       </div>
       <div title="A안 구매 의향: 58%" style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 52px; font-size: 21px; font-weight: 700; color: #14194D")}>
         {t("A안", "A")}
        </div>
        <div style={css("flex: 1; height: 26px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 58%; height: 26px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 23px; font-weight: 700; color: #14194D")}>
         58%
        </div>
       </div>
       <div style={css("height: 2px")}></div>
       <div title="B안 구매 의향: 66%" style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 52px; font-size: 21px; font-weight: 700; color: #14194D")}>
         {t("B안", "B")}
        </div>
        <div style={css("flex: 1; height: 26px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 66%; height: 26px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 23px; font-weight: 700; color: #14194D")}>
         66%
        </div>
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px")}>
       <div style={css("display: flex; align-items: baseline; justify-content: space-between")}>
        <div style={css("font-size: 26px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         부정 반응
        </div>
        <div style={css("font-size: 22px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         12%p 줄어듦
        </div>
       </div>
       <div title="A안 부정 반응: 21%" style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 52px; font-size: 21px; font-weight: 700; color: #14194D")}>
         {t("A안", "A")}
        </div>
        <div style={css("flex: 1; height: 26px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 21%; height: 26px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 23px; font-weight: 700; color: #14194D")}>
         21%
        </div>
       </div>
       <div style={css("height: 2px")}></div>
       <div title="B안 부정 반응: 9%" style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 52px; font-size: 21px; font-weight: 700; color: #14194D")}>
         {t("B안", "B")}
        </div>
        <div style={css("flex: 1; height: 26px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 9%; height: 26px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 23px; font-weight: 700; color: #14194D")}>
         9%
        </div>
       </div>
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 6px")}>
       <div style={css("display: flex; align-items: baseline; justify-content: space-between")}>
        <div style={css("font-size: 26px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         예상 원가 (A안 = 100)
        </div>
        <div style={css("font-size: 22px; font-weight: 700; line-height: 1.4; color: #14194D; ")}>
         36% 절감
        </div>
       </div>
       <div title="A안 예상 원가 (A안 = 100): 100" style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 52px; font-size: 21px; font-weight: 700; color: #14194D")}>
         {t("A안", "A")}
        </div>
        <div style={css("flex: 1; height: 26px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 100%; height: 26px; background: #7A6CFF; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 23px; font-weight: 700; color: #14194D")}>
         100
        </div>
       </div>
       <div style={css("height: 2px")}></div>
       <div title="B안 예상 원가 (A안 = 100): 64" style={css("display: flex; align-items: center; gap: 12px")}>
        <div style={css("flex: 0 0 52px; font-size: 21px; font-weight: 700; color: #14194D")}>
         {t("B안", "B")}
        </div>
        <div style={css("flex: 1; height: 26px; background: #F6F7FB; border-radius: 4px")}>
         <div className="grow" style={css("width: 64%; height: 26px; background: #FF7A1A; border-radius: 0 4px 4px 0")}></div>
        </div>
        <div style={css("flex: 0 0 64px; text-align: right; font-family: 'DM Sans', sans-serif; font-size: 23px; font-weight: 700; color: #14194D")}>
         64
        </div>
       </div>
      </div>
     </div>
    </div>
    <div style={css("display: flex; align-items: center; justify-content: space-between; gap: 20px")}>
     <div style={css("font-size: 18px; font-weight: 400; line-height: 1.4; color: #4A4F73; ")}>
      AI 사전 테스트 결과는 의사결정 참고 자료예요. 실제 반응은 달라질 수 있어요.
     </div>
     <div style={css("display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: center; gap: 12px")}>
      {revision && <ProposalRevision onReject={async note => {
        await api.request<Launch>(`/admin/launch-tests/${id}/decision`, {
          body: {
            expectedVersion: revision.decisions.length,
            stage: revision.status === "WAITING_PROPOSAL" ? "PROPOSAL" : "CONFIRM",
            action: "REJECT",
            note,
          },
        });
        window.location.reload();
      }} />}
      <Link className="cta" to="/test/1" style={css("display: inline-flex; align-items: center; justify-content: center; min-height: 60px; box-sizing: border-box; padding: 6px 30px; border-radius: 30px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-size: 24px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
       성분 다시 바꾸기
      </Link>
      <Link className="cta" to="/" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 64px; box-sizing: border-box; padding: 6px 36px; border-radius: 32px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-size: 25px; font-weight: 700; text-decoration: none; white-space: nowrap")}>
       B안으로 출시 검토하기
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
