import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// Ditto 디자인의 signup.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
// 가입과 구글 가입은 서버에 연결했다 (docs/04 2절). 오류는 디자인의 알림 한 줄로 보여 준다.
import { useRef, useState, type MouseEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { Link } from "react-router";
import { ApiError } from "@shared/api";
import { css, img, useTitle } from "@shared/ditto/runtime";
import { toast } from "@shared/ditto/wire";
import { api } from "../api";
import { useSignIn, type AuthResponse } from "../auth";
import { useAuthConfig } from "../auth-config";
import type { components } from "../api-types";
import GoogleOverlay from "./GoogleOverlay";

type SignupRequest = components["schemas"]["SignupRequest"];
type GoogleLoginRequest = components["schemas"]["GoogleLoginRequest"];
type GoogleAuthResponse = components["schemas"]["GoogleAuthResponse"];

const PASSWORD_MIN = 8;
const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function errorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 409) return phrase("이미 가입한 이메일이에요.");
    if (err.status === 422) return phrase("입력한 내용을 확인해 주세요.");
    if (err.status === 404) return phrase("지금은 가입을 받지 않아요.");
    if (err.status === 429) return phrase("시도가 너무 잦아요. 잠시 뒤에 다시 해 주세요.");
  }
  return phrase("가입하지 못했어요. 잠시 뒤에 다시 해 주세요.");
}

