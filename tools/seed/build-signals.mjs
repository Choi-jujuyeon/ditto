// 집계용 사용자 312명과 그 보류 신호를 정해진 난수 씨앗으로 만들어 app/seed/signal_users.json 에 쓴다.
// 실행: node tools/seed/build-signals.mjs
// 수량과 분포의 기준: docs/03-데이터-명세서.md 5절, docs/작업지시/M1-시드-데이터.md 9번.

import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SEED = 20261128;
const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const OUT = resolve(ROOT, "app", "seed", "signal_users.json");

const TOTAL = 312;
const SUN_FIRST = 118;
const REASONS = { FIT_ANXIETY: 41, ALREADY_OWNED: 29, PRICE: 19, MIN_ORDER_SHIPPING: 17, OTHER: 12 };
const OWNS_MOIST = 83;
const LAYERS_BEFORE_SUN = 71;

// 선크림 첫 구매자 118명의 사유별 비교 대상 언급 수. 합계: Ulta 19, Amazon 15, Soko Glam 9.
const COMPETITOR_PLAN = {
  FIT_ANXIETY: { cmp_ulta: 8, cmp_amazon: 2 },
  ALREADY_OWNED: { cmp_ulta: 1 },
  PRICE: { cmp_amazon: 8, cmp_ulta: 6, cmp_sokoglam: 2 },
  MIN_ORDER_SHIPPING: { cmp_sokoglam: 7, cmp_amazon: 5, cmp_ulta: 3 },
  OTHER: { cmp_ulta: 1 },
};

// ---------- 난수 ----------
function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rnd = mulberry32(SEED);
const pick = (arr) => arr[Math.floor(rnd() * arr.length)];
const int = (lo, hi) => lo + Math.floor(rnd() * (hi - lo + 1));
function shuffle(arr) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// ---------- 상품 ----------
const PRODUCTS = {
  prd_sun_a: { ko: "A 선크림", en: "the A sunscreen", cat: "SUNSCREEN" },
  prd_sun_b: { ko: "B 선크림", en: "the B sunscreen", cat: "SUNSCREEN" },
  prd_sun_c: { ko: "C 선크림", en: "the C sunscreen", cat: "SUNSCREEN" },
  prd_sun_d: { ko: "D 선크림", en: "the D sunscreen", cat: "SUNSCREEN" },
  prd_sun_e: { ko: "E 선크림", en: "the E sunscreen", cat: "SUNSCREEN" },
  prd_moist_a: { ko: "A 수분크림", en: "the A moisturizer", cat: "MOISTURIZER" },
  prd_moist_b: { ko: "B 수분크림", en: "the B moisturizer", cat: "MOISTURIZER" },
  prd_treatment_a: { ko: "A 진정 트리트먼트", en: "the A treatment", cat: "TREATMENT" },
  prd_eye_a: { ko: "A 아이크림", en: "the A eye cream", cat: "EYE_CARE" },
  prd_serum_a: { ko: "A 세럼", en: "the A serum", cat: "SERUM" },
  prd_set_sun_moist: { ko: "선크림 수분크림 세트", en: "the sunscreen and moisturizer set", cat: "SET" },
};
// 선크림 첫 구매자의 상품: A 선크림이 시연의 중심이라 비중을 크게 둔다.
const SUN_WEIGHTED = [
  "prd_sun_a", "prd_sun_a", "prd_sun_a", "prd_sun_a", "prd_sun_a",
  "prd_sun_b", "prd_sun_b", "prd_sun_c", "prd_sun_d", "prd_sun_e",
];
const OTHER_PRODUCTS = Object.keys(PRODUCTS);

// ---------- 문장 틀 ----------
// 틀은 { lang, t, basis? } 이다. t 는 상품 이름 p 를 받아 문장을 돌려준다.
// 선크림 첫 구매자(118명)용: 사유별 틀과, 비교 대상을 언급하는 틀을 따로 둔다.
// 일부 틀은 낱말만 보면 다른 사유로 읽힌다(예: FIT_ANXIETY 인데 "가격은 괜찮은데"로 시작).
const ko = (t) => ({ lang: "ko", t });
const en = (t) => ({ lang: "en", t });

