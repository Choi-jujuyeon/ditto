import { ui } from "@shared/i18n";
// 디자인 화면 위쪽에 보이는 내 이름. 디자인의 샘플 이름(민지) 자리에 넣는다.
import { useMe } from "../auth";

export function useName(): string {
  const me = useMe().data;
  return me?.isDemo ? ui(me.displayName) : me?.displayName ?? "";
}
