import { Link } from "react-router";
import { t, useLocale } from "@shared/i18n";
import { useLogoutConfirm } from "@shared/ditto/LogoutConfirm";
import { useSignOut } from "../auth";
import DittoNavigation from "./DittoNavigation";
import { useName } from "./me";
import "./ditto-header.css";

export default function DittoHeader() {
  useLocale();
  const name = useName();
  const logout = useLogoutConfirm(useSignOut());

  return (
    <header className="ditto-header">
      <div className="ditto-header-inner">
        <div className="ditto-header-start">
          <Link to="/twin" className="ditto-header-brand">
            <svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true">
              <path d="M13 1l3 8.5 9 3.5-9 3.5-3 8.5-3-8.5-9-3.5 9-3.5z" strokeWidth="2" strokeLinejoin="round" />
            </svg>
            Ditto
          </Link>
          <DittoNavigation />
        </div>
        <button type="button" className="ditto-header-account" aria-haspopup="dialog" onClick={logout.open}>
          <span aria-hidden="true" />
          <span translate="no">{t(`${name}의 Twin`, `${name}’s Twin`)}</span>
        </button>
      </div>
      {logout.modal}
    </header>
  );
}