const SUN_TEMPLATES = {
  FIT_ANXIETY: [
    ko((p) => `가격은 괜찮은데 ${p.ko}이 제 피부에 맞을지 몰라서요.`),
    ko((p) => `가격은 괜찮은데 안 맞을까 봐요. ${p.ko}은 처음이라.`),
    ko((p) => `${p.ko} 처음 써 보는 거라 일단 장바구니에만 넣어 뒀어요.`),
    ko(() => "리뷰는 좋은데 제 피부 타입이랑 비슷한 사람 후기가 별로 없어서 망설여져요."),
    ko(() => "선크림 바르면 얼굴이 하얗게 뜰까 봐 아직 못 샀어요."),
    ko((p) => `한 통 다 못 쓰고 버릴까 봐요. ${p.ko}이 저한테 맞을지부터 알고 싶어요.`),
    ko((p) => `할인도 하는데, 처음 쓰는 제형이라 ${p.ko}은 좀 더 보고 살게요.`),
    ko(() => "끈적이는 선크림에 몇 번 실패해서 이것도 그럴까 봐 고민 중이에요."),
    ko((p) => `${p.ko} 향이나 사용감이 제 취향일지 감이 안 와요.`),
    ko((p) => `무료 배송은 되는데, ${p.ko}이 제 얼굴에서 어떤 느낌일지 몰라서 보류했어요.`),
    en((p) => `Price is fine, I just don't know if ${p.en} will work for my skin.`),
    en(() => "Never tried a Korean sunscreen before. Not sure how it'll feel on me."),
    en((p) => `Worried ${p.en} will leave a white cast on me. Holding off for now.`),
    en(() => "I've had bad luck with sunscreens feeling greasy, so I'm hesitant."),
    en((p) => `Free shipping isn't the issue, I just can't tell if ${p.en} suits my skin type.`),
    en((p) => `Would buy ${p.en} if I could feel the texture first.`),
  ],
  ALREADY_OWNED: [
    ko(() => "수분크림은 집에 아직 반 통 넘게 남았어요. 세트는 필요 없어요."),
    ko(() => "크림은 집에 남았어요. 파우치가 마음에 든 거예요."),
    ko(() => "세트에 든 수분크림이랑 비슷한 걸 이미 쓰고 있어서요."),
    ko((p) => `수분크림은 있어서 ${p.ko}만 사고 싶은데 세트로만 할인하네요.`),
    ko(() => "지금 쓰는 수분크림 다 쓰고 나서 살게요."),
    ko(() => "할인은 좋은데 크림이 또 생기면 쌓이기만 해요."),
    ko(() => "작년에 산 수분크림도 아직 못 뜯었어요ㅠ"),
    ko((p) => `${p.ko}은 궁금한데 같이 오는 크림은 집에 있는 거랑 겹쳐요.`),
    en(() => "I already have a moisturizer I like, so the set doesn't make sense for me."),
    en(() => "Half a jar of cream left at home. I'll pass on the bundle."),
    en(() => "Great discount, but I don't need another moisturizer."),
    en((p) => `My routine already has a cream step. I just want ${p.en} on its own.`),
    en(() => "Still working through two moisturizers I bought last month."),
    en(() => "The set is cute but I'd end up with a cream I won't use."),
    ko((p) => `${p.ko}만 단품으로 있으면 살게요. 수분크림은 충분해요.`),
    en((p) => `I'd take ${p.en} alone. The cream that comes with it would just sit in my cabinet.`),
    ko((p) => `수분크림이 두 통이나 있어서 ${p.ko} 구성은 일단 내려놨어요.`),
    en((p) => `Already have a moisturizer, so the bundle with ${p.en} is more than I need.`),
  ],
  PRICE: [
    ko(() => "예산을 넘어요."),
    ko((p) => `제형은 마음에 드는데 ${p.ko}이 처음 써 보는 선크림치고 비싸요.`),
    ko((p) => `할인할 때 ${p.ko} 다시 볼게요.`),
    ko(() => "이번 달 화장품 예산을 이미 다 썼어요."),
    en((p) => `Texture sounds great, but ${p.en} is more than I want to spend on a first try.`),
    en(() => "Waiting for a sale. Full price is a stretch right now."),
  ],
  MIN_ORDER_SHIPPING: [
    en(() => "One sunscreen doesn't get me to free shipping"),
    ko((p) => `${p.ko} 하나만 사면 무료 배송 금액이 안 돼요.`),
    ko(() => "가격은 괜찮은데 배송비까지 내면 애매해요."),
  ],
  OTHER: [
    ko(() => "그냥 지금은 생각 없어요."),
    ko(() => "다음 달에 여행 가는데 그때 필요하면 살게요."),
    en(() => "Just browsing for now."),
    ko(() => "포장 디자인이 제 취향이 아니에요."),
    ko(() => "결제하다가 카드가 안 돼서 나중에 다시 할게요."),
    en((p) => `Saving ${p.en} for my birthday wishlist.`),
    ko(() => "친구가 먼저 써 보고 알려준다고 해서 기다리는 중."),
    en(() => "Not sure I need a new SPF this time of year."),
    ko(() => "이사 중이라 주소 정리되면 주문할게요."),
    en(() => "Got distracted, will come back later."),
    ko(() => "가격은 상관없고 그냥 급하지 않아요."),
    en(() => "My partner said we have enough skincare in the bathroom already, lol."),
  ],
};

