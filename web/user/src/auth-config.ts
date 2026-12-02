// 로그인 화면이 무엇을 보여 줄지 (docs/04 2절 GET /auth/config). 인증 없이 부른다.
import { useQuery } from "@tanstack/react-query";
import { api } from "./api";
import type { components } from "./api-types";

export type AuthConfig = components["schemas"]["AuthConfig"];

export function useAuthConfig() {
  return useQuery({
    queryKey: ["auth-config"],
    queryFn: () => api.request<AuthConfig>("/auth/config"),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });
}
