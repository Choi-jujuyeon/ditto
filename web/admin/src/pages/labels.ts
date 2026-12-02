import { ui, t } from "@shared/i18n";
// 화면에 쓰는 말 (docs/03 2절, docs/08 1절). 표시는 글자로만 한다.
export const STEP_STATUS: Record<string, string> = {
  PENDING: "대기",
  RUNNING: "실행 중",
  WAITING_DECISION: "결정 대기",
  DONE: "끝",
  SKIPPED: "건너뜀",
  STALE: "다시 실행 예정",
  FAILED: "실패",
};

export const MISSION_STATUS: Record<string, string> = {
  RUNNING: "실행 중",
  WAITING_DECISION: "결정 대기",
  COMPLETED: "끝",
  FAILED: "실패",
  NEEDS_RECHECK: "재검토 필요",
};

export const ACTION_LABEL: Record<string, string> = {
  APPROVE: "승인",
  REVISE: "수정",
  REJECT: "반려",
  ACK: "확인",
};

export const CATEGORY_LABEL: Record<string, string> = {
  FIT_ANXIETY: "피부 적합 불안",
  COMBO_CONCERN: "조합 걱정",
  ALREADY_OWNED: "이미 보유",
  PRICE: "가격",
  MIN_ORDER_SHIPPING: "최소 구매액·배송",
  SIZE: "용량",
  OTHER: "기타",
};

export const EXPERIMENT_STATUS: Record<string, string> = {
  ACTIVE: "진행 중",
  PAUSED: "멈춤",
  NEEDS_RECHECK: "재검토 필요",
  ENDED: "끝",
};

export const DATA_LABEL: Record<string, string> = {
  REAL: "실제 자료",
  SAMPLE: "샘플",
  HYPOTHETICAL: "가상 변경안",
};

export function aiLabel(mode?: string | null): string {
  if (mode === "MODEL") return ui("AI 작성");
  if (mode === "FALLBACK_RULE") return ui("규칙으로 처리");
  return "";
}

export function usd(value: number | null | undefined): string {
  return value === null || value === undefined ? "-" : t(`${value.toFixed(2)}달러`, `$${value.toFixed(2)}`);
}

export function segmentText(s: Record<string, unknown> | null | undefined): string {
  if (!s) return ui("전체");
  const parts: string[] = [];
  if (s.country) parts.push(String(s.country));
  if (s.category) parts.push(String(s.category));
  if (s.firstTimeBuyer === true) parts.push(ui("첫 구매 고객"));
  if (s.firstTimeBuyer === false) parts.push(ui("재구매 고객"));
  if (s.ownsCategory) parts.push(t(`${String(s.ownsCategory)} 보유`, `Owns ${String(s.ownsCategory)}`));
  if (Array.isArray(s.signalCategories) && s.signalCategories.length)
    parts.push(t("사유 ", "Reasons: ") + s.signalCategories.map((c) => ui(CATEGORY_LABEL[String(c)] ?? String(c))).join("·"));
  if (Array.isArray(s.types) && s.types.length) parts.push(t("유형 ", "Types: ") + s.types.map(String).map(ui).join(" · "));
  return parts.join(" / ") || ui("전체");
}

export const OFFER_TYPE: Record<string, string> = {
  NEW_CUSTOMER: "신규 고객 혜택",
  GIFT: "증정",
  SHIPPING: "무료 배송",
  PRODUCT_PRICE: "상품 가격",
};

// 화면의 용어 (docs/08 1절): 서버가 준 단계 이름의 "전략", "경쟁사"를 화면에서만 바꾼다
export function stepTitle(title: string): string {
  return title.replaceAll("전략", "출시 구성안").replaceAll("경쟁사", "경쟁 채널");
}

// 출시 시뮬레이션 (docs/08 2-2-1절, docs/03 2절)
export const LAUNCH_STATUS: Record<string, string> = {
  WAITING_PLAN: "계획 승인 대기",
  WAITING_PROPOSAL: "대안 결정 대기",
  WAITING_CONFIRM: "확정 대기",
  CONFIRMED: "확정",
};

export const FIT_LABEL: Record<string, string> = {
  HIGH: "맞음",
  MEDIUM: "보통",
  LOW: "별로",
  CHECK: "판단 불가",
};

export const CRITERION_LABEL: Record<string, string> = {
  skin_type: "피부 타입",
  texture: "제형",
  scent: "향",
  finish: "마무리감",
  avoid_ingredient: "기피 성분",
  prefer_ingredient: "선호 성분",
};

const VALUE_LABEL: Record<string, string> = {
  dry: "건성",
  oily: "지성",
  combination: "복합성",
  normal: "중성",
  unknown: "적지 않음",
  light: "가벼운 제형",
  moist: "촉촉한 제형",
  rich: "진한 제형",
  none: "무향",
  floral: "꽃 향",
  herbal: "허브 향",
  natural: "자연스러운 마무리",
  matte: "보송한 마무리",
  dewy: "윤기 있는 마무리",
  Fragrance: "향료",
  Alcohol: "알코올",
};

export function valueLabel(value: string): string {
  return ui(VALUE_LABEL[value] ?? value);
}

export const PRODUCT_CATEGORY_LABEL: Record<string, string> = {
  SUNSCREEN: "선크림",
  MOISTURIZER: "수분크림",
  TREATMENT: "트리트먼트",
  EYE_CARE: "아이크림",
  MASK: "마스크팩",
  SERUM: "세럼",
  TONER: "토너",
  CLEANSER: "클렌저",
  SET: "세트",
};

export const CHANGE_OP: Record<string, string> = { REMOVE: "빼기", ADD: "넣기", SET: "바꾸기" };
export const CHANGE_FIELD: Record<string, string> = {
  fullIngredients: "전성분 표기",
  keyIngredients: "주요 성분",
  texture: "제형",
  scent: "향",
  finish: "마무리감",
};

// 경쟁사 값의 출처 표시. dataLabel 이 없으면 "확인 필요"
export function offerLabel(dataLabel?: string | null): string {
  return dataLabel ? (ui(DATA_LABEL[dataLabel] ?? dataLabel)) : ui("확인 필요");
}

// 조건 한 줄. 숫자는 API 가 준 값 그대로 쓴다
export function offerSummary(o: {
  benefitText?: string | null;
  discountUsd?: number | null;
  discountPct?: number | null;
  minOrderUsd?: number | null;
  freeShippingThresholdUsd?: number | null;
  conditionText?: string | null;
}): string {
  const parts: string[] = [];
  if (o.benefitText) parts.push(o.benefitText);
  else if (o.discountUsd != null) parts.push(t(`${usd(o.discountUsd)} 할인`, `${usd(o.discountUsd)} off`));
  else if (o.discountPct != null) parts.push(t(`${o.discountPct}% 할인`, `${o.discountPct}% off`));
  if (o.minOrderUsd != null) parts.push(t(`최소 구매액 ${usd(o.minOrderUsd)}`, `Minimum spend: ${usd(o.minOrderUsd)}`));
  if (o.freeShippingThresholdUsd != null && !(o.benefitText ?? "").includes("무료 배송"))
    parts.push(t(`무료 배송 기준 ${usd(o.freeShippingThresholdUsd)}`, `Free shipping on orders of ${usd(o.freeShippingThresholdUsd)} or more`));
  if (o.conditionText) parts.push(o.conditionText);
  return parts.join(", ") || ui("조건 없음");
}
