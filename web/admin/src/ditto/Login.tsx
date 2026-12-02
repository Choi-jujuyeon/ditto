// 관리자 로그인 /admin/login. 디자인 파일에는 이 화면이 없어서 소비자 로그인(login.html)의 틀을 그대로 쓰고 글만 바꿨다.
// 이메일 로그인 (docs/05 2절). 시연 계정은 시드 계정에 비밀번호를 넣어 쓴다(docs/14 8절). 소비자 계정은 들어올 수 없다. 오류는 디자인의 알림 한 줄로 보여 준다.
import { ui } from "@shared/i18n";
import { useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { ApiError } from "@shared/api";
import { css, img, useTitle, useWire } from "@shared/ditto/runtime";
import { toast, wireU } from "@shared/ditto/wire";
import { api } from "../api";
import { useSignIn, type AdminAuthResponse } from "../auth";
import type { components } from "../api-types";

type AdminLoginRequest = components["schemas"]["AdminLoginRequest"];

function errorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return ui("이메일이나 비밀번호가 맞지 않아요.");
    if (err.status === 403) return ui("관리자 계정으로만 들어올 수 있어요.");
    if (err.status === 422) return ui("이메일과 비밀번호를 입력해 주세요.");
    if (err.status === 429) return ui("시도가 너무 잦아요. 잠시 뒤에 다시 해 주세요.");
  }
  return ui("로그인하지 못했어요. 잠시 뒤에 다시 해 주세요.");
}

export default function Login() {
  const root = useRef<HTMLDivElement>(null);
  useWire(root, wireU);
  useTitle(ui("Ditto · 관리자 로그인"));
  const signIn = useSignIn();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const say = (msg: string) => {
    if (root.current) toast(root.current, ui(msg));
  };

  const login = useMutation({
    mutationFn: (body: AdminLoginRequest) => api.request<AdminAuthResponse>("/admin/auth/login", { body }),
    onSuccess: signIn,
    onError: (err) => say(errorText(err)),
  });
  const busy = login.isPending;

  function submit() {
    if (busy) return;
    if (!email || !password) say(ui("이메일과 비밀번호를 입력해 주세요."));
    else login.mutate({ email, password });
  }
  function onLogin(e: MouseEvent) {
    e.preventDefault();
    submit();
  }
  function onEnter(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.nativeEvent.isComposing) submit();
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
      Know your customers before launch.
     </p>
     <div style={css("display: flex; flex-direction: column; gap: 14px")}>
      <div style={css("display: flex; align-items: center; gap: 12px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        동의한 Twin 데이터로
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        성분 트렌드를 읽어요
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        출시하기 전에
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        Twin에게 먼저 물어봐요
       </div>
      </div>
      <div style={css("display: flex; align-items: center; gap: 12px")}>
       <svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="#14194D" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3.5 9.5l3.5 3.5 7.5-8" />
       </svg>
       <div style={css("font-size: 29px; font-weight: 400; line-height: 1.5; color: #14194D;")}>
        고친 안은
       </div>
       <div style={css("font-size: 29px; font-weight: 700; line-height: 1.5; color: #14194D;")}>
        같은 Twin으로 다시 봐요
       </div>
      </div>
     </div>
    </div>
    <div style={css("flex: 1 1 520px; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 18px; max-width: 620px")}>
     <a href="/admin/login" style={css("display: flex; align-items: center; gap: 8px; min-height: 44px; font-family: 'Caprasimo', serif; font-size: 30px; color: #14194D; text-decoration: none")}>
      <svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true">
       <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" stroke="#14194D" strokeWidth="2" strokeLinejoin="round" />
      </svg>
      Ditto
     </a>
     <h1 style={css("margin: 0; font-size: 60px; line-height: 1.3; font-weight: 700; color: #14194D")}>
      마케팅팀 로그인
     </h1>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="em" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       이메일
      </label>
      <input id="em" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} onKeyDown={onEnter} placeholder="you@company.com" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
     </div>
     <div style={css("display: flex; flex-direction: column; gap: 8px; min-width: 0; ")}>
      <label htmlFor="pw" style={css("font-size: 22px; font-weight: 700; color: #4A4F73")}>
       비밀번호
      </label>
      <input id="pw" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} onKeyDown={onEnter} placeholder="비밀번호" style={css("box-sizing: border-box; width: 100%; min-height: 56px; font-family: inherit; font-size: 26px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 18px; padding: 0 20px")} />
     </div>
     <div style={css("display: flex; justify-content: space-between; align-items: center")}>
      <div style={css("font-size: 4px; font-weight: 400; line-height: 1.5; color: #14194D;")}></div>
      <button type="button" data-toast="비밀번호는 담당자에게 문의해 주세요." style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D; background: none; border: none; font-family: inherit; padding: 0; text-decoration: underline; cursor: pointer")}>
       비밀번호를 잊었어요
      </button>
     </div>
     <a className="cta" href="/" role="button" aria-disabled={busy} onClick={onLogin} style={css("display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 56px; box-sizing: border-box; padding: 6px 28px; border-radius: 28px; background: #14194D; color: #FFFFFF; box-shadow: 0 14px 26px -10px rgba(20,25,77,0.6); font-family: inherit; font-size: 26px; font-weight: 700; text-decoration: none; width: 100%; min-height: 60px; font-size: 27px;")}>
      {login.isPending ? ui("로그인하는 중") : ui("로그인")}
     </a>
     <div style={css("display: flex; align-items: center; justify-content: center; gap: 8px")}>
      <div style={css("font-size: 23px; font-weight: 400; line-height: 1.5; color: #4A4F73;")}>
       소비자이신가요?
      </div>
      <a href="/" style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 23px; font-weight: 700; color: #14194D")}>
       소비자 화면으로
      </a>
     </div>
    </div>
   </div>
  </div>
  );
}
