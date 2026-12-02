// 두 앱이 같이 쓰는 API 호출 함수. 오류 형식은 docs/04 1절.
import { getLocale, t } from "./i18n";
export const API_BASE = "/api/v1";

export type ApiErrorBody = {
  error: { code: string; message: string; details?: unknown };
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details ?? {};
  }

  /** 401 이면 호출한 쪽이 로그인 화면으로 보낸다. */
  get isUnauthenticated(): boolean {
    return this.status === 401;
  }
}

export type RequestOptions = {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

function isErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== "object" || value === null) return false;
  const err = (value as { error?: unknown }).error;
  return (
    typeof err === "object" &&
    err !== null &&
    typeof (err as { code?: unknown }).code === "string" &&
    typeof (err as { message?: unknown }).message === "string"
  );
}

/**
 * 토큰 저장 키(예: tt_user_token, tt_admin_token)를 받아
 * sessionStorage 의 토큰을 Authorization 헤더로 붙이는 호출 함수를 만든다.
 * 실패하면 ApiError 를 던진다. 401 은 err.isUnauthenticated 로 알 수 있다.
 */
export function createApi(tokenKey: string, onSessionExpired?: () => void) {
  const getToken = () => sessionStorage.getItem(tokenKey);
  const setToken = (token: string) => sessionStorage.setItem(tokenKey, token);
  const clearToken = () => sessionStorage.removeItem(tokenKey);

  async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers: Record<string, string> = {
      Accept: "application/json", "Accept-Language": getLocale(), ...options.headers,
    };
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    let body: string | undefined;
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.body);
    }

    const res = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? (body !== undefined ? "POST" : "GET"),
      headers,
      body,
      signal: options.signal,
    });

    const text = await res.text();
    let data: unknown = undefined;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = undefined;
      }
    }

    if (!res.ok) {
      if (res.status === 401 && token && getToken() === token && !path.startsWith("/auth/")) onSessionExpired?.();
      if (isErrorBody(data)) {
        throw new ApiError(res.status, data.error.code, data.error.message, data.error.details);
      }
      const code = res.status === 401 ? "UNAUTHENTICATED" : "INTERNAL";
      throw new ApiError(res.status, code, res.statusText || t("요청을 처리하지 못했어요", "We couldn’t complete your request."));
    }
    return data as T;
  }

  return { request, getToken, setToken, clearToken };
}
