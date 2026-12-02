import { ui as phrase, useLocale } from "@shared/i18n";
// "Google로 계속하기" 버튼 (docs/02 6절, docs/07 2-1절).
// 구글의 스크립트는 로그인 화면이 이 버튼을 그릴 때만 불러온다. 외부 스크립트는 이것 하나뿐이다.
// 스크립트를 불러오지 못하면 아무것도 그리지 않는다(이메일 로그인만 남는다).
// 구글이 준 ID 토큰(credential)은 서버로 보내기만 하고 저장하지 않는다.
import { useEffect, useRef, useState } from "react";

const GSI_SRC = "https://accounts.google.com/gsi/client";
const LOAD_TIMEOUT_MS = 10_000;

type CredentialResponse = { credential?: string };
type GoogleAccountsId = {
  initialize(options: { client_id: string; callback: (res: CredentialResponse) => void }): void;
  renderButton(parent: HTMLElement, options: Record<string, string | number>): void;
};

declare global {
  interface Window {
    google?: { accounts?: { id?: GoogleAccountsId } };
  }
}

let loading: Promise<GoogleAccountsId> | null = null;

function loadGsi(): Promise<GoogleAccountsId> {
  const ready = window.google?.accounts?.id;
  if (ready) return Promise.resolve(ready);
  if (loading) return loading;
  loading = new Promise<GoogleAccountsId>((resolve, reject) => {
    const script = document.createElement("script");
    const timer = window.setTimeout(() => fail(), LOAD_TIMEOUT_MS);
    function fail() {
      window.clearTimeout(timer);
      script.remove();
      loading = null; // 다음에 로그인 화면을 열면 다시 시도한다
      reject(new Error(phrase("구글 스크립트를 불러오지 못했어요")));
    }
    script.src = GSI_SRC;
    script.async = true;
    script.onload = () => {
      window.clearTimeout(timer);
      const id = window.google?.accounts?.id;
      if (id) resolve(id);
      else fail();
    };
    script.onerror = fail;
    document.head.appendChild(script);
  });
  return loading;
}

type Props = { clientId: string; onCredential: (credential: string) => void };

export default function GoogleButton({ clientId, onCredential }: Props) {
  const locale = useLocale();
  const box = useRef<HTMLDivElement>(null);
  const latest = useRef(onCredential);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    latest.current = onCredential;
  }, [onCredential]);

  useEffect(() => {
    let alive = true;
    // GIS needs a referrer from the localhost HTTP login page. The built SPA and Vite share this component.
    const localLogin = location.origin.startsWith("http://") && location.hostname === "localhost"
      && location.pathname === "/login" && !location.search;
    const referrer = localLogin ? document.createElement("meta") : null;
    const previousPolicy = document.querySelector<HTMLMetaElement>('meta[name="referrer"]')?.content
      || "strict-origin-when-cross-origin";
    if (referrer) {
      referrer.name = "referrer";
      referrer.content = "no-referrer-when-downgrade";
      document.head.appendChild(referrer);
    }
    loadGsi()
      .then((gsi) => {
        if (!alive || !box.current) return;
        gsi.initialize({
          client_id: clientId,
          callback: (res) => {
            if (res.credential) latest.current(res.credential);
          },
        });
        box.current.replaceChildren();
        gsi.renderButton(box.current, { type: "standard", text: "continue_with", locale });
      })
      .catch(() => {
        if (alive) setFailed(true);
      });
    return () => {
      alive = false;
      if (referrer) {
        referrer.content = previousPolicy;
        referrer.remove();
      }
    };
  }, [clientId, locale]);

  if (failed) return null;
  return <div ref={box} />;
}
