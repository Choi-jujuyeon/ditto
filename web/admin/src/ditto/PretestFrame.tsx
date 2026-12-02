import { ui, useLocale } from "@shared/i18n";
import { useEffect, type ReactNode } from "react";
import { Link } from "react-router";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import { useTeam } from "./me";
import "./pretest.css";

const steps = ["제품 정보 입력", "설문 대상 확인", "Twin 설문 결과", "개선 · 재검증"];

export function testPath(step: number, id?: string | null) {
  return id ? `/test/${step}?id=${encodeURIComponent(id)}` : `/test/${step}`;
}

type FrameProps = {
  step: 1 | 2 | 3 | 4;
  title: string;
  subtitle?: string;
  description?: string;
  children: ReactNode;
};

export function PretestFrame({ step, title, subtitle, description, children }: FrameProps) {
  const locale = useLocale();
  const team = useTeam();
  const logout = useLogoutConfirm(useSignOut());
  useEffect(() => {
    document.title = `Ditto · CMO · ${ui(steps[step - 1])}`;
  }, [step, locale]);
  useEffect(() => { window.scrollTo(0, 0); }, [step]);
  useEffect(() => {
    // Other design pages use a fixed 1920 px viewport.
    const meta = document.querySelector<HTMLMetaElement>('meta[name="viewport"]');
    if (!meta) return;
    const original = meta.content;
    meta.content = "width=device-width, initial-scale=1";
    return () => { meta.content = original; };
  }, []);

  return <div className="pt-page">
    <header className="pt-header">
      <div className="pt-header-inner">
        <div className="pt-brand">
          <Link to="/" aria-label="Ditto 홈">
            <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
              <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" fill="#FFD92E" stroke="#14194D" strokeWidth="2" strokeLinejoin="round"/>
            </svg>Ditto
          </Link>
          <span>CMO 화면</span>
        </div>
        <nav aria-label="CMO 메뉴">
          <Link to="/">글로벌 성분 트렌드</Link>
          <Link to="/test/1" aria-current="true">신제품 AI 사전 테스트</Link>
          <Link to="/launch">테스트 이력</Link>
        </nav>
        <button type="button" className="pt-account" onClick={logout.open}>{team || ui("계정")} · 로그아웃</button>
      </div>
    </header>
    <main className="pt-main">
      <ol className="pt-steps" aria-label="사전 테스트 진행 단계">
        {steps.map((name, i) => <li key={name} data-done={i + 1 < step} aria-current={i + 1 === step ? "step" : undefined}>
          <span>STEP {i + 1}</span> {ui(name)}
        </li>)}
      </ol>
      <div className="pt-intro">
        {subtitle && <p className="pt-kicker">{subtitle}</p>}
        <h1>{title}</h1>
        {description && <p className="pt-desc">{description}</p>}
      </div>
      {children}
    </main>
    {logout.modal}
  </div>;
}
