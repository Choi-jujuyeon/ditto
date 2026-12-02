// 관리자 로그인 상태. 토큰은 sessionStorage(tt_admin_token)에 둔다 (docs/02 6절).
import type { ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate, useLocation, useNavigate } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "./api";
import type { components } from "./api-types";

export type AdminBrief = components["schemas"]["AdminBrief"];
export type AdminMe = components["schemas"]["AdminMe"];
export type AdminAuthResponse = components["schemas"]["AdminAuthResponse"];

export const ME_KEY = ["admin-me"] as const;

let sessionVersion = 0;
export function adminSessionVersion() { return sessionVersion; }

function changeAdminSession(token?: string) {
  sessionVersion += 1;
  sessionStorage.removeItem("ditto.launch");
  if (token) api.setToken(token);
  else api.clearToken();
}

export function useAdminMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: () => api.request<AdminMe>("/admin/me"),
    enabled: api.getToken() !== null,
    retry: false,
  });
}

export function useSignIn() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  return (res: AdminAuthResponse) => {
    changeAdminSession(res.token);
    queryClient.clear();
    queryClient.setQueryData(ME_KEY, res.admin);
    queryClient.invalidateQueries({ queryKey: ME_KEY }); // brand 는 /admin/me 에만 있다
    const from = (location.state as { from?: string } | null)?.from;
    navigate(from ?? "/", { replace: true });
  };
}

export function useSignOut() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return () => {
    changeAdminSession();
    queryClient.clear();
    navigate("/login", { replace: true });
  };
}

/** 로그인하지 않았거나 토큰이 만료되면 /admin/login 으로 보낸다. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const location = useLocation();
  const me = useAdminMe();
  const toLogin = <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;

  if (api.getToken() === null) return toLogin;
  if (me.isPending) return <p>불러오는 중이에요.</p>;
  if (me.isError) {
    if (me.error instanceof ApiError && (me.error.status === 401 || me.error.status === 403)) {
      changeAdminSession();
      return toLogin;
    }
    return (
      <div role="alert">
        <p>관리자 정보를 불러오지 못했어요.</p>
        <button type="button" onClick={() => me.refetch()}>
          다시 시도
        </button>
      </div>
    );
  }
  return <>{children}</>;
}
