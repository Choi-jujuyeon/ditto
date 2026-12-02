import { useSyncExternalStore } from "react";
import "./language.css";

export type Locale = "ko" | "en";
const preferenceKey = "ditto.locale";
const listeners = new Set<() => void>();

function preferredLocale(): Locale {
  try {
    const saved = localStorage.getItem(preferenceKey);
    if (saved === "en" || saved === "ko") return saved;
  } catch { /* Storage can be unavailable in private browsing. */ }
  const preferred = navigator.languages?.length ? navigator.languages : [navigator.language];
  for (const tag of preferred) {
    const language = tag?.toLowerCase().split("-")[0];
    if (language === "en" || language === "ko") return language;
  }
  return "ko";
}

let locale = preferredLocale();
document.documentElement.lang = locale;
let messages: Readonly<Record<string, string>> = {};
const originals = new Map<string, string>();
export function registerMessages(catalog: Readonly<Record<string, string>>) {
  messages = catalog;
  originals.clear();
  for (const [key, translation] of Object.entries(catalog)) {
    if (!originals.has(translation)) originals.set(translation, key);
  }
}

export const getLocale = () => locale;
export const t = (ko: string, en: string) => locale === "en" ? en : ko;
/** Only pass application-owned UI copy. Quotes, names and user input keep their original text. */
export function ui(text: string): string {
  if (locale === "ko" || !text) return text;
  const key = text.trim().replace(/\s+/g, " ");
  const translation = Object.hasOwn(messages, key) ? messages[key] : undefined;
  return translation === undefined ? text : text.replace(text.trim(), () => translation);
}
export const koKey = (label: string) => originals.get(label.trim()) ?? label.trim();

function notify(next: Locale) {
  if (next === locale) return;
  locale = next;
  document.documentElement.lang = next;
  for (const update of listeners) update();
}
export function setLocale(next: Locale) {
  try { localStorage.setItem(preferenceKey, next); } catch { /* Keep the in-memory choice. */ }
  notify(next);
}
window.addEventListener("storage", event => {
  if (event.key === preferenceKey || event.key === null) notify(preferredLocale());
});
function subscribe(update: () => void) {
  listeners.add(update);
  return () => { listeners.delete(update); };
}
export const useLocale = () => useSyncExternalStore(subscribe, getLocale);

export function LanguageSwitch() {
  const current = useLocale();
  return <div className="ditto-language-bar">
    <div className="ditto-language-switch" role="group" aria-label={t("표시 언어", "Display language")}>
      <button type="button" lang="ko" aria-pressed={current === "ko"} onClick={() => setLocale("ko")}>한국어</button>
      <button type="button" lang="en" aria-pressed={current === "en"} onClick={() => setLocale("en")}>English</button>
    </div>
  </div>;
}
