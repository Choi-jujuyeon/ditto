// app/seed/*.json 의 수량, 고정 ID, 분포, 제약을 확인한다. 하나라도 틀리면 종료 코드 1.
// 실행: node tools/seed/check-seed.mjs
// 기준: docs/03-데이터-명세서.md 3절과 5절, docs/작업지시/M1-시드-데이터.md

import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const load = (name) => JSON.parse(readFileSync(resolve(ROOT, "app", "seed", name), "utf8"));

let failed = 0;
function check(label, ok, value) {
  const v = typeof value === "string" ? value : JSON.stringify(value);
  console.log(`${ok ? "OK  " : "FAIL"} ${label}: ${v}`);
  if (!ok) failed++;
}
const eq = (label, actual, expected) => check(label, JSON.stringify(actual) === JSON.stringify(expected), actual);
const count = (arr, fn) => arr.filter(fn).length;
const sameSet = (a, b) => a.length === b.length && [...a].sort().join() === [...b].sort().join();

// ---------- 03 문서의 열과 열거형 ----------
const COLS = {
  users: ["id", "email", "password_hash", "role", "display_name", "alias", "locale", "country", "first_time_categories", "data_label", "is_demo"],
  consents: ["personalization", "marketing", "experiment"],
  twins: ["id", "status", "summary", "version"],
  twin_criteria: ["id", "key", "value", "condition", "required", "weight", "origin", "confirmed", "source_utterance", "active", "superseded_by"],
  routine_items: ["id", "product_id", "custom_name", "category", "slot", "step_order", "status", "note"],
  products: ["id", "brand", "name", "category", "price_usd", "volume_ml", "unit_cost_usd", "sample_cost_usd", "texture", "finish", "scent", "key_ingredients", "full_ingredients", "usage_note", "set_items", "source_url", "data_label"],
  reviews: ["id", "product_id", "lang", "text_original", "text_translated", "rating", "reviewer_attrs", "used_with", "source", "source_url", "collected_at", "data_label"],
  promotions: ["id", "product_id", "type", "label", "discount_pct", "price_after_usd", "min_order_usd", "gift_text", "sample_options", "experiment_id", "active", "data_label"],
  competitors: ["id", "name", "site_url", "is_own", "positioning_note", "positioning_quotes", "data_label"],
  competitor_offers: ["id", "competitor_id", "offer_type", "product_ref", "price_usd", "volume_ml", "benefit_text", "discount_usd", "discount_pct", "min_order_usd", "free_shipping_threshold_usd", "condition_text", "source_url", "source_quotes", "quotes_verified", "checked_at", "status", "data_label"],
  validation_questions: ["id", "pool", "prompt", "options", "data_label"],
};
const ACCOUNT_EXTRA = ["consents", "twin", "twin_criteria", "routine_items"];
const LABELS = ["REAL", "SAMPLE", "HYPOTHETICAL"];
const PRODUCT_CATEGORY = ["SUNSCREEN", "MOISTURIZER", "TREATMENT", "EYE_CARE", "MASK", "SERUM", "TONER", "CLEANSER", "SET"];
const PROMOTION_TYPE = ["DISCOUNT", "BUNDLE_DISCOUNT", "ONE_PLUS_ONE", "GIFT", "COLLAB_GIFT", "SAMPLE_CHOICE"];
const CRITERION_KEY = ["skin_type", "skin_concern", "sensitivity", "texture", "scent", "finish", "avoid_ingredient", "prefer_ingredient", "brand", "budget_usd", "price_sensitivity", "size_pref", "benefit_pref", "routine_style", "layering_frequency", "owned_category", "other"];
const SIGNAL_CATEGORY = ["FIT_ANXIETY", "COMBO_CONCERN", "ALREADY_OWNED", "PRICE", "MIN_ORDER_SHIPPING", "SIZE", "OTHER"];
const ROUTINE_SLOT = ["AM", "PM", "BOTH"];
const ROUTINE_STATUS = ["IN_USE", "OWNED", "STOPPED"];
const TWIN_STATUS = ["DRAFT", "VALIDATING", "CONFIRMED"];
const ORIGIN = ["USER_STATED", "AI_INFERRED", "VALIDATION", "FEEDBACK"];

function keysWithin(label, rows, allowed) {
  const bad = [];
  for (const r of rows) for (const k of Object.keys(r)) if (!allowed.includes(k)) bad.push(`${r.id ?? "?"}.${k}`);
  check(`${label}: 03 문서에 없는 열 없음`, bad.length === 0, bad.length ? bad.slice(0, 5) : "0건");
}
function labelsOk(label, rows, allowed = LABELS) {
  const bad = rows.filter((r) => !allowed.includes(r.data_label)).map((r) => r.id ?? r.alias);
  check(`${label}: 모든 행에 data_label`, bad.length === 0, bad.length ? bad.slice(0, 5) : `${rows.length}행`);
}

// 실제 브랜드와 효능 단정 표현 (후기, 상품, 프로모션 글에 쓰지 않는다)
const REAL_BRANDS = /올리브영|olive ?young|soko ?glam|ulta|amazon|아마존|sephora|세포라|innisfree|이니스프리|round ?lab|라운드랩|beauty of joseon|조선미녀|cosrx|laneige|라네즈|anua|아누아|torriden|토리든|skin1004|knours|missha|미샤|etude|에뛰드|sulwhasoo|설화수|amorepacific|아모레/i;
const EFFICACY = /트러블|여드름|효과|진정|자극|미백|주름|개선|치료|확실|breakout|acne|irritat|sooth|whiten|heal|cure|guarantee|clears? (up )?(my )?skin/i;

