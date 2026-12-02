import { NavLink, Navigate, Outlet, Route, Routes } from "react-router";
import { RequireAuth, useAdminMe, useSignOut } from "./auth";
import Dashboard from "./pages/Dashboard";
import ExperimentDetail from "./pages/ExperimentDetail";
import Experiments from "./pages/Experiments";
import Lab from "./pages/Lab";
import LaunchTestDetail from "./pages/LaunchTestDetail";
import LaunchTests from "./pages/LaunchTests";
import Market from "./pages/Market";
import MissionDetail from "./pages/MissionDetail";
import PanelPage from "./pages/Panel";
import Quality from "./pages/Quality";
import Ideas from "./ditto/Ideas";
import Login from "./ditto/Login";
import TestStep1 from "./ditto/TestStep1";
import TestStep2 from "./ditto/TestStep2";
import TestStep3 from "./ditto/TestStep3";
import TestStep4 from "./ditto/TestStep4";
import Trends from "./ditto/Trends";

// 디자인(Ditto)에 없는 화면은 예전 틀 그대로 주소로만 남긴다. 왼쪽 메뉴는 그 화면들끼리 오갈 때 쓴다.
const menu = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/launch", label: "Launch Test" },
  { to: "/lab", label: "AI Beauty Lab" },
  { to: "/market", label: "Market Radar" },
  { to: "/panel", label: "Consumer Panel" },
  { to: "/experiments", label: "Experiments" },
  { to: "/quality", label: "Quality" },
];

function Account() {
  const me = useAdminMe();
  const signOut = useSignOut();
  return (
    <p>
      {me.data?.displayName}
      <button type="button" onClick={signOut}>
        로그아웃
      </button>
    </p>
  );
}

// 화면 위쪽의 브랜드 이름 (docs/08 1절)
function Brand() {
  const me = useAdminMe();
  const brand = me.data && "brand" in me.data ? me.data.brand : null;
  return brand ? <p>우리 브랜드: {brand}</p> : null;
}

// 로그인하지 않으면 RequireAuth 가 /admin/login 으로 보낸다
function Layout() {
  return (
    <RequireAuth>
      <div className="app">
        <nav aria-label="메뉴">
          <ul>
            {menu.map((m) => (
              <li key={m.to}>
                <NavLink to={m.to}>
                  {m.label}
                </NavLink>
              </li>
            ))}
          </ul>
          <Account />
        </nav>
        <main>
          <Brand />
          <Outlet />
        </main>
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

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Signed />}>
        <Route index element={<Trends />} />
        <Route path="ideas" element={<Ideas />} />
        <Route path="test/1" element={<TestStep1 />} />
        <Route path="test/2" element={<TestStep2 />} />
        <Route path="test/3" element={<TestStep3 />} />
        <Route path="test/4" element={<TestStep4 />} />
      </Route>
      <Route element={<Layout />}>
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="launch" element={<LaunchTests />} />
        <Route path="launch/:id" element={<LaunchTestDetail />} />
        <Route path="lab" element={<Lab />} />
        <Route path="lab/:missionId" element={<MissionDetail />} />
        <Route path="market" element={<Market />} />
        <Route path="panel" element={<PanelPage />} />
        <Route path="experiments" element={<Experiments />} />
        <Route path="experiments/:id" element={<ExperimentDetail />} />
        <Route path="quality" element={<Quality />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
