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
// 연결 코드(useWire, useWireWhen, useWireGate)가 DOM 글자를 서버 값으로 바꾸는 화면. 언어를 바꾸면 화면을 다시 만들어 연결 코드를 다시 돌린다.
// 빠지면 언어를 바꿀 때 디자인의 예시 글자가 다시 보인다. web/shared/wired-pages.test.mjs(npm run test:i18n)가 App.tsx 와 대조한다
const wiredPages = ["/", "/trends", "/ideas", "/test/1", "/test/2", "/test/3", "/test/4"];

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter basename="/admin">
        <LocalizedApp App={App} wiredPages={wiredPages} />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
