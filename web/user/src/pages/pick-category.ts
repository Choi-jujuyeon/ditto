import type { components } from "../api-types";

type Category = components["schemas"]["RecommendationRequest"]["category"];

// 긴 이름을 먼저 매칭해 '아이크림'과 '선크림'이 일반 '크림'에도 잡히지 않게 한다.
const names: Record<Category, string[]> = {
  SUNSCREEN: ["선크림", "썬크림", "선스틱", "선블록", "자외선차단제", "sunscreen", "sunblock"],
  MOISTURIZER: ["수분크림", "보습크림", "보습제", "크림", "로션", "moisturizer", "moisturiser", "cream", "lotion"],
  TREATMENT: ["트리트먼트", "treatment"],
  EYE_CARE: ["아이케어", "아이크림", "눈가크림", "eye cream", "eye care"],
  MASK: ["마스크팩", "마스크", "팩", "sheet mask", "face mask", "mask"],
  SERUM: ["세럼", "앰플", "에센스", "serum", "ampoule", "essence"],
  TONER: ["토너", "스킨", "toner"],
  CLEANSER: ["클렌저", "클렌징", "폼클렌징", "세안제", "cleanser"],
  SET: ["세트", "기획세트", "set"],
};

const byName = new Map<string, Category>();
for (const category of Object.keys(names) as Category[]) {
  for (const name of names[category]) byName.set(name, category);
}
const tokens = [...byName.keys()].sort((a, b) => b.length - a.length).map(name => {
  if (name === "스킨") return "스킨(?!\\s*(?:케어|타입|톤))";
  if (/^[a-z]/.test(name)) return `\\b${name}\\b`;
  return name.split("").join("\\s*");
});
const productNames = new RegExp(tokens.join("|"), "gi");

/** 추천 대상이 하나일 때만 자동으로 제품 종류를 정한다. */
export function categoryFromQuestion(question: string): Category | undefined {
  const categories = new Set<Category>();
  for (const match of question.matchAll(productNames)) {
    const after = question.slice(match.index! + match[0].length);
    // '보습제 위에 쓸 선크림', '토너 말고 세럼'에서 앞 제품은 추천 대상이 아니다.
    if (/^\s*(?:[을를은는]\s*)?(?:위에|말고|대신|제외|바른\s*(?:후|뒤))/.test(after)) continue;
    const name = match[0].toLowerCase();
    const category = byName.get(name) ?? byName.get(name.replace(/\s/g, ""));
    if (category) categories.add(category);
  }
  if (categories.size === 1) return categories.values().next().value;
}