const SUN_COMPETITOR_TEMPLATES = {
  FIT_ANXIETY: {
    cmp_ulta: [
      { ...ko((p) => `Ulta에는 미니 사이즈가 있던데, ${p.ko}은 정품만 있어서 맞을지 걱정돼요.`), basis: "mini_size" },
      { ...en((p) => `At Ulta I can grab a travel size to test first. Here ${p.en} is full size only and I'm not sure it suits me.`), basis: "mini_size" },
      { ...ko((p) => `Ulta 매장에서는 테스터를 발라 볼 수 있는데 ${p.ko}은 온라인이라 그게 안 되니까 불안해요.`), basis: "tester" },
      { ...en((p) => `I usually try new skincare at Ulta first. Not sure about buying ${p.en} blind.`), basis: "tester" },
      { ...ko((p) => `울타에서 작은 용량으로 먼저 써 보고 ${p.ko} 살지 정할래요.`), basis: "mini_size" },
    ],
    cmp_amazon: [
      { ...ko((p) => `Amazon 후기도 찾아봤는데 제 피부랑 비슷한 사람 후기가 없네요. ${p.ko}은 좀 더 볼게요.`), basis: "reviews" },
      { ...en((p) => `Saw something like ${p.en} on Amazon too, but nobody there mentions skin like mine.`), basis: "reviews" },
    ],
  },
  ALREADY_OWNED: {
    cmp_ulta: [{ ...ko(() => "Ulta에서 산 수분크림이 아직 많이 남아서 세트는 패스할게요."), basis: null }],
  },
  PRICE: {
    cmp_amazon: [
      { ...ko(() => "Amazon에 비슷한 선크림이 더 싸게 나와 있어서 비교 중이에요."), basis: "price" },
      { ...en((p) => `Found a sunscreen similar to ${p.en} on Amazon for a few dollars less.`), basis: "price" },
      { ...ko((p) => `Amazon 정기배송으로 사면 더 싸던데, ${p.ko} 가격이 좀 아쉬워요.`), basis: "subscription_price" },
      { ...en(() => "I'd probably get something similar cheaper and faster on Amazon."), basis: "price" },
      { ...ko((p) => `아마존 가격이랑 비교하면 ${p.ko}이 몇 달러 비싸요.`), basis: "price" },
      { ...en(() => "Amazon has two-packs of a sunscreen like this, so a single tube here feels pricey."), basis: "multi_pack" },
    ],
    cmp_ulta: [
      { ...ko(() => "Ulta 포인트 쓰면 더 싸게 살 수 있어서요."), basis: "points" },
      { ...en(() => "I usually wait for a coupon at Ulta before buying sunscreen."), basis: "coupon" },
      { ...ko((p) => `울타에서 쿠폰 나오면 그때 ${p.ko} 비슷한 걸 살까 해요.`), basis: "coupon" },
      { ...en(() => "Ulta rewards points make it cheaper for me there."), basis: "points" },
      { ...ko((p) => `Ulta 가격이랑 비교해 보고 ${p.ko} 살지 결정하려고요.`), basis: "price" },
    ],
    cmp_sokoglam: [
      { ...ko(() => "Soko Glam 첫 구매 할인이 있어서 거기서 살까 고민 중이에요."), basis: "welcome_discount" },
      { ...en(() => "Soko Glam gives new customers money off, so I might buy there instead."), basis: "welcome_discount" },
    ],
  },
  MIN_ORDER_SHIPPING: {
    cmp_sokoglam: [
      { ...ko(() => "Soko Glam은 50달러 넘으면 할인 코드를 쓸 수 있어서 거기서 한꺼번에 사려고요."), basis: "min_order" },
      { ...en(() => "Soko Glam's welcome code needs a bigger order, so I'm building a cart there."), basis: "min_order" },
      { ...ko(() => "소코글램에서 다른 것도 사야 해서 그쪽 주문 금액 맞추려고요."), basis: "min_order" },
      { ...en((p) => `If I buy ${p.en} at Soko Glam I can bundle it with my toner and skip shipping.`), basis: "free_shipping" },
      { ...ko(() => "Soko Glam 장바구니에 이미 다른 게 있어서 거기서 같이 사는 게 나아요."), basis: "min_order" },
      { ...en(() => "Soko Glam wants a $50 order for the code, and one sunscreen won't get me there."), basis: "min_order" },
      { ...ko((p) => `${p.ko} 하나로는 Soko Glam 할인 조건도 안 되고 여기 무료 배송도 안 돼요.`), basis: "min_order" },
    ],
    cmp_amazon: [
      { ...ko(() => "Amazon은 이거 하나만 사도 배송비가 따로 안 들어서요."), basis: "free_shipping" },
      { ...en((p) => `On Amazon I wouldn't pay shipping for a single tube like ${p.en}.`), basis: "free_shipping" },
      { ...ko(() => "아마존에서 다른 생필품이랑 같이 시키면 배송이 따로 안 들어요."), basis: "free_shipping" },
      { ...en(() => "Amazon usually gets single items to me with no shipping fee. Hard to beat for one tube."), basis: "free_shipping" },
      { ...ko((p) => `${p.ko} 하나 사자고 배송비 내기 아까워요. Amazon은 그냥 오는데.`), basis: "free_shipping" },
    ],
    cmp_ulta: [
      { ...ko(() => "Ulta는 매장 픽업이 돼서 배송비 걱정이 없어요."), basis: "store_pickup" },
      { ...en(() => "I can pick something up at Ulta on my way home, no shipping."), basis: "store_pickup" },
      { ...ko((p) => `${p.ko} 하나 때문에 배송비 내느니 Ulta 매장 들를래요.`), basis: "store_pickup" },
    ],
  },
  OTHER: {
    cmp_ulta: [{ ...ko(() => "Ulta 매장 갈 일이 있어서 그때 실물 보고 정하려고요."), basis: "in_store" }],
  },
};

