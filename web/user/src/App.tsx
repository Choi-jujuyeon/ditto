import { ui as phrase } from "@shared/i18n";
import { Link, NavLink, Navigate, Outlet, Route, Routes } from "react-router";
import { RequireAuth } from "./auth";
import Home from "./pages/Home";
import Offers from "./pages/Offers";
import Settings from "./pages/Settings";
import MyTwin from "./pages/MyTwin";
import Pick from "./pages/Pick";
import Routine from "./pages/Routine";
import TwinStart from "./pages/TwinStart";
import TwinTest, { TestResultPage } from "./pages/TwinTest";
import Chat from "./pages/Chat";
import Reviews, { ProductPage } from "./pages/Reviews";
import Validation from "./pages/Validation";
import { api } from "./api";
import Ingredients from "./ditto/Ingredients";
import Login from "./ditto/Login";
import Onboarding from "./ditto/Onboarding";
import OnboardingAnalyzing from "./ditto/OnboardingAnalyzing";
import OnboardingBad from "./ditto/OnboardingBad";
import OnboardingConcern from "./ditto/OnboardingConcern";
import OnboardingDone from "./ditto/OnboardingDone";
import OnboardingGood from "./ditto/OnboardingGood";
import OnboardingSkin from "./ditto/OnboardingSkin";
import Report from "./ditto/Report";
import Signup from "./ditto/Signup";
import Splash from "./ditto/Splash";
import Try from "./ditto/Try";
import TryCompare from "./ditto/TryCompare";
import TryLayer from "./ditto/TryLayer";
import Twin from "./ditto/Twin";

// 디자인(Ditto)에 없는 화면은 예전 틀 그대로 주소로만 남긴다. 아래 탭은 그 화면들끼리 오갈 때 쓴다.
const tabs = [
  { to: "/home", label: "홈" },
  { to: "/pick", label: "추천" },
  { to: "/chat", label: "대화" },
  { to: "/twin/criteria", label: "Twin 기준" },
];

// 로그인하지 않으면 RequireAuth 가 /login 으로 보낸다
function Layout() {
  return (
    <RequireAuth>
      <div className="app">
        <header>
          <Link to="/settings">설정</Link>
        </header>
        <main>
          <Outlet />
        </main>
        <nav aria-label="아래 탭">
          {tabs.map((t) => (
            <NavLink key={t.to} to={t.to}>
              {phrase(t.label)}
            </NavLink>
          ))}
        </nav>
      </div>
    </RequireAuth>
  );
}

// 디자인 화면은 화면마다 제 틀을 갖고 있어서 로그인 확인만 한다
function Signed() {
  return (
    <RequireAuth>
      <Outlet />
    </RequireAuth>
  );
}

// 첫 주소: 로그인했으면 내 Twin, 아니면 시작 화면
function Start() {
  return <Navigate to={api.getToken() === null ? "/welcome" : "/twin"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route index element={<Start />} />
      <Route path="/welcome" element={<Splash />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route element={<Signed />}>
        <Route path="onboarding" element={<Onboarding />} />
        <Route path="onboarding/good" element={<OnboardingGood />} />
        <Route path="onboarding/bad" element={<OnboardingBad />} />
        <Route path="onboarding/analyzing" element={<OnboardingAnalyzing />} />
        <Route path="onboarding/skin" element={<OnboardingSkin />} />
        <Route path="onboarding/concern" element={<OnboardingConcern />} />
        <Route path="onboarding/done" element={<OnboardingDone />} />
        <Route path="twin" element={<Twin />} />
        <Route path="pick" element={<Pick />} />
        <Route path="report" element={<Report />} />
        <Route path="try" element={<Try />} />
        <Route path="try/layer" element={<TryLayer />} />
        <Route path="try/compare" element={<TryCompare />} />
        <Route path="ingredients" element={<Ingredients />} />
      </Route>
      <Route element={<Layout />}>
        <Route path="home" element={<Home />} />
        <Route path="twin/start" element={<TwinStart />} />
        <Route path="twin/criteria" element={<MyTwin />} />
        <Route path="twin/validation" element={<Validation />} />
        <Route path="routine" element={<Routine />} />
        <Route path="reviews" element={<Reviews />} />
        <Route path="products/:id" element={<ProductPage />} />
        <Route path="test" element={<TwinTest />} />
        <Route path="test/:id" element={<TestResultPage />} />
        <Route path="chat" element={<Chat />} />
        <Route path="offers" element={<Offers />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
