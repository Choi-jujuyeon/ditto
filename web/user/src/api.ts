import { createApi } from "@shared/api";
import { bindDraftOwner } from "./ditto/onboarding-draft";

export const TOKEN_KEY = "tt_user_token";
const SESSION_EXPIRED = "ditto-user-session-expired";
export const api = createApi(TOKEN_KEY, () => {
  api.clearToken();
  bindDraftOwner(null);
  window.dispatchEvent(new Event(SESSION_EXPIRED));
});
export function subscribeSessionExpiry(listener: () => void) {
  window.addEventListener(SESSION_EXPIRED, listener);
  return () => window.removeEventListener(SESSION_EXPIRED, listener);
}
if (!api.getToken()) bindDraftOwner(null);