// 선크림 첫 구매자가 아닌 194명용 틀. 상품 이름 뒤에 조사를 붙이지 않는다(세트 이름 때문).
const GENERAL_TEMPLATES = {
  FIT_ANXIETY: [
    ko((p) => `${p.ko} 사고 싶은데 저한테 맞을지 모르겠어요.`),
    en((p) => `Not sure ${p.en} suits me yet.`),
    ko((p) => `${p.ko} 후기 조금 더 읽어 보고 정할게요.`),
    en((p) => `Never used ${p.en} before, a bit nervous about it.`),
    ko((p) => `제형이 어떨지 몰라서 ${p.ko} 보류 중.`),
    en((p) => `Is ${p.en} okay for someone like me? Hard to tell from the photos.`),
    ko((p) => `가격은 괜찮은데 ${p.ko} 쓰는 느낌이 제 취향일지 모르겠어요.`),
    ko((p) => `예전에 비슷한 거 샀다가 안 맞아서요. ${p.ko} 고민되네요.`),
    en((p) => `My skin is picky about textures. I want to be sure about ${p.en} first.`),
    ko((p) => `친구는 좋다는데 제 피부랑은 달라서 ${p.ko} 아직 모르겠어요.`),
    en((p) => `The reviews for ${p.en} are mixed for people with my skin type.`),
  ],
  COMBO_CONCERN: [
    ko(() => "트리트먼트 위에서 밀릴까 봐 걱정돼요"),
    ko((p) => `지금 쓰는 크림이랑 ${p.ko} 같이 써도 괜찮을지 몰라서요.`),
    en((p) => `Worried ${p.en} will pill with the rest of my routine.`),
    ko((p) => `다른 제품 위에 ${p.ko} 올렸을 때 뜰까 봐요.`),
    en((p) => `Not sure how ${p.en} layers with what I already use.`),
    ko((p) => `토너 다음에 ${p.ko} 쓰면 순서가 맞는지 헷갈려요.`),
    en((p) => `I already use three things in the morning. Would ${p.en} even fit in?`),
    ko((p) => `제 루틴이 다 촉촉한 편이라 ${p.ko}까지 바르면 무거울 것 같아요.`),
    en((p) => `Last time I mixed a new product into my routine everything balled up. Cautious about ${p.en}.`),
    ko((p) => `${p.ko} 다른 기초 제품과 같이 바르면 들뜰까 봐 망설여져요.`),
  ],
  ALREADY_OWNED: [
    ko((p) => `${p.ko} 비슷한 게 집에 있어요.`),
    en((p) => `I have something just like ${p.en} already.`),
    ko((p) => `쓰던 거 다 쓰면 ${p.ko} 살게요.`),
    en((p) => `Already own two of these, ${p.en} can wait.`),
    ko((p) => `서랍에 안 뜯은 게 있어서 ${p.ko} 패스.`),
    ko((p) => `할인은 반가운데 집에 같은 종류가 세 개예요. ${p.ko} 다음 기회에.`),
    en((p) => `My bathroom shelf is full, so ${p.en} will have to wait until something runs out.`),
    ko((p) => `언니가 준 게 아직 남아서 ${p.ko} 안 사도 될 것 같아요.`),
    en((p) => `Bought something similar to ${p.en} last month and barely opened it.`),
  ],
  PRICE: [
    ko((p) => `${p.ko} 가격이 생각보다 높아요.`),
    en((p) => `Too pricey for me right now. Maybe ${p.en} later.`),
    ko((p) => `세일 때 ${p.ko} 다시 볼게요.`),
    en((p) => `Can't justify the price of ${p.en} this month.`),
    ko((p) => `용량에 비해 비싸게 느껴져요. ${p.ko} 좀 더 생각해 볼게요.`),
    ko((p) => `제형도 좋아 보이고 다 좋은데 ${p.ko} 가격에서 멈칫했어요.`),
    en((p) => `Love the look of ${p.en}, but rent is due and skincare comes last.`),
    ko((p) => `월급날까지 기다렸다가 ${p.ko} 다시 볼래요.`),
    en((p) => `If ${p.en} drops a few dollars I'm in.`),
    ko((p) => `학생이라 ${p.ko} 정가는 부담돼요.`),
  ],
  MIN_ORDER_SHIPPING: [
    ko((p) => `배송비 생각하면 ${p.ko} 하나만 사기 애매해요.`),
    en((p) => `Need to add more to hit free shipping with ${p.en}.`),
    ko((p) => `${p.ko} 하나로는 무료 배송이 안 돼서요.`),
    en((p) => `Shipping costs more than I'd like for just ${p.en}.`),
    ko((p) => `다른 거 살 때 ${p.ko} 같이 담으려고요. 지금은 배송비가 아까워요.`),
    en((p) => `Waiting until I need a few more things so ${p.en} ships free.`),
    ko((p) => `무료 배송까지 조금 모자라서 ${p.ko} 장바구니에 두고 나왔어요.`),
  ],
  SIZE: [
    en(() => "It's a lot of product for something I've never tried"),
    ko((p) => `${p.ko} 용량이 너무 커서 다 못 쓸 것 같아요.`),
    ko((p) => `작은 용량 나오면 ${p.ko} 살게요.`),
    en((p) => `Wish ${p.en} came in a travel size.`),
    ko((p) => `${p.ko} 반 정도 용량이면 딱일 텐데.`),
    en((p) => `I go through products slowly. A full-size ${p.en.replace(/^the /, "")} would expire before I finish it.`),
    ko((p) => `처음 써 보는 건데 ${p.ko} 정품부터 사기엔 양이 많아요.`),
    en((p) => `Would happily pay for a mini of ${p.en}.`),
  ],
  OTHER: [
    ko((p) => `그냥 구경하다가 ${p.ko} 찜만 해 뒀어요.`),
    en((p) => `Saving ${p.en} for later.`),
    ko((p) => `${p.ko} 선물로 살지 고민 중.`),
    en((p) => `Will come back for ${p.en} next week.`),
    ko((p) => `포장이 예뻐서 ${p.ko} 찜만 해 둠.`),
    ko((p) => `여행 끝나고 ${p.ko} 주문할게요. 지금은 집에 없어서.`),
    en((p) => `Phone died mid-checkout. I'll grab ${p.en} another time.`),
    ko((p) => `엄마 생신 선물 고르는 중이라 ${p.ko} 일단 보류.`),
  ],
};
const GENERAL_WEIGHTS = [
  ["FIT_ANXIETY", 4], ["COMBO_CONCERN", 3], ["ALREADY_OWNED", 3], ["PRICE", 4],
  ["MIN_ORDER_SHIPPING", 2], ["SIZE", 2], ["OTHER", 2],
];
const GENERAL_COMPETITOR = [
  { cat: "PRICE", cmp: "cmp_target", basis: "price", tpl: en((p) => `Target sometimes has something like ${p.en} for less, I'll check there.`) },
  { cat: "PRICE", cmp: "cmp_target", basis: "price", tpl: ko((p) => `Target에서 ${p.ko} 비슷한 걸 본 것 같아서 비교해 보려고요.`) },
  { cat: "MIN_ORDER_SHIPPING", cmp: "cmp_amazon", basis: "free_shipping", tpl: ko((p) => `Amazon이면 ${p.ko} 하나도 배송비 없이 오는데.`) },
  { cat: "SIZE", cmp: "cmp_ulta", basis: "mini_size", tpl: en((p) => `Ulta carries minis of products like ${p.en}. I'd rather start small.`) },
];