// =====================================================================
// 1. accounts.json
// =====================================================================
const { accounts } = load("accounts.json");
eq("accounts: 계정 수", accounts.length, 3);
eq("accounts: 고정 ID", accounts.map((a) => a.id), ["usr_consumer_a", "usr_consumer_b", "usr_admin"]);
keysWithin("accounts", accounts, [...COLS.users, ...ACCOUNT_EXTRA]);
labelsOk("accounts", accounts);
check("accounts: 이메일은 example.test", accounts.every((a) => /@example\.test$/.test(a.email)), accounts.map((a) => a.email));
check("accounts: 비밀번호 값 없음", !JSON.stringify(accounts).match(/password/i), "password 키·값 0건");
check("accounts: is_demo=true", accounts.every((a) => a.is_demo === true), accounts.map((a) => a.is_demo));
eq("accounts: role", accounts.map((a) => a.role), ["USER", "USER", "ADMIN"]);
check("accounts: alias 서로 다름", new Set(accounts.map((a) => a.alias)).size === 3, accounts.map((a) => a.alias));
check("accounts: 동의 세 가지가 모두 boolean", accounts.every((a) => sameSet(Object.keys(a.consents), COLS.consents) && Object.values(a.consents).every((v) => typeof v === "boolean")), "personalization, marketing, experiment");
keysWithin("accounts.twin", accounts.filter((a) => a.twin).map((a) => a.twin), COLS.twins);
keysWithin("accounts.twin_criteria", accounts.flatMap((a) => a.twin_criteria), COLS.twin_criteria);
keysWithin("accounts.routine_items", accounts.flatMap((a) => a.routine_items), COLS.routine_items);
check("accounts: twin_criteria 키는 CriterionKey", accounts.flatMap((a) => a.twin_criteria).every((c) => CRITERION_KEY.includes(c.key) && ORIGIN.includes(c.origin)), "ok");
check("accounts: routine_items 열거형", accounts.flatMap((a) => a.routine_items).every((r) => PRODUCT_CATEGORY.includes(r.category) && ROUTINE_SLOT.includes(r.slot) && ROUTINE_STATUS.includes(r.status)), "ok");
check("accounts: twin status", accounts.filter((a) => a.twin).every((a) => TWIN_STATUS.includes(a.twin.status)), "ok");
{
  const a = accounts[0];
  const crit = Object.fromEntries(a.twin_criteria.map((c) => [c.key, c]));
  check("소비자 A: 건성", crit.skin_type?.value === "dry", crit.skin_type?.value);
  check("소비자 A: 가벼운 제형", crit.texture?.value === "light", crit.texture?.value);
  check("소비자 A: 매일 겹쳐 바름", crit.layering_frequency?.value === "daily", crit.layering_frequency?.value);
  check("소비자 A: 기피 성분 향료(필수)", crit.avoid_ingredient?.value === "Fragrance" && crit.avoid_ingredient?.required === true, crit.avoid_ingredient);
  const rp = a.routine_items.map((r) => r.product_id);
  check("소비자 A: 루틴에 prd_moist_a, prd_treatment_a", rp.includes("prd_moist_a") && rp.includes("prd_treatment_a"), rp);
  check("소비자 A: 루틴에 선크림 없음", !a.routine_items.some((r) => r.category === "SUNSCREEN"), "0건");
  eq("소비자 A: 선크림 첫 구매", a.first_time_categories, ["SUNSCREEN"]);
  check("소비자 A: 동의 모두 켬", Object.values(a.consents).every((v) => v === true), a.consents);
  // Twin의 짐작 하나(docs/03 5절): 세트 선호, AI 추론, 확인 전
  const guess = crit.benefit_pref;
  check("소비자 A: Twin의 짐작 benefit_pref=BUNDLE_DISCOUNT (AI_INFERRED, 확인 전)", guess?.value === "BUNDLE_DISCOUNT" && guess?.origin === "AI_INFERRED" && guess?.confirmed === false && guess?.required === false, guess);
  eq("소비자 A: 기준 수", a.twin_criteria.length, 6);
  const b = accounts[1];
  const cb = Object.fromEntries(b.twin_criteria.map((c) => [c.key, c]));
  check("소비자 B: 지성, 촉촉한 제형, 겹쳐 바르지 않음", cb.skin_type?.value === "oily" && cb.texture?.value === "moist" && cb.layering_frequency?.value === "rarely", [cb.skin_type?.value, cb.texture?.value, cb.layering_frequency?.value]);
}

