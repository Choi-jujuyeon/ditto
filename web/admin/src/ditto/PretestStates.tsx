import { ui, t } from "@shared/i18n";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { PRODUCT_CATEGORY_LABEL, valueLabel } from "../pages/labels";
import type { Launch } from "./pretestApi";
import { testPath } from "./PretestFrame";

export function LoadState({ error, retry }: { error: Error | null; retry: () => void }) {
  if (!error) return <p className="pt-card" role="status">테스트 기록을 불러오는 중이에요.</p>;
  return <section className="pt-card"><p role="alert" className="pt-error">테스트를 불러오지 못했어요. {error.message}</p>
    <div className="pt-actions"><button type="button" className="pt-secondary" onClick={retry}>다시 불러오기</button>
      <Link to="/launch" className="pt-secondary">테스트 이력</Link></div>
  </section>;
}

export function DecisionError({ error }: { error: Error | null }) {
  return error && <p role="alert" className="pt-error">요청을 완료하지 못했어요. 현재 단계를 확인한 뒤 다시 시도해 주세요. {error.message}</p>;
}

export function IngredientCoverage({ result, round }: { result: Launch["result"]; round: string }) {
  if (result?.labelStatus !== "KEY_ONLY") return null;
  return <p className="pt-note">{ui(round)}의 제품 적합도는 입력한 주요 성분으로 판정했어요.
    {result.ingredientUnknown > 0 && t(` 전성분에 기피 성분이 포함돼 있다면 Twin ${result.ingredientUnknown}명의 적합도 판정이 달라질 수 있어요.`, ` If the full label lists ingredients they avoid, fit could change for ${result.ingredientUnknown} Twins.`)}
  </p>;
}

export function AwaitPlan({ id }: { id: string }) {
  return <section className="pt-card"><p>설문 대상 확인 후 테스트를 실행하면 이곳에 결과가 표시돼요.</p>
    <div className="pt-actions"><Link className="pt-primary" to={testPath(2, id)}>설문 대상 확인</Link></div></section>;
}

export function Stat({ label, children }: { label: string; children: ReactNode }) {
  return <div className="pt-stat"><dt>{ui(label)}</dt><dd>{children}</dd></div>;
}

export function Fields({ items }: { items: [string, string | null | undefined, string?][] }) {
  return <dl className="pt-fields">{items.filter(([, v]) => v).map(([label, value, evidence]) =>
    <div key={label}><dt>{ui(label)}</dt><dd>{value}{evidence && <p className="pt-evidence">근거 · {evidence}</p>}</dd></div>)}</dl>;
}

export function Concept({ concept }: { concept: Launch["concept"] }) {
  const scents: Record<string, string> = { unscented: "무향", scented: "향이 있음" };
  return <Fields items={[
    ["제품명", concept.name],
    ["제품군", ui(PRODUCT_CATEGORY_LABEL[concept.category] ?? concept.category)],
    ["제형", concept.texture && valueLabel(concept.texture)],
    ["향", concept.scent && (ui(scents[concept.scent] ?? valueLabel(concept.scent)))],
    ["마무리감", concept.finish && valueLabel(concept.finish)],
    ["주요 성분", concept.keyIngredients?.map(valueLabel).join(", ")],
    ["전성분", concept.fullIngredients],
    ["예상 판매 가격", concept.priceUsd != null && concept.priceUsd > 0 ? t(`${concept.priceUsd.toLocaleString("ko-KR")}달러`, `$${concept.priceUsd.toLocaleString("en-US")}`) : ui("미정")],
    ["용량", concept.volumeMl != null ? `${concept.volumeMl} mL` : undefined],
  ]}/>;
}
