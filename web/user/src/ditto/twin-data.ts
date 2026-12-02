import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 서버의 Twin 기준과 제품을 디자인 화면에 쓰는 말과 그림으로 바꾼다.
import type { components } from "../api-types";

type S = components["schemas"];

// 낱말은 서버(app/services/twin.py)의 표와 맞춘다
const SKIN_WORDS: Record<string, string> = { dry: "건성", oily: "지성", combination: "복합성", normal: "중성", sensitive: "민감성" };
const INGREDIENT_WORDS: Record<string, string> = { fragrance: "향료", alcohol: "알코올" };

const texts = (value: unknown): string[] =>
  (Array.isArray(value) ? value : [value]).filter((v) => v !== null && v !== undefined && v !== "").map(String);
const ingredient = (name: string) => INGREDIENT_WORDS[name.toLowerCase()] ?? name;

/** avoids 는 "꼭 피함" 자리에 쓰는 글자, avoidNames 는 같은 순서의 성분 이름(제품 성분과 견줄 때 쓴다) */
export type TwinView = { skinText: string; concerns: string[]; prefers: string[]; avoids: string[]; avoidNames: string[]; pending: number };

/** 사용자가 확인했거나 반드시 피한다고 한 기피 기준. 그 밖의 것은 확인하지 않은 추정이다 */
export const sureAvoid = (c: S["Criterion"]) => c.confirmed === true || c.required === true;

/** 내 Twin 카드에 보일 값. Twin 을 아직 못 불러왔으면 빈 값이다. */
export function twinView(twin: S["Twin"] | undefined): TwinView {
  const criteria = twin?.criteria ?? [];
  const of = (key: S["Criterion"]["key"]) => criteria.filter((c) => c.key === key).flatMap((c) => texts(c.value));
  const skin = of("skin_type").map((v) => phrase(SKIN_WORDS[v] ?? v));
  if (of("sensitivity").includes("high")) skin.push(phrase("예민함"));
  // 확인하지 않은 추정 기피 기준은 "꼭 피함"으로 단정하지 않고 이름 뒤에 (확인 필요)를 붙인다
  const avoid = criteria
    .filter((c) => c.key === "avoid_ingredient")
    .flatMap((c) => texts(c.value).map((v) => ({ name: ingredient(v), label: sureAvoid(c) ? phrase(ingredient(v)) : (activeLocale() === "en" ? `${phrase(ingredient(v))} (needs review)` : `${ingredient(v)} (확인 필요)`) })));
  return {
    skinText: skin.join(" · ") || (twin ? phrase("아직 몰라요") : ""),
    concerns: of("skin_concern").map(phrase),
    prefers: of("prefer_ingredient").map(ingredient).map(phrase),
    avoids: avoid.map((a) => a.label),
    avoidNames: avoid.map((a) => a.name),
    pending: criteria.filter((c) => c.origin === "AI_INFERRED" && !c.confirmed).length,
  };
}

// 서버에 제품 사진이 없어서 화장품 그림을 카테고리별로 쓴다. width 는 높이 44 일 때의 너비다.
// 그림은 팀이 준 시트에서 잘라 배경을 지운 것이다(web/shared/ditto/img).
const CREAM = { id: "47c7fde7df7a3320a717a4f73a00d72f", width: 38 };
const CUSHION = { id: "dabb731a2d79e690682a1159d3476695", width: 39 };
const TONER = { id: "f30a849aa505621d6481bcd869e54776", width: 20 };
const SERUM = { id: "7a273c2402ad1193d9201275355a5220", width: 20 };
const SUNSCREEN = { id: "sunscreen", width: 20 };
const CLEANSER = { id: "cleanser", width: 18 };
const MASK = { id: "mask", width: 45 };
const TREATMENT = { id: "toner-purple", width: 17 };
const IMAGES: Partial<Record<S["ProductBrief"]["category"], { id: string; width: number }>> = {
  MOISTURIZER: CREAM,
  EYE_CARE: CREAM,
  MASK,
  SUNSCREEN,
  SET: CUSHION,
  TONER,
  CLEANSER,
  SERUM,
  TREATMENT,
};

export function productImage(category: S["ProductBrief"]["category"]) {
  return IMAGES[category] ?? CREAM;
}
