// 사전 테스트의 Twin 적합도 평가(샘플 Twin 포함일 수 있음). 수는 모두 서버 값이고 화면은 비율만 반올림한다. 기준: docs/14
import { t, ui } from "@shared/i18n";
import { CRITERION_LABEL, FIT_LABEL, valueLabel } from "../pages/labels";
import type { components } from "../api-types";
import { koText } from "./data-wire";

type S = components["schemas"];
type Result = S["LaunchResult"];
type Reason = { key: string; value: string; count: number };

const LEVELS = ["HIGH", "MEDIUM", "LOW", "CHECK"] as const;
const sampleNote = () => t(
  "조사에 동의한 실제 Twin이 5명 미만이라 샘플 Twin을 포함해 적합도를 평가했어요. 샘플 Twin은 시드로 만든 가상 자료이고, 개인별 설문 응답은 받지 않았어요.",
  "Fewer than 5 real Twins agreed to research, so the fit assessment includes sample Twins. Sample Twins are simulated seed data and did not answer the survey.",
);
const people = (n: number) => t(`${n}명`, `${n} ${n === 1 ? "person" : "people"}`);
const twins = (n: number) => t(`${n}명`, `${n} ${n === 1 ? "Twin" : "Twins"}`);

const count = (r: Result, level: string) => r.verdicts.find((v) => v.level === level)?.count ?? 0;
const share = (r: Result, level: string) => `${Math.round((r.verdicts.find((v) => v.level === level)?.share ?? 0) * 100)}%`;
const reasonText = (r: Reason) => r.key === "budget_usd" ? ui("가격이 예산을 넘음") : `${ui(CRITERION_LABEL[r.key] ?? r.key)} · ${valueLabel(r.value)}`;

function Reasons({ title, items }: { title: string; items: Reason[] }) {
  if (!items.length) return null;
  return <div>
    <h3>{title}</h3>
    <ul className="pt-findings">{items.slice(0, 3).map((r) => <li key={`${r.key}-${r.value}`}>{reasonText(r)} <span className="pt-evidence">{people(r.count)}</span></li>)}</ul>
  </div>;
}

export function FitSummary({ result, plan, round }: { result: Result; plan: S["LaunchPlan"]; round: string }) {
  const { real, sample } = result.twins;
  return <section className="pt-card">
    <h2>{t("Twin 적합도 평가", "Twin fit assessment")} {sample > 0 && <span className="pt-chip">{t("샘플 Twin 포함", "Includes sample Twins")}</span>}</h2>
    <p className="pt-muted">{t(
      `${round} · 평가한 Twin ${result.evaluated}명 · 실제 ${real}명 · 샘플 ${sample}명`,
      `${round} · ${twins(result.evaluated)} assessed · ${real} real · ${sample} sample`,
    )}</p>
    {plan.sampleFallback && <p className="pt-note">{sampleNote()}</p>}
    <table className="pt-table"><thead><tr><th scope="col">평가</th><th scope="col">사람 수</th><th scope="col">비율</th></tr></thead>
      <tbody>{LEVELS.map((lv) => <tr key={lv}><th scope="row">{ui(FIT_LABEL[lv])}</th><td>{people(count(result, lv))}</td><td>{share(result, lv)}</td></tr>)}</tbody>
    </table>
    <Reasons title={t("별로의 이유", "Reasons for poor fit")} items={result.reasons}/>
  </section>;
}

export function FitComparison({ before, after, comparison }: { before: Result | null | undefined; after: Result; comparison: S["LaunchComparison"] | null | undefined }) {
  return <section className="pt-card">
    <h2>{t("원안과 수정안의 Twin 적합도", "Twin fit: original and revised")} {after.twins.sample > 0 && <span className="pt-chip">{t("샘플 Twin 포함", "Includes sample Twins")}</span>}</h2>
    <table className="pt-table"><thead><tr><th scope="col">평가</th><th scope="col">원안</th><th scope="col">수정안</th></tr></thead>
      <tbody>{LEVELS.map((lv) => <tr key={lv}><th scope="row">{ui(FIT_LABEL[lv])}</th><td>{before ? people(count(before, lv)) : "-"}</td><td>{people(count(after, lv))}</td></tr>)}</tbody>
    </table>
    {comparison && <>
      <p>{t(
        `같은 Twin ${comparison.compared}명 가운데 나아진 Twin ${comparison.improved}명 · 그대로인 Twin ${comparison.unchanged}명 · 나빠진 Twin ${comparison.worsened}명`,
        `Of the same ${twins(comparison.compared)}: ${comparison.improved} improved · ${comparison.unchanged} unchanged · ${comparison.worsened} worse`,
      )}</p>
      <Reasons title={ui("풀린 이유")} items={comparison.resolved}/>
      <Reasons title={ui("남은 이유")} items={comparison.remaining}/>
      {comparison.explanation && <p>{koText(comparison.explanation)}</p>}
    </>}
  </section>;
}
