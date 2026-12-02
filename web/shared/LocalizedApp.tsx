import type { ComponentType } from "react";
import { useLocation } from "react-router";
import { LanguageSwitch, useLocale } from "./i18n";

export function LocalizedApp({ App, wiredPages }: { App: ComponentType; wiredPages: readonly string[] }) {
  const { pathname } = useLocation();
  const language = useLocale();
  // The original design scripts write their own DOM. Rebuild those screens to
  // rebind their event handlers and draw all generated labels in the new language.
  return <><LanguageSwitch /><App key={wiredPages.includes(pathname) ? language : "react"} /></>;
}