// ---------- 생성 ----------
const used = new Set();
function render(tpl, productId) {
  const p = PRODUCTS[productId];
  return tpl.t(p);
}
function uniqueText(candidates, productChooser) {
  // 같은 문장이 두 번 나오지 않게, 틀과 상품을 바꿔 가며 고른다.
  const order = shuffle(candidates);
  for (let round = 0; round < 40; round++) {
    for (const tpl of order) {
      const productId = productChooser();
      const text = render(tpl, productId);
      if (!used.has(text)) {
        used.add(text);
        return { tpl, productId, text };
      }
    }
  }
  throw new Error("서로 다른 문장을 더 만들 수 없다. 틀을 늘려야 한다.");
}

function weightedCategory() {
  const total = GENERAL_WEIGHTS.reduce((s, [, w]) => s + w, 0);
  let r = rnd() * total;
  for (const [cat, w] of GENERAL_WEIGHTS) {
    if ((r -= w) < 0) return cat;
  }
  return GENERAL_WEIGHTS[0][0];
}

const EXTRA_CATS = ["TONER", "SERUM", "CLEANSER"];
function extras() {
  return EXTRA_CATS.filter(() => rnd() < 0.4);
}

// 1) 선크림 첫 구매자 118명
const sunPeople = [];
for (const [cat, n] of Object.entries(REASONS)) {
  const plan = COMPETITOR_PLAN[cat] || {};
  const cmpSlots = [];
  for (const [cmp, k] of Object.entries(plan)) for (let i = 0; i < k; i++) cmpSlots.push(cmp);
  while (cmpSlots.length < n) cmpSlots.push(null);
  for (const cmp of shuffle(cmpSlots)) sunPeople.push({ category: cat, competitor_id: cmp });
}
// 수분크림 보유: ALREADY_OWNED 29명은 모두 보유. 나머지 54명은 다른 사유에서 고른다.
const ownedIdx = sunPeople.map((p, i) => (p.category === "ALREADY_OWNED" ? i : -1)).filter((i) => i >= 0);
const restIdx = shuffle(sunPeople.map((p, i) => (p.category !== "ALREADY_OWNED" ? i : -1)).filter((i) => i >= 0));
const moistSet = new Set([...ownedIdx, ...restIdx.slice(0, OWNS_MOIST - ownedIdx.length)]);
const layeringSet = new Set(shuffle(sunPeople.map((_, i) => i)).slice(0, LAYERS_BEFORE_SUN));