// =====================================================================
// 2. products.json
// =====================================================================
const { products } = load("products.json");
const P = Object.fromEntries(products.map((p) => [p.id, p]));
const hasEfficacyClaim = (text) => EFFICACY.test(text.replaceAll("A 진정 트리트먼트", ""));
const PRODUCT_IDS = ["prd_sun_a", "prd_sun_b", "prd_sun_c", "prd_sun_d", "prd_sun_e", "prd_moist_a", "prd_moist_b", "prd_treatment_a", "prd_eye_a", "prd_serum_a", "prd_set_sun_moist"];
eq("products: 상품 수", products.length, 11);
check("products: 고정 ID", sameSet(products.map((p) => p.id), PRODUCT_IDS), products.map((p) => p.id));
keysWithin("products", products, COLS.products);
labelsOk("products", products, ["SAMPLE"]);
const catCount = Object.fromEntries(PRODUCT_CATEGORY.map((c) => [c, count(products, (p) => p.category === c)]));
eq("products: 카테고리별 수", { SUNSCREEN: catCount.SUNSCREEN, MOISTURIZER: catCount.MOISTURIZER, TREATMENT: catCount.TREATMENT, EYE_CARE: catCount.EYE_CARE, SERUM: catCount.SERUM, SET: catCount.SET }, { SUNSCREEN: 5, MOISTURIZER: 2, TREATMENT: 1, EYE_CARE: 1, SERUM: 1, SET: 1 });
eq("prd_sun_a: 가격, 용량, 제형", [P.prd_sun_a.price_usd, P.prd_sun_a.volume_ml, P.prd_sun_a.texture], [18, 50, "light"]);
const hasFragrance = (p) => /\bFragrance\b|\bParfum\b/i.test(p.full_ingredients);
eq("products: 전성분에 향료가 있는 상품", products.filter(hasFragrance).map((p) => p.id).sort(), ["prd_serum_a", "prd_sun_d"]);
check("products: 향료 상품만 scent 값이 있음", products.every((p) => hasFragrance(p) === (p.scent !== "none")), products.map((p) => `${p.id}:${p.scent}`).join(" "));
eq("products: 샘플 원가가 있는 상품", products.filter((p) => p.sample_cost_usd != null).map((p) => [p.id, p.sample_cost_usd]), [["prd_moist_b", 1.5], ["prd_serum_a", 1.5]]);
eq("prd_set_sun_moist: 정가와 구성", [P.prd_set_sun_moist.price_usd, P.prd_set_sun_moist.set_items.map((i) => i.productId)], [40, ["prd_sun_a", "prd_moist_a"]]);
eq("prd_set_sun_moist: 구성품 정가 합", P.prd_sun_a.price_usd + P.prd_moist_a.price_usd, 40);
check("products: 이름이 'X 카테고리' 형식의 가상 이름", products.every((p) => /^[A-E] /.test(p.name)), products.map((p) => p.name));
check("products: 실제 브랜드 이름 없음", products.every((p) => !REAL_BRANDS.test(p.brand + p.name + (p.usage_note ?? ""))), "0건");
check("products: 금액은 숫자", products.every((p) => typeof p.price_usd === "number" && (p.unit_cost_usd == null || typeof p.unit_cost_usd === "number")), "ok");

// =====================================================================
// 3. reviews.json
// =====================================================================
const { reviews } = load("reviews.json");
keysWithin("reviews", reviews, COLS.reviews);
labelsOk("reviews", reviews, ["SAMPLE"]);
check("reviews: embedding 없음", reviews.every((r) => !("embedding" in r)), "0건");
check("reviews: ID 중복 없음", new Set(reviews.map((r) => r.id)).size === reviews.length, reviews.length);
check("reviews: 본문 중복 없음", new Set(reviews.map((r) => r.text_original)).size === reviews.length, reviews.length);
check("reviews: product_id 가 상품에 있음", reviews.every((r) => P[r.product_id]), "ok");
const SUN_IDS = PRODUCT_IDS.filter((id) => P[id].category === "SUNSCREEN");
for (const id of SUN_IDS) {
  const rs = reviews.filter((r) => r.product_id === id);
  eq(`reviews: ${id} 한국어/영어`, [count(rs, (r) => r.lang === "ko"), count(rs, (r) => r.lang === "en")], [16, 4]);
}
for (const id of PRODUCT_IDS.filter((id) => !SUN_IDS.includes(id))) {
  eq(`reviews: ${id} 건수`, count(reviews, (r) => r.product_id === id), 6);
}
eq("reviews: 전체 건수", reviews.length, 5 * 20 + 6 * 6);
const sunReviews = reviews.filter((r) => SUN_IDS.includes(r.product_id));
const sunWithUsed = count(sunReviews, (r) => r.used_with.length > 0);
check("reviews: used_with 가 있는 선크림 후기 15건 이상", sunWithUsed >= 15, sunWithUsed);
const comboCount = (sun, other) => count(reviews, (r) => r.product_id === sun && r.used_with.some((u) => u.productId === other));
const bTreatment = comboCount("prd_sun_b", "prd_treatment_a");
check("reviews: prd_sun_b + prd_treatment_a 직접 조합 후기 3건 이상", bTreatment >= 3, bTreatment);
eq("reviews: prd_sun_a + prd_treatment_a 직접 조합 후기", comboCount("prd_sun_a", "prd_treatment_a") + count(reviews, (r) => r.product_id === "prd_treatment_a" && r.used_with.some((u) => u.productId === "prd_sun_a")), 0);
check("reviews: prd_sun_a 후기 본문에 'A 진정 트리트먼트' 언급 없음", !reviews.some((r) => r.product_id === "prd_sun_a" && /A 진정 트리트먼트|A treatment/i.test(r.text_original)), "0건");
check("reviews: prd_treatment_a 후기 본문에 'A 선크림' 언급 없음", !reviews.some((r) => r.product_id === "prd_treatment_a" && /A 선크림|A sunscreen/i.test(r.text_original)), "0건");
{
  const bad = [];
  for (const r of reviews) for (const u of r.used_with) {
    if (!PRODUCT_CATEGORY.includes(u.category)) bad.push(`${r.id}: category ${u.category}`);
    if (!r.text_original.includes(u.text)) bad.push(`${r.id}: text 가 본문에 없음 (${u.text})`);
    if (u.productId && (!P[u.productId] || P[u.productId].category !== u.category)) bad.push(`${r.id}: productId ${u.productId}`);
    if (u.productId && !r.text_original.includes(P[u.productId].name) && !r.text_original.toLowerCase().includes(P[u.productId].name.replace(/^([A-E]) (.+)$/, "$1 ").toLowerCase() + ({ TREATMENT: "treatment", SUNSCREEN: "sunscreen", EYE_CARE: "eye cream", MOISTURIZER: "moisturizer" })[P[u.productId].category])) bad.push(`${r.id}: 본문에 ${P[u.productId].name} 이름 없음`);
    if (u.productId === r.product_id) bad.push(`${r.id}: 자기 자신`);
  }
  check("reviews: used_with 의 text 는 본문 그대로, productId 는 본문에 이름이 있고 카테고리가 맞음", bad.length === 0, bad.length ? bad.slice(0, 5) : "0건");
}
// 조합이 없는 쌍이 일부러 남아 있다
const comboPairs = new Set(reviews.flatMap((r) => r.used_with.filter((u) => u.productId).map((u) => `${r.product_id}+${u.productId}`)));
check("reviews: 직접 조합 후기가 없는 선크림-트리트먼트/아이크림 쌍이 있음", ["prd_sun_a+prd_treatment_a", "prd_sun_d+prd_treatment_a", "prd_sun_d+prd_eye_a"].every((k) => !comboPairs.has(k)), [...comboPairs].sort());

