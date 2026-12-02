import { ui as phrase, useLocale, getLocale as activeLocale, t } from "@shared/i18n";
// Ditto 디자인의 onboarding-concern.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useEffect, useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { useName } from "./me";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { refreshConcernLabels, wireConcern, wireConcernReset } from "./onb-wire";
import { css, img, useTitle, useWire } from "@shared/ditto/runtime";
import { busy, toast, wireU } from "@shared/ditto/wire";

export default function OnboardingConcern() {
  const name = useName();
  const logout = useLogoutConfirm(useSignOut());
  const root = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  // 온보딩에서 모은 답으로 Twin 을 만든다 (POST /twin/bootstrap)
  const create = useMutation({
    mutationFn: (body: components["schemas"]["BootstrapRequest"]) => api.request<components["schemas"]["BootstrapResponse"]>("/twin/bootstrap", { body }),
    onSuccess: async () => {
      await queryClient.invalidateQueries();
      navigate("/onboarding/done");
    },
    onError: (err) => {
      if (!root.current) return;
      if (err instanceof ApiError && err.status === 409) {
        toast(root.current, phrase("이미 Twin이 있어요. 내 Twin으로 갈게요."));
        window.setTimeout(() => navigate("/twin"), 1200);
      } else toast(root.current, phrase("Twin을 만들지 못했어요. 잠시 뒤에 다시 해 주세요."));
    },
  });
  // 만드는 동안 "Twin 만들기" 버튼의 글자를 바꾸고 다시 눌리지 않게 한다. 실패하면 되돌린다
  const submit = (body: components["schemas"]["BootstrapRequest"]) => {
    const a = root.current?.querySelector<HTMLElement>('a[href$="/onboarding/done"]');
    if (a?.getAttribute("aria-busy") === "true") return;
    const release = a ? busy(a, phrase("Twin을 만드는 중이에요")) : () => {};
    create.mutate(body, { onError: () => release() });
  };
  useWire(root, wireConcern(submit), wireU, wireConcernReset);
  const locale = useLocale();
  useEffect(() => { if (root.current) refreshConcernLabels(root.current); }, [locale]);
  useTitle("Ditto · 온보딩 4 고민");
  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   <img src={img("16adc4abd2b09311cefb9a71fe548764")} alt="" aria-hidden="true" className="drop" style={css("--r: -14deg; animation-delay: 0.15s; position: absolute; left: -90px; top: 380px; width: 260px; height: 85px; transform: rotate(-14deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("93a96cb1b9621e46e92f4900d5d231ea")} alt="" aria-hidden="true" className="drop" style={css("--r: -8deg; animation-delay: 0.5s; position: absolute; right: 110px; top: 260px; width: 110px; height: 133px; transform: rotate(-8deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("b6963fac444323f5f32119311f6d460c")} alt="" aria-hidden="true" className="drop" style={css("--r: 12deg; animation-delay: 0.25s; position: absolute; right: -100px; bottom: 220px; width: 260px; height: 94px; transform: rotate(12deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; display: flex; align-items: center; justify-content: space-between; gap: 24px; padding-top: 18px; padding-bottom: 18px")}>
    <Link to="/welcome" style={css("display: flex; align-items: center; gap: 8px; min-height: 44px; font-family: 'Caprasimo', serif; font-size: 30px; color: #14194D; text-decoration: none")}>
     <svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true">
      <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" stroke="#14194D" strokeWidth="2" strokeLinejoin="round" />
     </svg>
     Ditto
    </Link>
    <div role="button" tabIndex={0} aria-haspopup="dialog" onClick={logout.open} style={css("display: flex; align-items: center; gap: 10px; min-height: 48px; box-sizing: border-box; padding: 0 18px 0 6px; border-radius: 24px; background: #F6F7FB; font-size: 23px; font-weight: 700; color: #14194D; cursor: pointer")}>
     <span aria-hidden="true" style={css("display: inline-flex; align-items: center; justify-content: center; width: 36px; height: 36px; border-radius: 50%; background: #FFE3F0; font-size: 22px; font-weight: 700; color: #FF5FA8")}>
      {name.slice(0, 1)}
     </span>
     {(activeLocale() === "en" ? name : `${name}님`)}
     {logout.modal}
    </div>
   </div>
   <div aria-hidden="true" style={css("position: relative; width: 100%; height: 1px; flex-shrink: 0; background: #E4E6F0")}></div>
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding: 16px 64px 12px; display: flex; justify-content: center; align-items: flex-end; gap: 20px")}>
    <div style={css("flex: 1; max-width: 720px; display: flex; gap: 10px")}>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 20px; font-weight: 400; color: #14194D")}>
       {t("잘 맞는 제품", "Liked")}
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 20px; font-weight: 400; color: #14194D")}>
       {t("안 맞은 제품", "Didn’t like")}
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #14194D")}></div>
      <div style={css("font-size: 20px; font-weight: 400; color: #14194D")}>
       {t("피부 타입", "Skin type")}
      </div>
     </div>
     <div style={css("flex: 1; display: flex; flex-direction: column; gap: 6px")}>
      <div style={css("height: 8px; border-radius: 4px; background: #7A6CFF")}></div>
      <div style={css("font-size: 20px; font-weight: 700; color: #14194D")}>
       {t("고민", "Concerns")}
      </div>
     </div>
    </div>
    <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73; white-space: nowrap")}>
     약 3분
    </div>
   </div>
   <div style={css("position: relative; flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding: 8px 64px 20px; display: grid; grid-template-columns: minmax(0, 4fr) minmax(0, 6fr); gap: 48px; align-items: center")}>
    <section aria-label="Ditto의 질문" style={css("min-width: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 26px")}>
     <div aria-hidden="true" style={css("position: relative; flex-shrink: 0; width: 180px; height: 170px; margin-top: -10px; --bu: 0.5px;")}>
      <div className="botshadow" style={css("position: absolute; left: 52px; bottom: 0; width: 75px; height: 12px; border-radius: 50%; background: radial-gradient(ellipse, rgba(122,108,255,0.45), rgba(122,108,255,0) 70%)")}></div>
      <div className="botorbit" style={css("position: absolute; left: 15px; top: 0; width: 150px; height: 150px")}>
       <div className="twinkle" style={css("position: absolute; left: 72px; top: -3px; width: 7px; height: 7px; border-radius: 50%; background: #FFFFFF; box-shadow: 0 0 7px #FFFFFF; animation-delay: 0s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 137px; top: 109px; width: 6px; height: 6px; border-radius: 50%; background: #FF8AC4; box-shadow: 0 0 6px #FF8AC4; animation-delay: 0.6s")}></div>
       <div className="twinkle" style={css("position: absolute; left: 6px; top: 108px; width: 8px; height: 8px; border-radius: 50%; background: #8FD0FF; box-shadow: 0 0 8px #8FD0FF; animation-delay: 1.2s")}></div>
       <svg className="twinkle" width="11" height="11" viewBox="0 0 26 26" style={css("position: absolute; left: 129px; top: 20px; animation-delay: .9s")}>
        <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" />
       </svg>
      </div>
      <div className="botfloat" style={css("position: absolute; left: 25px; top: 10px; width: 130px; height: 130px")}>
       <div className="glow" style={css("position: absolute; left: -32px; top: -26px; width: 195px; height: 195px; border-radius: 50%; background: radial-gradient(circle, rgba(255,95,168,0.38), rgba(30,155,255,0.26) 45%, rgba(255,255,255,0) 70%); filter: blur(10px)")}></div>
       <div className="spin shard" aria-hidden="true" style={css("position: absolute; left: -25%; top: -25%; width: 150%; height: 150%; border-radius: 50%; background: conic-gradient(from 0deg, rgba(143,208,255,0) 0deg, rgba(143,208,255,0.85) 35deg, rgba(143,208,255,0) 70deg, rgba(181,140,255,0) 120deg, rgba(181,140,255,0.6) 150deg, rgba(181,140,255,0) 180deg, rgba(255,138,196,0) 220deg, rgba(255,138,196,0.75) 250deg, rgba(255,138,196,0) 285deg); -webkit-mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); mask-image: radial-gradient(circle closest-side, transparent 0 62%, #000 70%, transparent 100%); filter: blur(6px); opacity: 0.6")}></div>
       <div className="botsquash" style={css("position: absolute; left: 0; top: 0; width: 130px; height: 130px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 72% 72%, #FF2D55 0%, rgba(255,45,85,0) 48%), radial-gradient(circle at 22% 72%, #2F6BFF 0%, rgba(47,107,255,0) 52%), radial-gradient(circle at 75% 22%, #B58CFF 0%, rgba(181,140,255,0) 50%), radial-gradient(circle at 50% 50%, #FF8AC4 0%, #7A6CFF 100%); box-shadow: inset -8px -10px 23px rgba(20,25,77,0.35), inset 6px 6px 20px rgba(255,255,255,0.55), 0 20px 39px -13px rgba(122,108,255,0.55)")}>
        <div className="spin" style={css("position: absolute; left: -20%; top: -20%; width: 140%; height: 140%; background: conic-gradient(from 0deg, rgba(255,255,255,0) 0deg, rgba(255,255,255,0.7) 60deg, rgba(255,95,168,0.55) 140deg, rgba(30,155,255,0.6) 220deg, rgba(255,255,255,0) 300deg); filter: blur(9px); mix-blend-mode: screen; opacity: 0.75")}></div>
        <div style={css("position: absolute; left: 16%; top: 10%; width: 34%; height: 22%; border-radius: 50%; background: radial-gradient(ellipse, rgba(255,255,255,0.9), rgba(255,255,255,0) 70%); transform: rotate(-25deg)")}></div>
        <div className="boteyes" style={css("position: absolute; left: 0; top: 0; width: 130px; height: 130px")}>
         <div className="blink" style={css("position: absolute; left: 51px; top: 52px; width: 10px; height: 21px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
         <div className="blink" style={css("position: absolute; left: 69px; top: 52px; width: 10px; height: 21px; border-radius: 999px; background: #FFFFFF; box-shadow: 0 2px 6px rgba(20,25,77,0.2)")}></div>
        </div>
       </div>
      </div>
     </div>
     <div className="pop" style={css("position: relative; width: 100%; box-sizing: border-box; display: flex; flex-direction: column; align-items: center")}>
      <h1 style={css("margin: 0; font-size: 55px; line-height: 1.35; font-weight: 700; color: #14194D; text-align: center; word-break: keep-all")}>
       요즘 가장 신경 쓰이는
       <br />
       피부 고민은 뭐예요?
      </h1>
     </div>
    </section>
    <section data-concern-options="" aria-label="피부 고민 선택" style={css("min-width: 0; box-sizing: border-box; background: #FFFFFF; border: 1.5px solid #E4E6F0; box-shadow: 0 18px 44px rgba(20,25,77,0.08); border-radius: 32px; padding: 28px 30px; display: flex; flex-direction: column; gap: 18px")}>
     <div style={css("font-size: 27px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
      세 개까지 골라 주세요. Twin 얼굴에 표시해 둘게요.
     </div>
     <div style={css("display: flex; flex-wrap: wrap; justify-content: center; gap: 10px")}>
      <button data-concern="건조함" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFE3F0; border: 2.5px solid #14194D; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       건조함
      </button>
      <button data-concern="속당김" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFE3F0; border: 2.5px solid #14194D; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       속당김
      </button>
      <button data-concern="붉어짐" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFE3F0; border: 2.5px solid #14194D; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       붉어짐
      </button>
      <button data-concern="트러블" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       트러블
      </button>
      <button data-concern="모공" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       모공
      </button>
      <button data-concern="유분" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       유분
      </button>
      <button data-concern="칙칙함" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       칙칙함
      </button>
      <button data-concern="탄력" type="button" style={css("min-height: 48px; box-sizing: border-box; font-family: inherit; font-size: 25px; color: #14194D; background: #FFFFFF; border: 1.5px solid #E4E6F0; border-radius: 24px; padding: 6px 20px; display: inline-flex; align-items: center; gap: 6px")}>
       탄력
      </button>
     </div>
     <div style={css("height: 1.5px; background: #E4E6F0")}></div>
     <div style={css("display: flex; flex-direction: column; gap: 8px")}>
      <div style={css("display: flex; flex-wrap: wrap; align-items: center; gap: 10px")}>
       <div style={css("font-size: 31px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        이 성분은 꼭 피할게요. 맞나요?
       </div>
       <span style={css("display: inline-flex; align-items: center; font-size: 20px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 12px; padding: 4px 11px; white-space: nowrap")}>
        안 맞은 제품에서 찾았어요
       </span>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px; min-height: 44px")}>
       <input id="av향료" type="checkbox" defaultChecked style={css("width: 24px; height: 24px; accent-color: #14194D")} />
       <label htmlFor="av향료" style={css("display: flex; align-items: center; gap: 10px")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 23px; font-weight: 700; color: #14194D; background: #FFE1E3; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #F0323C")}></span>
         향료
        </span>
        <span style={css("font-size: 22px; color: #4A4F73")}>
         A 세럼에만 있었어요
        </span>
       </label>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px; min-height: 44px")}>
       <input id="av에탄올" type="checkbox" defaultChecked style={css("width: 24px; height: 24px; accent-color: #14194D")} />
       <label htmlFor="av에탄올" style={css("display: flex; align-items: center; gap: 10px")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 23px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #FF7A1A")}></span>
         에탄올
        </span>
        <span style={css("font-size: 22px; color: #4A4F73")}>
         A 세럼에만 있었어요
        </span>
       </label>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px; min-height: 44px")}>
       <input id="av리모넨" type="checkbox" style={css("width: 24px; height: 24px; accent-color: #14194D")} />
       <label htmlFor="av리모넨" style={css("display: flex; align-items: center; gap: 10px")}>
        <span style={css("display: inline-flex; align-items: center; gap: 7px; font-size: 23px; font-weight: 700; color: #14194D; background: #FFE8D6; border-radius: 14px; padding: 6px 12px; white-space: nowrap")}>
         <span style={css("width: 10px; height: 10px; border-radius: 5px; background: #FF7A1A")}></span>
         리모넨
        </span>
        <span style={css("font-size: 22px; color: #4A4F73")}>
         알레르기 주의 성분
        </span>
       </label>
      </div>
      <button type="button" data-soon="" className="cta" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #FFFFFF; color: #14194D; border: 1.5px solid #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 44px; font-size: 22px; padding: 4px 18px;")}>
       + 직접 추가
      </button>
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="free" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       더 알려 주고 싶은 게 있나요? (선택)
      </label>
      <textarea id="free" rows={2} style={css("box-sizing: border-box; width: 100%; font-family: inherit; font-size: 26px; line-height: 1.5; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 14px 18px; resize: none")} placeholder="출근 전에 매일 화장해요. 쿠션 밑에서 밀리는 게 싫어요." />
     </div>
    </section>
   </div>
   <div style={css("position: relative; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 0; padding-bottom: 28px")}>
    <Link className="cta" to="/onboarding/skin" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #F6F7FB; color: #14194D; font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; ")}>
     이전
    </Link>
    <div style={css("display: flex; gap: 12px")}>
     <Link className="cta" to="/onboarding/done" style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; min-height: 64px; font-size: 29px; padding: 6px 40px;")}>
      Twin 만들기
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </Link>
    </div>
   </div>
  </div>
  );
}