sunPeople.forEach((person, i) => {
  const ownsMoist = moistSet.has(i);
  const layering = layeringSet.has(i);
  const owns = [];
  if (ownsMoist) owns.push("MOISTURIZER");
  if (layering) owns.push(rnd() < 0.6 ? "TREATMENT" : "EYE_CARE");
  owns.push(...extras());
  const candidates = person.competitor_id
    ? SUN_COMPETITOR_TEMPLATES[person.category][person.competitor_id]
    : SUN_TEMPLATES[person.category];
  const { tpl, productId, text } = uniqueText(candidates, () => pick(SUN_WEIGHTED));
  person.first_time_categories = rnd() < 0.15 ? ["SUNSCREEN", pick(["SERUM", "TREATMENT"])].filter((c) => !owns.includes(c)) : ["SUNSCREEN"];
  person.owns_categories = owns;
  person.layers_before_sunscreen = layering;
  person.signal = {
    kind: "HOLD",
    product_id: productId,
    text_original: text,
    lang: tpl.lang,
    category: person.category,
    competitor_id: person.competitor_id,
    compare_basis: person.competitor_id ? tpl.basis : null,
    days_ago: int(0, 26),
  };
});

// 2) 나머지 194명: 선크림 첫 구매자가 아니다
const others = [];
const generalCmpQueue = shuffle(GENERAL_COMPETITOR);
for (let i = 0; i < TOTAL - SUN_FIRST; i++) {
  const owns = [];
  if (rnd() < 0.6) owns.push("MOISTURIZER");
  if (rnd() < 0.5) owns.push("SUNSCREEN"); // 선크림을 이미 써 본 사람
  const layering = owns.includes("SUNSCREEN") && rnd() < 0.5;
  if (layering) owns.push(rnd() < 0.5 ? "TREATMENT" : "EYE_CARE");
  owns.push(...extras());
  const firstPool = ["SERUM", "TREATMENT", "EYE_CARE", "MOISTURIZER"].filter((c) => !owns.includes(c));
  const first = rnd() < 0.45 && firstPool.length ? [pick(firstPool)] : [];

  let category, competitor_id = null, compare_basis = null, tpl, productId, text;
  const cmpEntry = i % 40 === 7 && generalCmpQueue.length ? generalCmpQueue.pop() : null;
  if (cmpEntry) {
    category = cmpEntry.cat;
    competitor_id = cmpEntry.cmp;
    compare_basis = cmpEntry.basis;
    ({ tpl, productId, text } = uniqueText([cmpEntry.tpl], () => pick(OTHER_PRODUCTS)));
  } else {
    category = weightedCategory();
    ({ tpl, productId, text } = uniqueText(GENERAL_TEMPLATES[category], () => pick(OTHER_PRODUCTS)));
  }
  others.push({
    category,
    first_time_categories: first,
    owns_categories: owns,
    layers_before_sunscreen: layering,
    signal: { kind: "HOLD", product_id: productId, text_original: text, lang: tpl.lang, category, competitor_id, compare_basis, days_ago: int(0, 26) },
  });
}