export default function Signup() {
  const root = useRef<HTMLDivElement>(null);
  useTitle("Ditto · 회원가입");
  const signIn = useSignIn();
  const config = useAuthConfig();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [displayName, setDisplayName] = useState("");
  // 필수 두 가지와 개인 추천은 켜진 채로, 마케팅 집계와 실험 참여는 꺼진 채로 시작한다
  const [agree, setAgree] = useState({ terms: true, privacy: true, personalization: true, marketing: false, experiment: false });
  const say = (msg: string) => {
    if (root.current) toast(root.current, msg);
  };

  const signup = useMutation({
    mutationFn: (body: SignupRequest) => api.request<AuthResponse>("/auth/signup", { body }),
    onSuccess: signIn,
    onError: (err) => say(errorText(err)),
  });
  const google = useMutation({
    mutationFn: (body: GoogleLoginRequest) => api.request<GoogleAuthResponse>("/auth/google", { body }),
    onSuccess: signIn,
    onError: () => say(phrase("구글로 가입하지 못했어요. 잠시 뒤에 다시 해 주세요.")),
  });
  const busy = signup.isPending || google.isPending;
  const googleClientId = config.data?.googleClientId ?? null;

  function onSubmit(e: MouseEvent) {
    e.preventDefault();
    if (busy) return;
    if (!EMAIL_PATTERN.test(email.trim())) return say(phrase("이메일 형식이 맞지 않아요."));
    if (password.length < PASSWORD_MIN) return say((activeLocale() === "en" ? `Use at least ${PASSWORD_MIN} characters for your password.` : `비밀번호는 ${PASSWORD_MIN}자 이상이어야 해요.`));
    if (password !== password2) return say(phrase("비밀번호가 서로 달라요."));
    if (!displayName.trim()) return say(phrase("닉네임을 입력해 주세요."));
    if (!agree.terms || !agree.privacy) return say(phrase("필수 약관에 동의해 주세요."));
    signup.mutate({
      email: email.trim(),
      password,
      displayName: displayName.trim(),
      consents: { personalization: agree.personalization, marketing: agree.marketing, experiment: agree.experiment },
    });
  }
  // 구글 버튼이 겹쳐 있으면 그 버튼이 누름을 받는다. 여기로 오는 것은 구글 가입을 쓸 수 없을 때다
  function onGoogle(e: MouseEvent) {
    e.preventDefault();
    say(phrase("지금은 구글 가입을 쓸 수 없어요."));
  }

  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   <div style={css("flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 28px; padding-bottom: 28px; display: flex; flex-wrap: wrap; gap: 48px; align-items: stretch")}>
    <div style={css("position: relative; flex: 1 1 640px; min-width: 0; box-sizing: border-box; background: linear-gradient(160deg, #EEF4FF 0%, #F3ECFF 100%); border-radius: 48px; padding: 64px; display: flex; flex-direction: column; justify-content: center; gap: 26px; overflow: hidden")}>
     <img src={img("16adc4abd2b09311cefb9a71fe548764")} alt="" aria-hidden="true" className="drop" style={css("--r: 14deg; animation-delay: 0.2s; position: absolute; right: -60px; top: 60px; width: 260px; height: 85px; transform: rotate(14deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
     <img src={img("93a96cb1b9621e46e92f4900d5d231ea")} alt="" aria-hidden="true" className="drop" style={css("--r: -8deg; animation-delay: 0.4s; position: absolute; right: 120px; bottom: 60px; width: 110px; height: 133px; transform: rotate(-8deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
     <p style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 120px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
      Ditto
     </p>
     <p style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 34px; line-height: 1.05; font-weight: 400; color: #14194D;")}>
      Meet your personal beauty twin.
     </p>
     <div style={css("display: flex; flex-direction: column; gap: 14px")}>
      <div data-intro-line="" style={css("display: flex; align-items: center; gap: 12px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        잘 맞았던 제품으로
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        내 피부 Twin을 만들어요
       </div>
      </div>
      <div data-intro-line="" style={css("display: flex; align-items: center; gap: 12px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        바르기 전에
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        Twin 얼굴에 먼저 발라 봐요
       </div>
      </div>
      <div data-intro-line="" style={css("display: flex; align-items: center; gap: 12px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        성분 분석은
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        Ditto가 알아서 해요
       </div>
      </div>
     </div>
    </div>
    <div style={css("flex: 1 1 520px; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 10px; max-width: 620px")}>
     <h1 style={css("margin: 0; font-size: 46px; line-height: 1.3; font-weight: 700; color: #14194D; white-space: nowrap")}>
      내 피부 Twin을 만들어 볼까요?
     </h1>
     <a className="cta" href="/onboarding" role="button" onClick={onGoogle} style={{ ...css("display: flex; align-items: center; justify-content: center; gap: 12px; min-height: 60px; box-sizing: border-box; border-radius: 30px; background: #FFFFFF; border: 1.5px solid #14194D; font-size: 26px; font-weight: 700; color: #14194D; text-decoration: none"), position: "relative", overflow: "hidden" }}>
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#14194D" strokeWidth="2" aria-hidden="true">
       <circle cx="12" cy="12" r="10" />
       <path d="M2 12h20M12 2c3 3 3 17 0 20M12 2c-3 3-3 17 0 20" />
      </svg>
      Google 계정으로 가입하기
      {googleClientId && <GoogleOverlay clientId={googleClientId} onCredential={(credential) => google.mutate({ credential })} />}
     </a>
     <div style={css("display: flex; align-items: center; gap: 14px")}>
      <div style={css("flex: 1; height: 1.5px; background: #E4E6F0")}></div>
      <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
       또는
      </div>
      <div style={css("flex: 1; height: 1.5px; background: #E4E6F0")}></div>
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="se" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       이메일
      </label>
      <input id="se" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
     </div>
     <div style={css("display: flex; flex-wrap: wrap; gap: 14px")}>
      <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; flex: 1 1 220px;")}>
       <label htmlFor="sp" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
        비밀번호
       </label>
       <input id="sp" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="8자 이상" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
      </div>
      <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; flex: 1 1 220px;")}>
       <label htmlFor="sp2" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
        비밀번호 확인
       </label>
       <input id="sp2" type="password" autoComplete="new-password" value={password2} onChange={(e) => setPassword2(e.target.value)} placeholder="한 번 더" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
      </div>
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="sn" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       닉네임
      </label>
      <input id="sn" type="text" autoComplete="nickname" value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="Twin이 부를 이름" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
     </div>
     <div style={css("box-sizing: border-box; background: #F6F7FB; border-radius: 24px; padding: 20px 22px; display: flex; flex-direction: column; gap: 10px")}>
      <div style={css("display: flex; align-items: flex-start; gap: 12px; min-height: 44px")}>
       <input id="t1" type="checkbox" checked={agree.terms} onChange={(e) => setAgree({ ...agree, terms: e.target.checked })} style={css("width: 24px; height: 24px; accent-color: #14194D; flex-shrink: 0; margin-top: 2px")} />
       <label htmlFor="t1" style={css("display: flex; flex-direction: column; gap: 2px")}>
        <span style={css("font-size: 25px; font-weight: 700; color: #14194D")}>
         [필수] 서비스 이용약관
        </span>
       </label>
      </div>
      <div style={css("display: flex; align-items: flex-start; gap: 12px; min-height: 44px")}>
       <input id="t2" type="checkbox" checked={agree.privacy} onChange={(e) => setAgree({ ...agree, privacy: e.target.checked })} style={css("width: 24px; height: 24px; accent-color: #14194D; flex-shrink: 0; margin-top: 2px")} />
       <label htmlFor="t2" style={css("display: flex; flex-direction: column; gap: 2px")}>
        <span style={css("font-size: 25px; font-weight: 700; color: #14194D")}>
         [필수] 개인정보 수집·이용
        </span>
       </label>
      </div>
      <div style={css("display: flex; align-items: flex-start; gap: 12px; min-height: 44px")}>
       <input id="t3" type="checkbox" checked={agree.personalization} onChange={(e) => setAgree({ ...agree, personalization: e.target.checked })} style={css("width: 24px; height: 24px; accent-color: #14194D; flex-shrink: 0; margin-top: 2px")} />
       <label htmlFor="t3" style={css("display: flex; flex-direction: column; gap: 2px")}>
        <span style={css("font-size: 25px; font-weight: 700; color: #14194D")}>
         [선택] 개인 추천
        </span>
       </label>
      </div>
      <div style={css("display: flex; align-items: flex-start; gap: 12px; min-height: 44px")}>
       <input id="t4" type="checkbox" checked={agree.marketing} onChange={(e) => setAgree({ ...agree, marketing: e.target.checked })} style={css("width: 24px; height: 24px; accent-color: #14194D; flex-shrink: 0; margin-top: 2px")} />
       <label htmlFor="t4" style={css("display: flex; flex-direction: column; gap: 2px")}>
        <span style={css("font-size: 25px; font-weight: 700; color: #14194D")}>
         [선택] 마케팅 집계
        </span>
       </label>
      </div>
      <div style={css("display: flex; align-items: flex-start; gap: 12px; min-height: 44px")}>
       <input id="t5" type="checkbox" checked={agree.experiment} onChange={(e) => setAgree({ ...agree, experiment: e.target.checked })} style={css("width: 24px; height: 24px; accent-color: #14194D; flex-shrink: 0; margin-top: 2px")} />
       <label htmlFor="t5" style={css("display: flex; flex-direction: column; gap: 2px")}>
        <span style={css("font-size: 25px; font-weight: 700; color: #14194D")}>
         [선택] 실험 참여
        </span>
       </label>
      </div>
     </div>
     <a className="cta" href="/onboarding" role="button" aria-disabled={busy} onClick={onSubmit} style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; width: 100%; min-height: 60px; font-size: 27px;")}>
      {signup.isPending ? phrase("가입하는 중") : phrase("가입하고 Twin 만들기")}
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
       <path d="M4 10h12M11 5l5 5-5 5" />
      </svg>
     </a>
     <div style={css("display: flex; align-items: center; justify-content: center; gap: 8px")}>
      <div style={css("font-size: 25px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       이미 계정이 있나요?
      </div>
      <Link to="/login" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D")}>
       로그인
      </Link>
     </div>
    </div>
   </div>
  </div>
  );
}
