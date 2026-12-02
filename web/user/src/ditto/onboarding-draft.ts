import type { Prod } from "./data";

type Item = Prod & { reactions?: string[] };
export type Onb = { owner: string | null; good: Item[]; bad: Item[]; skin?: string; concerns?: string[] };

const key = "ditto.onb";
let owner: string | null = null;
export const clearOnb = () => sessionStorage.removeItem(key);

export function bindDraftOwner(id: string | null) {
  owner = id;
  const stored = sessionStorage.getItem(key);
  if (stored === null) return;
  try {
    if (id && JSON.parse(stored)?.owner === id) return;
  } catch { /* Discard malformed or unowned legacy drafts. */ }
  clearOnb();
}

export function getOnb(): Onb {
  try {
    const draft = JSON.parse(sessionStorage.getItem(key) ?? "null");
    if (owner && draft?.owner === owner && Array.isArray(draft.good) && Array.isArray(draft.bad)) return draft;
  } catch { /* Start with a fresh draft. */ }
  return { owner, good: [], bad: [] };
}

export function setOnb(draft: Onb) {
  if (owner && owner === draft.owner) sessionStorage.setItem(key, JSON.stringify(draft));
}
