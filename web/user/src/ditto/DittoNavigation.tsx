import { NavLink } from "react-router";
import { ui as phrase } from "@shared/i18n";
import "./ditto-navigation.css";

const destinations = [
  { to: "/twin", label: "내 Twin" },
  { to: "/pick", label: "추천" },
  { to: "/try", label: "발라 보기" },
  { to: "/report", label: "리포트" },
  { to: "/ingredients", label: "성분 분석" },
];

export default function DittoNavigation() {
  return (
    <nav aria-label={phrase("주 메뉴")} className="ditto-nav">
      {destinations.map(({ to, label }) => <NavLink key={to} to={to}>{phrase(label)}</NavLink>)}
    </nav>
  );
}
