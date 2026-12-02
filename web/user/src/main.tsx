import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "./App";
import { registerMessages } from "@shared/i18n";
import { LocalizedApp } from "@shared/LocalizedApp";
import messages from "./messages.en.json";
import "./index.css";

const queryClient = new QueryClient();
registerMessages(messages);
// 연결 코드(useWire, useWireWhen, useWireGate)가 DOM 글자를 바꾸는 화면. 언어를 바꾸면 화면을 다시 만들어 연결 코드를 다시 돌린다.
// web/shared/wired-pages.test.mjs(npm run test:i18n)가 App.tsx 와 대조한다
const wiredPages = [
  "/twin", "/try", "/try/layer", "/try/compare", "/report",
  "/onboarding/good", "/onboarding/bad", "/onboarding/analyzing", "/onboarding/skin", "/onboarding/done",
];

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <LocalizedApp App={App} wiredPages={wiredPages} />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
