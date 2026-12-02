// 로그인 상태. 토큰은 sessionStorage(tt_user_token)에 둔다 (docs/02 6절).
import { useSyncExternalStore, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate, useLocation, useNavigate } from "react-router";
import { ApiError } from "@shared/api";
import { api, subscribeSessionExpiry } from "./api";
import { bindDraftOwner } from "./ditto/onboarding-draft";
import type { components } from "./api-types";

export type Me = components["schemas"]["Me"];
export type AuthResponse = components["schemas"]["AuthResponse"];

export const ME_KEY = ["me"] as const;

export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async () => {
      const session = api.getToken();
      const me = await api.request<Me>("/me");
      if (session && session === api.getToken()) bindDraftOwner(me.id);
      return me;
    },
    enabled: api.getToken() !== null,
    retry: false,
  });
}

/** 로그인 응답의 토큰을 저장하고, Twin이 없으면 온보딩(/onboarding), 있으면 원래 가려던 곳이나 내 Twin 으로 보낸다. */
export function useSignIn() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  return (res: AuthResponse) => {
    api.setToken(res.token);
    bindDraftOwner(res.user.id);
    queryClient.clear();
    queryClient.setQueryData(ME_KEY, res.user);
    const from = (location.state as { from?: string } | null)?.from;
    navigate(res.user.twinStatus === null ? "/onboarding" : from ?? "/twin", { replace: true });
  };
}

export function useSignOut() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return () => {
    api.clearToken();
    bindDraftOwner(null);
    queryClient.clear();
    navigate("/login", { replace: true });
  };
}

/** 로그인하지 않았거나 토큰이 만료되면 로그인 화면으로 보낸다. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const location = useLocation();
  const me = useMe();
  const session = useSyncExternalStore(subscribeSessionExpiry, api.getToken);
  const toLogin = <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;

  if (session === null) return toLogin;
  if (me.isPending) return <p>불러오는 중이에요.</p>;
  if (me.isError) {
    if (me.error instanceof ApiError && (me.error.status === 401 || me.error.status === 403)) {
      api.clearToken();
      bindDraftOwner(null);
      return toLogin;
    }
    return (
      <div role="alert">
        <p>내 정보를 불러오지 못했어요.</p>
        <button type="button" onClick={() => me.refetch()}>
          다시 시도
        </button>
      </div>
    );
  }
  return <>{children}</>;
}