// reviewer_attrs 는 본문에 적힌 것만. 값마다 본문에서 근거가 되는 낱말을 찾는다.
const EVIDENCE = {
  skinType: { dry: /건성|dry/i, oily: /지성|oily/i, combination: /복합성|combination/i, normal: /중성|normal skin/i },
  texturePref: { light: /가벼운|가볍|light/i, moist: /촉촉|dewy|moistur/i, rich: /꾸덕|크림 같은|rich|thick/i },
  scentPref: { unscented: /무향|향.{0,3}없|향료|향 때문에|향 있는 거 안|fragrance|scented|unscented/i, scented: /향 있는 게 좋/ },
  sensitivity: { sensitive: /예민|민감|sensitive/i },
  concerns: { dryness: /건조|당기|당겨|dry/i, shine: /번들|유분|기름|shiny|shine/i, flaking: /각질|flaky/i, pores: /모공|pore/i },
  situations: { commute: /출근|commut|train/i, office: /사무실|회사|desk|at work|to work/i, workout: /운동|gym|run/i, outdoor: /등산|야외|놀이터|산책|beach|outdoor|hike/i },
};
const LAYER_WORD = /겹쳐|레이어|여러 단계|트리트먼트|아이크림|layer|treatment|eye cream/i;
const DAILY = /매일|every day|daily|everyday/i;
const NOT_DAILY = /거의|드물|한 가지만|하나만|겹쳐 바르지|겹치지|안 하고|주말|가끔|rarely|sometimes|no layers|never layer|only one|don.t layer/i;
{
  const bad = [];
  for (const r of reviews) {
    for (const [k, v] of Object.entries(r.reviewer_attrs)) {
      if (k === "layersDaily") {
        const ok = v === true ? DAILY.test(r.text_original) && LAYER_WORD.test(r.text_original) : NOT_DAILY.test(r.text_original);
        if (!ok) bad.push(`${r.id}.${k}=${v}`);
        continue;
      }
      const table = EVIDENCE[k];
      if (!table) { bad.push(`${r.id}: 모르는 키 ${k}`); continue; }
      for (const item of Array.isArray(v) ? v : [v]) {
        if (!table[item] || !table[item].test(r.text_original)) bad.push(`${r.id}.${k}=${item}`);
      }
    }
  }
  check("reviews: reviewer_attrs 마다 본문에 근거 낱말이 있음", bad.length === 0, bad.length ? bad.slice(0, 8) : "0건");
}
const matchA = (r) => r.reviewer_attrs.skinType === "dry" && r.reviewer_attrs.layersDaily === true;
const matchB = (r) => r.reviewer_attrs.skinType === "oily" && r.reviewer_attrs.layersDaily === false;
for (const id of SUN_IDS.slice(0, 3)) {
  const rs = reviews.filter((r) => r.product_id === id);
  check(`reviews: ${id} 에 소비자 A형(건성·매일 겹쳐 바름)과 B형(지성·겹쳐 바르지 않음) 후기가 모두 있음`, count(rs, matchA) >= 1 && count(rs, matchB) >= 1, [count(rs, matchA), count(rs, matchB)]);
}
check("reviews: 효능·피부 반응 단정 표현 없음", !reviews.some((r) => hasEfficacyClaim(r.text_original)), reviews.filter((r) => hasEfficacyClaim(r.text_original)).map((r) => r.id).join(",") || "0건");
check("reviews: 실제 브랜드 이름 없음", !reviews.some((r) => REAL_BRANDS.test(r.text_original)), reviews.filter((r) => REAL_BRANDS.test(r.text_original)).map((r) => r.id).join(",") || "0건");
{
  const lens = reviews.map((r) => r.text_original.length);
  check("reviews: 길이가 다양함(최단 30자 미만, 최장 100자 이상)", Math.min(...lens) < 30 && Math.max(...lens) >= 100, [Math.min(...lens), Math.max(...lens)]);
  const ratings = new Set(reviews.map((r) => r.rating));
  check("reviews: 평점 1~5와 빈 값이 섞임", [1, 2, 3, 4, 5, null].every((x) => ratings.has(x)), [...ratings]);
}

