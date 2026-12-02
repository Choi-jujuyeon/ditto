import { ui, t } from "@shared/i18n";
// Quality /admin/quality (docs/08 2-8절). AI가 얼마나 맞히는지를 규칙 기준선과 나란히 보여 준다.
// 모델 값이 없으면 "아직 재지 않음". 정답을 사람이 확인하지 않았으면 "정답 검토 전". 꾸미지 않는다.
import { Fragment } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";

type Quality = components["schemas"]["Quality"];
type EvalItem = components["schemas"]["EvalItem"];
type EvalMiss = components["schemas"]["EvalMiss"];

const NOT_MEASURED = "아직 재지 않음";

function when(iso: string | null | undefined): string {
  if (!iso) return "-";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString(t("ko-KR", "en-US"));
}

function show(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value) && value.length === 0) return ui("(없음)");
  return JSON.stringify(value);
}

function correct(n: number | null | undefined, total: number): string {
  return n === null || n === undefined ? ui(NOT_MEASURED) : `${n} / ${total}`;
}

function MissTable({ title, misses }: { title: string; misses: EvalMiss[] }) {
  return (
    <details>
      <summary>
        {title} {misses.length}개
      </summary>
      {misses.length === 0 ? (
        <p>틀린 문장이 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>문장</th>
              <th>정답(초안)</th>
              <th>나온 값</th>
              <th>메모</th>
            </tr>
          </thead>
          <tbody>
            {misses.map((m, i) => (
              <tr key={i}>
                <td>{m.text}</td>
                <td>{show(m.expected)}</td>
                <td>{show(m.got)}</td>
                <td>
                  {[m.tags?.includes("trap") ? ui("함정 문장") : "", m.note ?? ""].filter(Boolean).join(", ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </details>
  );
}

function EvalMisses({ item }: { item: EvalItem }) {
  return (
    <section>
      <h3>{item.label} — 틀린 문장 보기</h3>
      <MissTable title="규칙이 틀린 문장" misses={item.misses.rule} />
      {item.misses.model ? (
        <MissTable title="모델이 틀린 문장" misses={item.misses.model} />
      ) : (
        <p>모델: {ui(NOT_MEASURED)}</p>
      )}
    </section>
  );
}

export default function QualityPage() {
  const q = useQuery({ queryKey: ["quality"], queryFn: () => api.request<Quality>("/admin/quality") });
  if (q.isPending) return <p>불러오는 중이에요.</p>;
  if (q.isError) return <p role="alert">품질 기록을 불러오지 못했어요.</p>;
  const d = q.data;
  const tv = d.twinValidation;

  return (
    <section>
      <h1>Quality</h1>

      <h2>AI 평가</h2>
      {!d.resultsFound && <p>평가 결과 파일이 없어요. eval/run.py를 규칙 모드로 한 번 돌려 주세요.</p>}
      {d.evals.length > 0 && !d.labelsReviewed && (
        <p role="note">정답 검토 전: 평가 정답은 초안이고 사람이 아직 모두 확인하지 않았어요.</p>
      )}
      <p>{d.modelName ? t(`잰 모델: ${d.modelName}`, `Model tested: ${d.modelName}`) : t(`모델: ${ui(NOT_MEASURED)}`, `Model: ${ui(NOT_MEASURED)}`)}</p>
      {d.evals.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>작업</th>
              <th>문장 수</th>
              <th>모델이 맞힌 수</th>
              <th>규칙이 맞힌 수</th>
              <th>잰 시각</th>
              <th>정답</th>
            </tr>
          </thead>
          <tbody>
            {d.evals.map((e) => (
              <Fragment key={e.task}>
                <tr>
                  <td>{e.label}</td>
                  <td>{e.total}</td>
                  <td>
                    {correct(e.modelCorrect, e.total)}
                    {e.modelFallbackCount ? t(` (규칙으로 처리 ${e.modelFallbackCount}건은 틀린 것으로 셈)`, ` (${e.modelFallbackCount} rule-based fallbacks scored as incorrect)`) : ""}
                  </td>
                  <td>{correct(e.ruleCorrect, e.total)}</td>
                  <td>
                    {when(e.ranAt)}
                    {e.modelRanAt ? t(` (모델 ${when(e.modelRanAt)})`, ` (model run: ${when(e.modelRanAt)})`) : ""}
                  </td>
                  <td>{e.labelsReviewed ? ui("확인됨") : t(`정답 검토 전 (확인 ${e.reviewedCount} / ${e.total})`, `Expected results under review (${e.reviewedCount} of ${e.total} confirmed)`)}</td>
                </tr>
                {e.breakdown.map((b) => (
                  <tr key={`${e.task}-${b.key}`}>
                    <td>└ {b.label}</td>
                    <td>{b.total}</td>
                    <td>{correct(b.modelCorrect, b.total)}</td>
                    <td>{correct(b.ruleCorrect, b.total)}</td>
                    <td></td>
                    <td></td>
                  </tr>
                ))}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}
      {d.notMeasured.length > 0 && (
        <ul>
          {d.notMeasured.map((n) => (
            <li key={n.task}>
              {n.label}: {ui(NOT_MEASURED)}. {n.reason}
            </li>
          ))}
        </ul>
      )}
      {d.evals.map((e) => (
        <EvalMisses key={e.task} item={e} />
      ))}

      <h2>Twin 검증</h2>
      {tv.participants === 0 ? (
        <p>아직 검증에 답한 사람이 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>참여자 수</th>
              <th>문항 수</th>
              <th>보정 일치</th>
              <th>재검증 일치</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>{tv.participants}</td>
              <td>{tv.calibration.total + tv.holdout.total}</td>
              <td>
                {tv.calibration.match} / {tv.calibration.total}
              </td>
              <td>
                {tv.holdout.match} / {tv.holdout.total}
              </td>
            </tr>
          </tbody>
        </table>
      )}

      <h2>인용문 대조</h2>
      {d.quoteChecks.total === 0 ? (
        <p>아직 대조한 인용이 없어요. 모델이 쓴 인용만 대조해요.</p>
      ) : (
        <p>
          대조한 인용 {d.quoteChecks.total}건 중 {d.quoteChecks.verified}건이 원문과 같았어요.
        </p>
      )}

      <h2>작업별 호출</h2>
      {d.llmCalls.length === 0 ? (
        <p>아직 호출 기록이 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>작업</th>
              <th>호출 수</th>
              <th>규칙으로 처리</th>
              <th>평균 걸린 시간(ms)</th>
            </tr>
          </thead>
          <tbody>
            {d.llmCalls.map((c) => (
              <tr key={c.task}>
                <td>{c.task}</td>
                <td>{c.calls}</td>
                <td>{c.fallbackCount}</td>
                <td>{c.avgLatencyMs}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