// 3) 섞어서 가명을 붙인다
const everyone = shuffle([...sunPeople, ...others]);
const users = everyone.map((p, i) => ({
  alias: `U-${String(i + 1).padStart(4, "0")}`,
  country: "US",
  first_time_categories: p.first_time_categories,
  owns_categories: p.owns_categories,
  layers_before_sunscreen: p.layers_before_sunscreen,
  data_label: "SAMPLE",
  signal: p.signal,
}));

// 4) 샘플 Twin과 추천 선택 (docs/03 5절, docs/작업지시/M8-출시-시뮬레이션.md)
// 위의 값이 바뀌지 않게 따로 둔 난수 씨앗을 쓴다.
const TWIN_SEED = SEED + 8;
const FRAGRANCE_AVOIDERS = 109;
const CHOICE = { own: 31, other: 38, none: 27 };
const rnd2 = mulberry32(TWIN_SEED);
const pick2 = (arr) => arr[Math.floor(rnd2() * arr.length)];
const int2 = (lo, hi) => lo + Math.floor(rnd2() * (hi - lo + 1));
function shuffle2(arr) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd2() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
function weighted2(table) {
  const total = table.reduce((s, [, w]) => s + w, 0);
  let r = rnd2() * total;
  for (const [value, w] of table) if ((r -= w) < 0) return value;
  return table[0][0];
}
// 낱말은 03 문서 5절의 어휘와 같다
const SKIN = [["dry", 30], ["oily", 25], ["combination", 30], ["normal", 15]];
const TEXTURE = [["light", 50], ["moist", 30], ["rich", 20]];
const SCENT = [["none", 65], ["floral", 20], ["herbal", 15]];
const PREFER = [["Niacinamide", 30], ["Centella Asiatica Extract", 20], ["Panthenol", 15], ["Sodium Hyaluronate", 15], ["Ceramide NP", 12], ["Squalane", 8]];
const OTHER_AVOID = [["Alcohol", 60], ["Dimethicone", 40]];
const value2 = { texture: TEXTURE, scent: SCENT, prefer_ingredient: PREFER, avoid_ingredient: OTHER_AVOID };