// =====================================================================
// 4. promotions.json
// =====================================================================
const { promotions } = load("promotions.json");
eq("promotions: 수", promotions.length, 6);
keysWithin("promotions", promotions, COLS.promotions);
labelsOk("promotions", promotions, ["SAMPLE"]);
check("promotions: type 과 product_id 가 올바름", promotions.every((p) => PROMOTION_TYPE.includes(p.type) && P[p.product_id]), promotions.map((p) => `${p.id}:${p.type}`).join(" "));
check("promotions: 30% 할인", promotions.some((p) => p.type === "DISCOUNT" && p.discount_pct === 30), "있음");
check("promotions: 캐릭터 파우치 증정", promotions.some((p) => p.type === "COLLAB_GIFT" && /캐릭터/.test(p.gift_text + p.label) && /파우치/.test(p.gift_text + p.label)), "있음");
check("promotions: 1+1", promotions.some((p) => p.type === "ONE_PLUS_ONE"), "있음");
check("promotions: 세트 15% 할인", promotions.some((p) => p.type === "BUNDLE_DISCOUNT" && p.discount_pct === 15 && P[p.product_id].category === "SET"), "있음");
{
  const bad = promotions.filter((p) => p.discount_pct != null && Math.abs(P[p.product_id].price_usd * (1 - p.discount_pct / 100) - p.price_after_usd) > 0.005);
  check("promotions: 할인가 = 정가 x (1 - 할인율)", bad.length === 0, bad.map((p) => p.id).join(",") || "0건");
  const set = promotions.find((p) => p.product_id === "prd_set_sun_moist");
  eq("promotions: 세트 할인가", set.price_after_usd, 34);
}
check("promotions: 실제 브랜드 이름 없음", !promotions.some((p) => REAL_BRANDS.test(p.label + (p.gift_text ?? ""))), "0건");

// =====================================================================
// 5. competitors.json
// =====================================================================
const { competitors, competitor_offers: offers } = load("competitors.json");
eq("competitors: 고정 ID", competitors.map((c) => c.id), ["cmp_own", "cmp_sokoglam", "cmp_ulta", "cmp_amazon", "cmp_target"]);
keysWithin("competitors", competitors, COLS.competitors);
keysWithin("competitor_offers", offers, COLS.competitor_offers);
labelsOk("competitors", competitors);
labelsOk("competitor_offers", offers);
eq("competitors: is_own=true 인 곳", competitors.filter((c) => c.is_own).map((c) => c.id), ["cmp_own"]);
eq("competitors: REAL 표시", competitors.filter((c) => c.data_label === "REAL").map((c) => c.id), ["cmp_own", "cmp_sokoglam"]);
eq("competitor_offers: Ulta, Amazon, Target 조건 없음", count(offers, (o) => ["cmp_ulta", "cmp_amazon", "cmp_target"].includes(o.competitor_id)), 0);
check("competitor_offers: 모두 REAL", offers.every((o) => o.data_label === "REAL"), offers.map((o) => o.data_label));
{
  const soko = offers.filter((o) => o.competitor_id === "cmp_sokoglam");
  eq("Soko Glam: 조건 수", soko.length, 3);
  check("Soko Glam: 출처와 확인일", soko.every((o) => o.source_url === "https://sokoglam.com/pages/faqs" && o.checked_at === "2026-11-28"), "https://sokoglam.com/pages/faqs, 2026-11-28");
  const w = soko.find((o) => o.offer_type === "NEW_CUSTOMER");
  eq("Soko Glam 환영 혜택: 할인, 최소 주문, 조건", [w.discount_usd, w.min_order_usd, w.condition_text], [20, 50, "고객당 한 번"]);
  eq("Soko Glam 환영 혜택: 인용문", w.source_quotes.min_order_usd, "Use code HELLOSOKO! at checkout to receive $20 off orders of $50 or more.");
  const g = soko.find((o) => o.offer_type === "GIFT");
  eq("Soko Glam 증정: 최소 금액", g.min_order_usd, 80);
  eq("Soko Glam 증정: 인용문", g.source_quotes.gift, "Get a FREE Mini Knours Mist When You Spend $80");
  const s = soko.find((o) => o.offer_type === "SHIPPING");
  eq("Soko Glam 무료 배송 기준", s.free_shipping_threshold_usd, 50);
  eq("Soko Glam 무료 배송: 인용문", s.source_quotes.free_shipping_threshold_usd, "Free standard shipping is available for U.S. orders over $50 and International orders over $75.");
  const own = offers.filter((o) => o.competitor_id === "cmp_own");
  eq("자사: 조건 수", own.length, 1);
  eq("자사: 무료 배송, 혜택, 출처, 확인일, 인용문", [own[0].free_shipping_threshold_usd, own[0].benefit_text, own[0].source_url, own[0].checked_at, own[0].source_quotes], [35, "가입 시 샘플 키트", "https://corp.oliveyoung.com/en/newsroom/press/178", "2026-05-29", {}]);
  check("competitor_offers: quotes_verified 키가 source_quotes 키와 같음", offers.every((o) => sameSet(Object.keys(o.quotes_verified), Object.keys(o.source_quotes))), "ok");
}

