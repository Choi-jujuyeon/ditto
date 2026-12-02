import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 여러 화면이 같이 쓰는 표시 (docs/07 1절). 꾸미지 않고 글자로만 보여 준다.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";

type S = components["schemas"];
export type AiMeta = S["AiMeta"];
export type Criterion = S["Criterion"];

// 서비스 소개와 My Twin 설명 (docs/07 2-1절). 로그인, Twin 만들기, 내 Twin 화면 위에 쓴다
export const SERVICE_INTRO = "나에게 맞는 스킨케어를 골라 주는 추천 서비스";
export const MY_TWIN_TEXT =
  "My Twin은 내 피부와 취향, 써 본 제품을 기억해 두고 상품이 나에게 맞을지 먼저 따져 보는 AI예요";

export const FIT_WORDS: Record<string, string> = { HIGH: "높음", MEDIUM: "보통", LOW: "낮음", CHECK: "확인 필요" };

export const EVIDENCE_WORDS: Record<string, string> = {
  DIRECT_COMBO: "직접 조합 후기",
  SIMILAR_COMBO: "유사 조합 후기",
  PRODUCT_REVIEW: "개별 상품 후기",
  OFFICIAL_INFO: "공식 정보",
  AI_INFERENCE: "AI 추론",
  NONE: "근거 없음",
};

export const CATEGORY_WORDS: Record<string, string> = {
  SUNSCREEN: "선크림",
  MOISTURIZER: "수분크림",
  TREATMENT: "트리트먼트",
  EYE_CARE: "아이케어",
  MASK: "마스크",
  SERUM: "세럼",
  TONER: "토너",
  CLEANSER: "클렌저",
  SET: "세트",
};

export const ORIGIN_WORDS: Record<string, string> = {
  USER_STATED: "직접 말함",
  AI_INFERRED: "AI 추론",
  VALIDATION: "검증에서 고침",
  FEEDBACK: "피드백에서 고침",
};

export const SIGNAL_WORDS: Record<string, string> = {
  FIT_ANXIETY: "맞을지 걱정",
  COMBO_CONCERN: "같이 쓰기 걱정",
  ALREADY_OWNED: "이미 가지고 있음",
  PRICE: "가격",
  MIN_ORDER_SHIPPING: "최소 주문·배송",
  SIZE: "용량",
  OTHER: "그 밖의 이유",
};

/** 상품 자료의 종류. 검색 목록과 추천 카드가 같이 쓴다 */
export function catalogKind(p: { id: string; dataLabel: string }): string {
  if (p.dataLabel === "SAMPLE") return phrase("시연 샘플");
  return p.id.startsWith("prod_kaggle_") ? phrase("2023년 기록") : phrase("미국 판매 옵션");
}

export function priceText(value: number | null, productId: string): string {
  if (value == null) return phrase("가격 미확인");
  const qualifier = productId.startsWith("prod_kaggle_") ? phrase(" (2023년 기록)") : "";
  return (activeLocale() === "en" ? `$${value.toFixed(2)}${qualifier}` : `${value.toFixed(2)}달러${qualifier}`);
}

export function valueText(value: unknown): string {
  if (Array.isArray(value)) return value.map((v) => phrase(CATEGORY_WORDS[String(v)] ?? String(v))).join(", ");
  if (value === null || value === undefined) return "";
  return String(value);
}

/** 샘플 자료 표시 */
export function SampleMark({ label }: { label?: string | null }) {
  return label === "SAMPLE" ? <small> 샘플</small> : null;
}

/** 규칙 처리 표시와 실행 기록 버튼 */
export function AiNote({ ai }: { ai?: AiMeta | null }) {
  if (!ai) return null;
  return (
    <div>
      {ai.mode === "FALLBACK_RULE" && <p>모델 대신 규칙으로 처리했어요.</p>}
      {ai.traceId && <TraceButton traceId={ai.traceId} />}
    </div>
  );
}

export function TraceButton({ traceId }: { traceId: string }) {
  const [open, setOpen] = useState(false);
  const trace = useQuery({
    queryKey: ["trace", traceId],
    queryFn: () => api.request<S["TraceOut"]>(`/traces/${traceId}`),
    enabled: open,
  });
  return (
    <div>
      <button type="button" onClick={() => setOpen(!open)}>
        어떻게 답했나요
      </button>
      {open && trace.isPending && <p>실행 기록을 불러오는 중이에요.</p>}
      {open && trace.isError && <p role="alert">실행 기록을 불러오지 못했어요.</p>}
      {open && trace.data && (
        <ol>
          {trace.data.steps.map((s) => (
            <li key={s.seq}>
              {s.type} · {s.name} · {s.outputSummary} {s.ok ? "" : phrase("(실패 또는 걸러 냄)")}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

/** 기준 한 줄. AI 추론이고 확인 전이면 "확인해 주세요" */
export function CriterionLine({ c }: { c: Criterion }) {
  const pending = !c.confirmed;
  return (
    <span>
      {c.key}: {valueText(c.value)}
      {c.condition ? ` (${c.condition})` : ""} · {phrase(ORIGIN_WORDS[c.origin] ?? c.origin)}
      {c.required ? phrase(" · 필수") : ""}
      {pending ? phrase(" · 확인해 주세요") : ""}
      {c.sourceUtterance ? ` · "${c.sourceUtterance}"` : ""}
    </span>
  );
}

export function errorText(err: unknown): string {
  return err instanceof Error ? err.message : phrase("요청을 처리하지 못했어요.");
}