const fragranceSet = new Set(shuffle2(users.map((_, i) => i)).slice(0, FRAGRANCE_AVOIDERS));
users.forEach((u, i) => {
  const n = int2(3, 5);
  const criteria = [{ key: "skin_type", value: weighted2(SKIN), required: false }];
  if (fragranceSet.has(i)) {
    criteria.push({ key: "avoid_ingredient", value: "Fragrance", required: true });
    for (const key of shuffle2(["texture", "scent", "prefer_ingredient"]).slice(0, n - 2)) {
      criteria.push({ key, value: weighted2(value2[key]), required: false });
    }
  } else {
    for (const key of shuffle2(["texture", "scent", "prefer_ingredient", "avoid_ingredient"]).slice(0, n - 1)) {
      criteria.push({ key, value: weighted2(value2[key]), required: false });
    }
  }
  const order = ["skin_type", "texture", "scent", "prefer_ingredient", "avoid_ingredient"];
  criteria.sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key));
  u.twin = { criteria };
});

// 선크림 첫 구매자 가운데 96명: 추천 한 건(목록에 우리 상품 prd_sun_a 포함)과 선택
const OTHER_SUN = ["prd_sun_b", "prd_sun_c", "prd_sun_d", "prd_sun_e"];
const sunIdx = users.map((u, i) => (u.first_time_categories.includes("SUNSCREEN") ? i : -1)).filter((i) => i >= 0);
const chosen = shuffle2(sunIdx).slice(0, CHOICE.own + CHOICE.other + CHOICE.none);
const outcomes = shuffle2([
  ...Array(CHOICE.own).fill("own"), ...Array(CHOICE.other).fill("other"), ...Array(CHOICE.none).fill("none"),
]);
chosen.sort((a, b) => a - b).forEach((i, k) => {
  const others = shuffle2(OTHER_SUN).slice(0, 2);
  const items = shuffle2(["prd_sun_a", ...others]);
  const outcome = outcomes[k];
  const picked = outcome === "own" ? "prd_sun_a" : outcome === "other" ? pick2(others) : null;
  users[i].choice = { category: "SUNSCREEN", items, picked, days_ago: int2(0, 26) };
});

// 5) 예산 기준 (docs/03 시드 절). 위의 값이 바뀌지 않게 세 번째 난수 씨앗을 쓴다.
// 보류 사유가 PRICE·MIN_ORDER_SHIPPING 인 사람은 모두, 그 밖의 사람은 30%가 갖는다. 기준 목록 맨 뒤에 더한다
const BUDGET_SEED = SEED + 16;
const BUDGET_SHARE = 0.3;
const BUDGET_PRICE_HOLD = [15, 18, 20, 22, 25];
const BUDGET_OTHER = [22, 25, 28, 32, 38, 45];
const rnd3 = mulberry32(BUDGET_SEED);
const pick3 = (arr) => arr[Math.floor(rnd3() * arr.length)];
users.forEach((u) => {
  const priceHold = u.signal.category === "PRICE" || u.signal.category === "MIN_ORDER_SHIPPING";
  if (!priceHold && rnd3() >= BUDGET_SHARE) return;
  u.twin.criteria.push({ key: "budget_usd", value: pick3(priceHold ? BUDGET_PRICE_HOLD : BUDGET_OTHER), required: false });
});

const out = {
  seed: SEED,
  twin_seed: TWIN_SEED,
  generated_by: "tools/seed/build-signals.mjs",
  users,
};
writeFileSync(OUT, JSON.stringify(out, null, 2) + "\n", "utf8");
console.log(`wrote ${users.length} users -> app/seed/signal_users.json`);
