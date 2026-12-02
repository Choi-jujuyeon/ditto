import { ui as phrase } from "@shared/i18n";
// Ditto 디자인의 login.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
// 로그인과 구글 로그인은 서버에 연결했다 (docs/04 2절). 시연 계정은 시드 계정에 비밀번호를 넣어 쓴다(docs/14 8절). 오류는 디자인의 알림 한 줄로 보여 준다.
import { useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { Link } from "react-router";
import { ApiError } from "@shared/api";
import { css, img, useTitle, useWire } from "@shared/ditto/runtime";
import { toast, wireU } from "@shared/ditto/wire";
import { api } from "../api";
import { useSignIn, type AuthResponse } from "../auth";
import { useAuthConfig } from "../auth-config";
import type { components } from "../api-types";
import GoogleOverlay from "./GoogleOverlay";

type LoginRequest = components["schemas"]["LoginRequest"];
type GoogleLoginRequest = components["schemas"]["GoogleLoginRequest"];
type GoogleAuthResponse = components["schemas"]["GoogleAuthResponse"];

function errorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return phrase("이메일이나 비밀번호가 맞지 않아요.");
    if (err.status === 403) return phrase("소비자 계정으로만 들어올 수 있어요.");
    if (err.status === 422) return phrase("이메일과 비밀번호를 입력해 주세요.");
    if (err.status === 429) return phrase("시도가 너무 잦아요. 잠시 뒤에 다시 해 주세요.");
  }
  return phrase("로그인하지 못했어요. 잠시 뒤에 다시 해 주세요.");
}

function googleErrorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return phrase("구글 계정을 확인하지 못했어요. 다시 해 주세요.");
    if (err.status === 403) return phrase("이 계정은 구글로 들어올 수 없어요.");
    if (err.status === 409) return phrase("이 이메일은 다른 구글 계정과 연결되어 있어요.");
    if (err.status === 429) return phrase("시도가 너무 잦아요. 잠시 뒤에 다시 해 주세요.");
  }
  return phrase("구글로 로그인하지 못했어요. 잠시 뒤에 다시 해 주세요.");
}

export default function Login() {
  const root = useRef<HTMLDivElement>(null);
  useWire(root, wireU);
  useTitle("Ditto · 로그인");
  const signIn = useSignIn();
  const config = useAuthConfig();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const say = (msg: string) => {
    if (root.current) toast(root.current, msg);
  };

  const login = useMutation({
    mutationFn: (body: LoginRequest) => api.request<AuthResponse>("/auth/login", { body }),
    onSuccess: signIn,
    onError: (err) => say(errorText(err)),
  });
  const google = useMutation({
    mutationFn: (body: GoogleLoginRequest) => api.request<GoogleAuthResponse>("/auth/google", { body }),
    onSuccess: signIn,
    onError: (err) => say(googleErrorText(err)),
  });
  const busy = login.isPending || google.isPending;
  const googleClientId = config.data?.googleClientId ?? null;

  function submit() {
    if (busy) return;
    if (!email || !password) say(phrase("이메일과 비밀번호를 입력해 주세요."));
    else login.mutate({ email, password });
  }
  function onLogin(e: MouseEvent) {
    e.preventDefault();
    submit();
  }
  function onEnter(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.nativeEvent.isComposing) submit();
  }
  // 구글 버튼이 겹쳐 있으면 그 버튼이 누름을 받는다. 여기로 오는 것은 구글 로그인을 쓸 수 없을 때다
  function onGoogle(e: MouseEvent) {
    e.preventDefault();
    say(phrase("지금은 구글 로그인을 쓸 수 없어요."));
  }

  return (
  <div ref={root} style={css("word-break: keep-all; overflow-wrap: break-word; text-wrap: pretty; position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   <div style={css("flex: 1; width: 100%; max-width: 1560px; margin: 0 auto; box-sizing: border-box; padding-left: 64px; padding-right: 64px; padding-top: 48px; padding-bottom: 48px; display: flex; flex-wrap: wrap; gap: 48px; align-items: stretch")}>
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
    <div style={css("flex: 1 1 520px; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 18px; max-width: 620px")}>
     <Link to="/welcome" style={css("display: flex; align-items: center; gap: 8px; min-height: 44px; font-family: 'Caprasimo', serif; font-size: 30px; color: #14194D; text-decoration: none")}>
      <svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true">
       <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" stroke="#14194D" strokeWidth="2" strokeLinejoin="round" />
      </svg>
      Ditto
     </Link>
     <h1 style={css("margin: 0; font-size: 60px; line-height: 1.3; font-weight: 700; color: #14194D")}>
      다시 만나서 반가워요
     </h1>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="em" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       이메일
      </label>
      <input id="em" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} onKeyDown={onEnter} placeholder="you@example.com" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="pw" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       비밀번호
      </label>
      <input id="pw" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} onKeyDown={onEnter} placeholder="비밀번호" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
     </div>
     <div style={css("display: flex; justify-content: space-between; align-items: center")}>
      <div style={css("font-size: 4px; font-weight: 400; line-height: 1.5; color: #14194D;")}></div>
      <button type="button" data-toast="비밀번호는 고객센터로 문의해 주세요." style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D; background: none; border: none; font-family: inherit; padding: 0; text-decoration: underline; cursor: pointer")}>
       비밀번호를 잊었어요
      </button>
     </div>
     <a className="cta" href="/twin" role="button" aria-disabled={busy} onClick={onLogin} style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; width: 100%; min-height: 60px; font-size: 27px;")}>
      {login.isPending ? phrase("로그인하는 중") : phrase("로그인")}
     </a>
     <div style={css("display: flex; align-items: center; gap: 14px")}>
      <div style={css("flex: 1; height: 1.5px; background: #E4E6F0")}></div>
      <div style={css("font-size: 22px; font-weight: 700; line-height: 1.5; color: #4A4F73;")}>
       또는
      </div>
      <div style={css("flex: 1; height: 1.5px; background: #E4E6F0")}></div>
     </div>
     <a className="cta" href="/twin" role="button" onClick={onGoogle} style={{ ...css("display: flex; align-items: center; justify-content: center; gap: 12px; min-height: 60px; box-sizing: border-box; border-radius: 30px; background: #FFFFFF; border: 1.5px solid #14194D; font-size: 26px; font-weight: 700; color: #14194D; text-decoration: none"), position: "relative", overflow: "hidden" }}>
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#14194D" strokeWidth="2" aria-hidden="true">
       <circle cx="12" cy="12" r="10" />
       <path d="M2 12h20M12 2c3 3 3 17 0 20M12 2c-3 3-3 17 0 20" />
      </svg>
      Google 계정으로 계속하기
      {googleClientId && <GoogleOverlay clientId={googleClientId} onCredential={(credential) => google.mutate({ credential })} />}
     </a>
     <div style={css("display: flex; align-items: center; justify-content: center; gap: 8px")}>
      <div style={css("font-size: 25px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       아직 계정이 없나요?
      </div>
      <Link to="/signup" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D")}>
       회원가입
      </Link>
     </div>
     <div style={css("display: flex; align-items: center; justify-content: center; gap: 8px")}>
      <div style={css("font-size: 23px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       기업 고객(CMO)이신가요?
      </div>
      <a href="/admin/" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 23px; font-weight: 700; color: #14194D")}>
       관리자 화면으로
      </a>
     </div>
    </div>
   </div>
  </div>
  );
}