// =====================================================================
// 6. demo_inputs.json
// =====================================================================
const { demo_inputs } = load("demo_inputs.json");
eq("demo_inputs: 수", demo_inputs.length, 2);
labelsOk("demo_inputs", demo_inputs, ["HYPOTHETICAL"]);
{
  const d = demo_inputs[0];
  const sentences = d.raw_text.split(/(?<=[.!?])\s+/).filter(Boolean).length;
  check("demo_inputs: Soko Glam 대상, 15% 할인, 최소 주문 없음, 영어 두세 문장", d.competitor_id === "cmp_sokoglam" && /15%/.test(d.raw_text) && /no minimum/i.test(d.raw_text) && sentences >= 2 && sentences <= 3 && !/[가-힣]/.test(d.raw_text), `${sentences}문장`);
}
{
  // 포지셔닝 뽑기 시연용. 지어낸 유통사의 글이라 실제 회사를 대상으로 두지 않고, 실제 회사 이름을 쓰지 않는다
  const d = demo_inputs.find((x) => x.id === "demo_positioning_intro");
  const sentences = d ? d.raw_text.split(/(?<=[.!?])\s+/).filter(Boolean).length : 0;
  check("demo_inputs: 포지셔닝 소개 글, 제목에 '가상 소개 글', 대상 없음, 영어 네댓 문장", !!d && d.competitor_id === null && d.title.includes("가상 소개 글") && sentences >= 4 && sentences <= 5 && !/[가-힣]/.test(d.raw_text), `${sentences}문장`);
  check("demo_inputs: 포지셔닝 소개 글에 실제 회사 이름·효능 단정 표현 없음", !!d && !REAL_BRANDS.test(d.raw_text) && !/\btarget\b/i.test(d.raw_text) && !EFFICACY.test(d.raw_text), "0건");
  check("demo_inputs: 포지셔닝 소개 글에 규칙이 읽는 가격대(under $N)와 타깃(first-time) 문장", !!d && /under \$\d+/i.test(d.raw_text) && /first-time/i.test(d.raw_text), "있음");
}

// =====================================================================
// 7. personas.json
// =====================================================================
const { panel, personas } = load("personas.json");
eq("personas: 기본 패널 ID", panel.id, "pnl_default");
eq("personas: 수", personas.length, 12);
labelsOk("personas", personas, ["SAMPLE"]);
{
  const TYPES = ["제품 중시", "가격 중시", "트렌드 중시", "루틴 중시", "실용성 중시", "신규 구매 불안"];
  eq("personas: 유형별 2명", TYPES.map((t) => count(personas, (p) => p.type === t)), [2, 2, 2, 2, 2, 2]);
  check("personas: kind=DEMO_PERSONA, label, criteria(key, value, required), routine", personas.every((p) => p.kind === "DEMO_PERSONA" && p.label && p.criteria.length > 0 && p.criteria.every((c) => CRITERION_KEY.includes(c.key) && "value" in c && typeof c.required === "boolean") && p.routine.every((c) => PRODUCT_CATEGORY.includes(c))), "ok");
  check("personas: label 서로 다름", new Set(personas.map((p) => p.label)).size === 12, "12");
}

// =====================================================================
// 8. validation_questions.json
// =====================================================================
const { validation_questions: vq } = load("validation_questions.json");
keysWithin("validation_questions", vq, COLS.validation_questions);
labelsOk("validation_questions", vq, ["SAMPLE"]);
eq("validation_questions: 보정용/재검증용", [count(vq, (q) => q.pool === "CALIBRATION"), count(vq, (q) => q.pool === "HOLDOUT")], [8, 8]);
check("validation_questions: 선택지 A~D", vq.every((q) => q.options.map((o) => o.key).join("") === "ABCD"), "ok");
check("validation_questions: promotionType, productId 가 올바름", vq.every((q) => q.options.every((o) => (o.promotionType == null || PROMOTION_TYPE.includes(o.promotionType)) && (o.productId == null || P[o.productId]))), "ok");
check("validation_questions: 문항마다 '구매하지 않음' 선택지", vq.every((q) => q.options.some((o) => o.label === "구매하지 않음")), "ok");
{
  const kinds = new Set(vq.flatMap((q) => q.options.map((o) => o.promotionType).filter(Boolean)));
  check("validation_questions: 할인, 굿즈 증정, 세트, 1+1, 샘플이 섞임", ["DISCOUNT", "COLLAB_GIFT", "BUNDLE_DISCOUNT", "ONE_PLUS_ONE", "SAMPLE_CHOICE"].every((k) => kinds.has(k)), [...kinds]);
  const cal = vq.filter((q) => q.pool === "CALIBRATION");
  const hold = vq.filter((q) => q.pool === "HOLDOUT");
  const sig = (q) => q.options.map((o) => o.label).join("|");
  check("validation_questions: 두 묶음의 문항이 겹치지 않음(질문, 선택지 구성)", !cal.some((c) => hold.some((h) => c.prompt === h.prompt || sig(c) === sig(h))) && new Set(vq.map((q) => q.prompt)).size === 16, "겹침 0건");
}

