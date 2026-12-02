import { ui, t } from "@shared/i18n";
// 디자인 화면 위쪽에 보이는 팀 이름. 디자인의 샘플 이름(글로우리 마케팅팀) 자리에 넣는다.
import { useAdminMe } from "../auth";

export function useTeam(): string {
  const me = useAdminMe().data;
  if (!me) return "";
  // 로그인 직후에는 brand 가 아직 없다 (/admin/me 에만 있다)
  if (!("brand" in me) || !me.brand) return me.displayName;
  const brand = me.brand === "가상 브랜드 가" ? ui("가상 브랜드 가") : me.brand;
  return t(`${brand} 마케팅팀`, `${brand} marketing team`);
}