// =====================================================================
// 9. signal_users.json
// =====================================================================
const su = load("signal_users.json");
const users = su.users;
eq("signal_users: 사람 수", users.length, 312);
labelsOk("signal_users", users, ["SAMPLE"]);
eq("signal_users: 가명 U-0001~U-0312", users.map((u) => u.alias).join(",") === Array.from({ length: 312 }, (_, i) => `U-${String(i + 1).padStart(4, "0")}`).join(","), true);
check("signal_users: country=US, kind=HOLD", users.every((u) => u.country === "US" && u.signal.kind === "HOLD"), "312");
check("signal_users: days_ago 0~26", users.every((u) => Number.isInteger(u.signal.days_ago) && u.signal.days_ago >= 0 && u.signal.days_ago <= 26), [Math.min(...users.map((u) => u.signal.days_ago)), Math.max(...users.map((u) => u.signal.days_ago))]);
check("signal_users: category, product_id, competitor_id 값이 올바름", users.every((u) => SIGNAL_CATEGORY.includes(u.signal.category) && P[u.signal.product_id] && (u.signal.competitor_id == null || competitors.some((c) => c.id === u.signal.competitor_id && !c.is_own))), "ok");
check("signal_users: lang 은 ko/en", users.every((u) => ["ko", "en"].includes(u.signal.lang) && (u.signal.lang === "ko") === /[가-힣]/.test(u.signal.text_original)), "ok");
check("signal_users: 문장 중복 없음", new Set(users.map((u) => u.signal.text_original)).size === 312, new Set(users.map((u) => u.signal.text_original)).size);
{
  const ko = count(users, (u) => u.signal.lang === "ko");
  check("signal_users: 한국어와 영어가 섞임", ko > 312 * 0.3 && ko < 312 * 0.8, `ko ${ko}, en ${312 - ko}`);
}
const sun = users.filter((u) => u.first_time_categories.includes("SUNSCREEN"));
const rest = users.filter((u) => !u.first_time_categories.includes("SUNSCREEN"));
eq("signal_users: 선크림 첫 구매자", sun.length, 118);
eq("signal_users: 나머지(선크림 첫 구매자 아님)", rest.length, 194);
{
  const dist = Object.fromEntries(["FIT_ANXIETY", "ALREADY_OWNED", "PRICE", "MIN_ORDER_SHIPPING", "OTHER"].map((c) => [c, count(sun, (u) => u.signal.category === c)]));
  eq("선크림 첫 구매자: 사유 분포", dist, { FIT_ANXIETY: 41, ALREADY_OWNED: 29, PRICE: 19, MIN_ORDER_SHIPPING: 17, OTHER: 12 });
  eq("선크림 첫 구매자: 수분크림 보유", count(sun, (u) => u.owns_categories.includes("MOISTURIZER")), 83);
  eq("선크림 첫 구매자: 선크림 전에 겹쳐 바름", count(sun, (u) => u.layers_before_sunscreen === true), 71);
  eq("선크림 첫 구매자: 비교 대상 언급 (ulta, amazon, sokoglam, target)", ["cmp_ulta", "cmp_amazon", "cmp_sokoglam", "cmp_target"].map((c) => count(sun, (u) => u.signal.competitor_id === c)), [19, 15, 9, 0]);
  check("선크림 첫 구매자: 신호 상품이 모두 선크림", sun.every((u) => P[u.signal.product_id].category === "SUNSCREEN"), "118");
  check("선크림 첫 구매자: 보유 카테고리에 선크림 없음", sun.every((u) => !u.owns_categories.includes("SUNSCREEN")), "0건");
  check("선크림 첫 구매자: ALREADY_OWNED 는 모두 수분크림 보유", sun.filter((u) => u.signal.category === "ALREADY_OWNED").every((u) => u.owns_categories.includes("MOISTURIZER")), "29");
  check("signal_users: 선크림 전 레이어링 표본은 트리트먼트나 아이크림 보유", users.every((u) => !u.layers_before_sunscreen || u.owns_categories.some((c) => c === "TREATMENT" || c === "EYE_CARE")), "ok");
  const perReason = Object.fromEntries(Object.keys(dist).map((c) => [c, new Set(sun.filter((u) => u.signal.category === c).map((u) => u.signal.text_original)).size]));
  check("선크림 첫 구매자: 사유마다 서로 다른 문장 12개 이상", Object.values(perReason).every((n) => n >= 12), perReason);
  const NAMES = { cmp_ulta: /ulta|울타/i, cmp_amazon: /amazon|아마존/i, cmp_sokoglam: /soko ?glam|소코글램/i, cmp_target: /target/i };
  check("signal_users: competitor_id 가 있으면 문장에 그 이름이 있음", users.every((u) => !u.signal.competitor_id || NAMES[u.signal.competitor_id].test(u.signal.text_original)), "ok");
  check("signal_users: competitor_id 가 없으면 문장에 유통사 이름이 없음", users.every((u) => u.signal.competitor_id || !Object.values(NAMES).some((re) => re.test(u.signal.text_original))), "ok");
  check("signal_users: 낱말 함정 FIT_ANXIETY 가 '가격은 괜찮은데'로 시작", sun.some((u) => u.signal.category === "FIT_ANXIETY" && u.signal.text_original.startsWith("가격은 괜찮은데")), count(sun, (u) => u.signal.category === "FIT_ANXIETY" && u.signal.text_original.startsWith("가격은 괜찮은데")));
  check("signal_users: 낱말 함정 PRICE 에 제형 낱말, MIN_ORDER_SHIPPING 에 가격 낱말", sun.some((u) => u.signal.category === "PRICE" && /제형|texture/i.test(u.signal.text_original)) && sun.some((u) => u.signal.category === "MIN_ORDER_SHIPPING" && /가격/.test(u.signal.text_original)), "있음");
  check("signal_users: 효능·피부 반응 단정 표현 없음", !users.some((u) => hasEfficacyClaim(u.signal.text_original)), users.filter((u) => hasEfficacyClaim(u.signal.text_original)).map((u) => u.alias).join(",") || "0건");
  eq("signal_users: 사람마다 신호 하나, 난수 씨앗", [users.every((u) => u.signal && !Array.isArray(u.signal)), su.seed], [true, 20261128]);
}

// 10. 샘플 Twin과 추천 선택 (signal_users.json 의 twin, choice 항목)
{
  const TWIN_KEYS = ["skin_type", "texture", "scent", "prefer_ingredient", "avoid_ingredient"];
  const VOCAB = { skin_type: ["dry", "oily", "combination", "normal"], texture: ["light", "moist", "rich"], scent: ["none", "floral", "herbal"] };
  const withTwin = users.filter((u) => u.twin && Array.isArray(u.twin.criteria));
  eq("샘플 Twin: 사람 수", withTwin.length, 312);
  const base = (u) => u.twin.criteria.filter((c) => c.key !== "budget_usd");
  check("샘플 Twin: 예산 밖 기준 3~5개, 키는 다섯 가지 안, 키 중복 없음", withTwin.every((u) => {
    const keys = base(u).map((c) => c.key);
    return keys.length >= 3 && keys.length <= 5 && keys.every((k) => TWIN_KEYS.includes(k)) && new Set(keys).size === keys.length;
  }), "ok");
  check("샘플 Twin: 낱말이 03 문서 어휘", withTwin.every((u) => u.twin.criteria.every((c) => !VOCAB[c.key] || VOCAB[c.key].includes(c.value))), "ok");
  // 예산 기준: 보류 사유가 PRICE·MIN_ORDER_SHIPPING 인 사람은 모두, 그 밖은 일부. 하나뿐이고 맨 뒤, required=false
  const budgetOf = (u) => u.twin.criteria.filter((c) => c.key === "budget_usd");
  const priceHold = (u) => u.signal.category === "PRICE" || u.signal.category === "MIN_ORDER_SHIPPING";
  check("샘플 Twin: 예산 기준은 한 사람에 하나까지, 맨 뒤, required=false", withTwin.every((u) => budgetOf(u).length <= 1 && (!budgetOf(u).length || (u.twin.criteria.at(-1).key === "budget_usd" && u.twin.criteria.at(-1).required === false))), "ok");
  check("샘플 Twin: 보류 사유 PRICE·MIN_ORDER_SHIPPING 은 모두 예산 기준, 값은 15·18·20·22·25", withTwin.filter(priceHold).every((u) => budgetOf(u).length === 1 && [15, 18, 20, 22, 25].includes(budgetOf(u)[0].value)), count(withTwin, priceHold));
  check("샘플 Twin: 그 밖의 예산 값은 22·25·28·32·38·45", withTwin.filter((u) => !priceHold(u)).every((u) => budgetOf(u).every((c) => [22, 25, 28, 32, 38, 45].includes(c.value))), count(withTwin, (u) => !priceHold(u) && budgetOf(u).length > 0));
  eq("샘플 Twin: 예산 기준", count(withTwin, (u) => budgetOf(u).length > 0), 158);
  const frag = withTwin.filter((u) => u.twin.criteria.some((c) => c.key === "avoid_ingredient" && c.value === "Fragrance"));
  eq("샘플 Twin: 향료 기피", frag.length, 109);
  check("샘플 Twin: 향료 기피는 required=true", frag.every((u) => u.twin.criteria.find((c) => c.value === "Fragrance").required === true), "109");
  const dist = {};
  for (const u of withTwin) for (const c of u.twin.criteria) {
    dist[c.key] ??= {};
    dist[c.key][c.value] = (dist[c.key][c.value] || 0) + 1;
  }
  const sizes = {};
  for (const u of withTwin) sizes[base(u).length] = (sizes[base(u).length] || 0) + 1;
  console.log(`     샘플 Twin 기준 수: ${JSON.stringify(sizes)}`);
  for (const key of [...TWIN_KEYS, "budget_usd"]) {
    const row = Object.entries(dist[key] || {}).sort((a, b) => b[1] - a[1]).map(([v, n]) => `${v} ${n}`).join(", ");
    console.log(`     샘플 Twin ${key}: ${row}`);
  }

  const withChoice = users.filter((u) => u.choice);
  eq("추천 선택: 사람 수", withChoice.length, 96);
  check("추천 선택: 모두 선크림 첫 구매자", withChoice.every((u) => u.first_time_categories.includes("SUNSCREEN")), "96");
  check("추천 선택: 목록에 prd_sun_a, 고른 상품은 목록 안", withChoice.every((u) => u.choice.items.includes("prd_sun_a") && (u.choice.picked === null || u.choice.items.includes(u.choice.picked))), "ok");
  const outcome = (u) => (u.choice.picked === null ? "none" : P[u.choice.picked].brand === P.prd_sun_a.brand ? "own" : "other");
  eq("추천 선택: 우리 상품, 다른 브랜드, 선택 없음", ["own", "other", "none"].map((k) => count(withChoice, (u) => outcome(u) === k)), [31, 38, 27]);
}

// ---------- 전체: 비밀번호와 실제 개인 정보 ----------
{
  const all = ["accounts.json", "products.json", "reviews.json", "promotions.json", "competitors.json", "demo_inputs.json", "personas.json", "validation_questions.json", "signal_users.json"]
    .map((f) => readFileSync(resolve(ROOT, "app", "seed", f), "utf8")).join("\n");
  check("전체: password, 이메일(example.test 밖) 없음", !/password/i.test(all) && !/[\w.+-]+@(?!example\.test)[\w-]+\.[\w.]+/.test(all), "0건");
}

console.log(failed ? `\n${failed}개 항목 실패` : "\n모든 항목 통과");
process.exit(failed ? 1 : 0);
