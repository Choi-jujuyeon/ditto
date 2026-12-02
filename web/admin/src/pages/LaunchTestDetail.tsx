import { ui, t } from "@shared/i18n";
// Launch Test 상세 /admin/launch/:id (docs/08 2-2-1절). 위에서 아래로 계획, 시뮬레이션, 근거와 대안, 비교.
// 수는 모두 서버가 센 값이다. 결과는 가상 평가이고, AI가 쓴 설명에는 "AI 작성"을 붙인다. 꾸미지 않는다.
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import {
  ACTION_LABEL,
  CHANGE_FIELD,
  CHANGE_OP,
  CRITERION_LABEL,
  FIT_LABEL,
  LAUNCH_STATUS,
  PRODUCT_CATEGORY_LABEL,
  aiLabel,
  segmentText,
  valueLabel,
} from "./labels";

type LaunchTest = components["schemas"]["LaunchTest"];
type LaunchPlan = components["schemas"]["LaunchPlan"];
type LaunchResult = components["schemas"]["LaunchResult"];
type ConceptChange = components["schemas"]["ConceptChange"];
type ProductConcept = components["schemas"]["ProductConcept"];
type LaunchTrace = components["schemas"]["LaunchTrace"];
type Decision = Omit<components["schemas"]["LaunchDecisionRequest"], "expectedVersion">;
type LaunchComparison = components["schemas"]["LaunchComparison"];
type ReasonCount = components["schemas"]["ReasonCount"];

const STAGE_LABEL: Record<string, string> = { PLAN: "계획", PROPOSAL: "대안", CONFIRM: "비교와 확정" };
const ROUND_WORD = ["", "첫 번째", "두 번째", "세 번째", "네 번째", "다섯 번째"];

function pct(share: number): string {
  return `${Math.round(share * 1000) / 10}%`;
}

function reasonText(key: string, value: string): string {
  if (key === "budget_usd") return ui("가격이 예산을 넘음"); // value 는 over 하나
  return `${ui(CRITERION_LABEL[key] ?? key)}: ${valueLabel(value)}`;
}

function ConceptSummary({ c }: { c: ProductConcept }) {
  return (
    <dl>
      <dt>제품</dt>
      <dd>
        {c.name} ({ui(PRODUCT_CATEGORY_LABEL[c.category] ?? c.category)})
      </dd>
      <dt>제형·향·마무리감</dt>
      <dd>
        {[c.texture, c.scent, c.finish].map((v) => (v ? valueLabel(v) : "-")).join(" / ")}
      </dd>
      <dt>전성분 표기</dt>
      <dd>{c.fullIngredients || "-"}</dd>
      <dt>주요 성분</dt>
      <dd>{c.keyIngredients?.join(", ") || "-"}</dd>
      <dt>가격·용량</dt>
      <dd>
        {c.priceUsd != null ? t(`${c.priceUsd}달러`, `$${c.priceUsd}`) : "-"} / {c.volumeMl != null ? `${c.volumeMl}mL` : "-"}
      </dd>
    </dl>
  );
}

function ResultTable({ r }: { r: LaunchResult }) {
  return (
    <>
      <p>
        평가한 Twin {r.evaluated}명 (실제 사용자 Twin {r.twins.real}명, 샘플 Twin {r.twins.sample}명)
      </p>
      <table>
        <thead>
          <tr>
            <th>평가</th>
            <th>수</th>
            <th>비율</th>
          </tr>
        </thead>
        <tbody>
          {r.verdicts.map((v) => (
            <tr key={v.level}>
              <td>{ui(FIT_LABEL[v.level] ?? v.level)}</td>
              <td>{v.count}</td>
              <td>{pct(v.share)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function PlanSection({ lt, onDecide, pending }: { lt: LaunchTest; onDecide: (d: Decision) => void; pending: boolean }) {
  const [plan, setPlan] = useState<LaunchPlan>(lt.plan);
  useEffect(() => setPlan(lt.plan), [lt.plan]);
  const open = lt.status === "WAITING_PLAN";
  const changed = JSON.stringify(plan) !== JSON.stringify(lt.plan);
  const seg = plan.segment;
  const setSeg = (patch: Partial<LaunchPlan["segment"]>) => setPlan({ ...plan, segment: { ...seg, ...patch } });
  const planAi = lt.ai.task === "plan_launch_test" ? aiLabel(lt.ai.mode) : "";

  return (
    <section aria-labelledby="sec-plan">
      <h2 id="sec-plan">1. 계획</h2>
      <ConceptSummary c={lt.concept} />
      <p>대상: {segmentText(lt.plan.segment)}</p>
      {lt.plan.note && (
        <p>
          {lt.plan.note} {planAi && <small>({planAi})</small>}
        </p>
      )}
      {open && (
        <fieldset>
          <legend>대상 고치기</legend>
          <label>
            국가 <input size={4} value={seg.country ?? ""} onChange={(e) => setSeg({ country: e.target.value || null })} />
          </label>{" "}
          <label>
            종류{" "}
            <select
              value={seg.category ?? ""}
              onChange={(e) => setSeg({ category: (e.target.value || null) as LaunchPlan["segment"]["category"] })}
            >
              <option value="">전체</option>
              {Object.entries(PRODUCT_CATEGORY_LABEL).map(([k, v]) => (
                <option key={k} value={k}>
                  {ui(v)}
                </option>
              ))}
            </select>
          </label>{" "}
          <label>
            첫 구매 고객{" "}
            <select
              value={seg.firstTimeBuyer == null ? "" : String(seg.firstTimeBuyer)}
              onChange={(e) => setSeg({ firstTimeBuyer: e.target.value === "" ? null : e.target.value === "true" })}
            >
              <option value="">상관없음</option>
              <option value="true">첫 구매 고객만</option>
              <option value="false">첫 구매 고객 빼기</option>
            </select>
          </label>
        </fieldset>
      )}
      <h3>반영할 트렌드 항목</h3>
      {plan.trendItems.length === 0 ? (
        <p>콘셉트와 겹치는 트렌드 항목이 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>반영</th>
              <th>기준</th>
              <th>그 기준을 가진 사람</th>
            </tr>
          </thead>
          <tbody>
            {plan.trendItems.map((item, i) => (
              <tr key={`${item.key}:${item.value}`}>
                <td>
                  <input
                    type="checkbox"
                    aria-label={reasonText(item.key, item.value)}
                    checked={item.selected}
                    disabled={!open}
                    onChange={(e) => {
                      const items = plan.trendItems.slice();
                      items[i] = { ...item, selected: e.target.checked };
                      setPlan({ ...plan, trendItems: items });
                    }}
                  />
                </td>
                <td>{reasonText(item.key, item.value)}</td>
                <td>{item.count}명</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {open && (
        <p>
          {!changed && (
            <button type="button" disabled={pending} onClick={() => onDecide({ stage: "PLAN", action: "APPROVE" })}>
              승인
            </button>
          )}
          {changed && (
            <>
              <button
                type="button"
                disabled={pending}
                onClick={() => onDecide({ stage: "PLAN", action: "REVISE", plan })}
              >
                고친 계획으로 승인
              </button>{" "}
              <button type="button" disabled={pending} onClick={() => setPlan(lt.plan)}>
                고친 것 되돌리기
              </button>
            </>
          )}
        </p>
      )}
    </section>
  );
}

function SimulationSection({ r, concept }: { r: LaunchResult; concept: ProductConcept }) {
  const navigate = useNavigate();
  return (
    <section aria-labelledby="sec-sim">
      <h2 id="sec-sim">2. 시뮬레이션 — 가상 평가</h2>
      <p>시드의 샘플 Twin이 섞인 가상 평가입니다. 실제 판매 반응이 아닙니다.</p>
      {r.labelStatus === "KEY_ONLY" && (
        <p>
          {t(`확인 필요: 전성분 표기가 없어 적은 성분만으로 평가했습니다. 전성분에 기피 성분이 들어가면 Twin ${r.ingredientUnknown.toLocaleString("ko-KR")}명의 결과가 달라집니다.`,
             `Only the listed ingredients were assessed. If the full label includes an ingredient they avoid, the assessment could change for ${r.ingredientUnknown.toLocaleString("en-US")} Twins.`)}{" "}
          <button type="button" onClick={() => navigate("/launch", { state: { concept } })}>
            전성분을 넣어 새 테스트 만들기
          </button>
        </p>
      )}
      <ResultTable r={r} />
      <h3>피부 타입별 별로 수</h3>
      <table>
        <thead>
          <tr>
            <th>피부 타입</th>
            <th>평가</th>
            <th>별로</th>
          </tr>
        </thead>
        <tbody>
          {r.bySkinType.map((s) => (
            <tr key={s.skinType}>
              <td>{valueLabel(s.skinType)}</td>
              <td>{s.evaluated}</td>
              <td>{s.low}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function ProposalSection({ lt, onDecide, pending }: { lt: LaunchTest; onDecide: (d: Decision) => void; pending: boolean }) {
  const r = lt.result!;
  const proposal = lt.proposal!;
  const open = lt.status === "WAITING_PROPOSAL";
  const [changes, setChanges] = useState<(ConceptChange & { keep: boolean })[]>([]);
  const [note, setNote] = useState("");
  useEffect(() => {
    setChanges(proposal.changes.map((c) => ({ ...c, keep: true })));
    setNote("");
  }, [proposal]);
  const edited = changes.some((c, i) => !c.keep || c.value !== proposal.changes[i]?.value);
  const reasons = [...r.reasons].sort((a, b) => Number(b.ingredient) - Number(a.ingredient) || b.count - a.count);
  const explainAi = lt.ai.task === "explain_launch_result" ? aiLabel(lt.ai.mode) : "";

  return (
    <section aria-labelledby="sec-proposal">
      <h2 id="sec-proposal">3. 근거와 대안</h2>
      <h3>별로로 평가한 이유별 사람 수 (성분 이유 먼저)</h3>
      {reasons.length === 0 ? (
        <p>별로로 평가한 Twin이 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>이유</th>
              <th>사람 수</th>
            </tr>
          </thead>
          <tbody>
            {reasons.map((x) => (
              <tr key={`${x.key}:${x.value}`}>
                <td>{reasonText(x.key, x.value)}</td>
                <td>{x.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p>한 사람이 여러 이유를 가질 수 있어 합이 별로 수보다 클 수 있어요.</p>
      <h3>
        {ui(ROUND_WORD[proposal.round] ?? `${proposal.round}번째`)} 대안 {explainAi && <small>({explainAi})</small>}
      </h3>
      <p>{proposal.explanation}</p>
      {changes.length === 0 ? (
        <p>낼 수 있는 변경이 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>적용</th>
              <th>변경</th>
              <th>값</th>
              <th>풀려는 이유</th>
              <th>사람 수</th>
            </tr>
          </thead>
          <tbody>
            {changes.map((c, i) => (
              <tr key={c.id}>
                <td>
                  <input
                    type="checkbox"
                    aria-label={t(`${c.value} 적용`, `Apply ${c.value}`)}
                    checked={c.keep}
                    disabled={!open}
                    onChange={(e) => setChanges(changes.map((x, j) => (j === i ? { ...x, keep: e.target.checked } : x)))}
                  />
                </td>
                <td>
                  {ui(CHANGE_FIELD[c.field] ?? c.field)} {ui(CHANGE_OP[c.op] ?? c.op)}
                  {c.op === "REMOVE" && (c.field === "fullIngredients" || c.field === "keyIngredients") &&
                    <small>{t("전성분과 주요 성분에서 함께 제거해요.", "Removes this ingredient from both ingredient lists.")}</small>}
                </td>
                <td>
                  {open && c.op !== "REMOVE" ? (
                    <input
                      value={c.value}
                      aria-label="변경 값"
                      onChange={(e) => setChanges(changes.map((x, j) => (j === i ? { ...x, value: e.target.value } : x)))}
                    />
                  ) : (
                    valueLabel(c.value)
                  )}
                </td>
                <td>{reasonText(c.because.key, c.because.value)}</td>
                <td>{c.because.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {open && (
        <div>
          <p>
            {!edited ? (
              <button
                type="button"
                disabled={pending}
                onClick={() => onDecide({ stage: "PROPOSAL", action: "APPROVE" })}
              >
                대안 승인
              </button>
            ) : (
              <button
                type="button"
                disabled={pending}
                onClick={() =>
                  onDecide({
                    stage: "PROPOSAL",
                    action: "REVISE",
                    changes: changes.filter((c) => c.keep).map(({ keep: _keep, ...c }) => c),
                  })
                }
              >
                고친 대안으로 승인
              </button>
            )}
          </p>
          <p>
            <label htmlFor="proposal-note">반려 사유(필수)</label>
            <br />
            <textarea id="proposal-note" rows={2} cols={80} value={note} onChange={(e) => setNote(e.target.value)} />
            <br />
            <button
              type="button"
              disabled={pending || !note.trim()}
              onClick={() => onDecide({ stage: "PROPOSAL", action: "REJECT", note: note.trim() })}
            >
              반려하고 다른 대안 받기
            </button>
          </p>
        </div>
      )}
    </section>
  );
}

// 성분 이유 먼저. 같은 묶음 안에서는 서버가 준 순서(사람 수가 많은 순) 그대로.
function ingredientFirst(rows: ReasonCount[]): ReasonCount[] {
  const ing = (k: string) => k === "avoid_ingredient" || k === "prefer_ingredient";
  return [...rows.filter((r) => ing(r.key)), ...rows.filter((r) => !ing(r.key))];
}

function ReasonList({ title, rows, empty }: { title: string; rows: ReasonCount[]; empty: string }) {
  return (
    <>
      <h4>{title}</h4>
      {rows.length === 0 ? (
        <p>{empty}</p>
      ) : (
        <ul>
          {ingredientFirst(rows).map((r) => (
            <li key={`${r.key}:${r.value}`}>
              {reasonText(r.key, r.value)} — {r.count}명
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function ComparisonView({ c }: { c: LaunchComparison }) {
  const ai = aiLabel(c.explanationMode);
  return (
    <div>
      <h3>같은 Twin으로 본 변화 — 가상 평가</h3>
      <p>
        비교한 Twin {c.compared}명
        {c.evaluatedBefore != null && t(` (원안을 처음 평가할 때는 ${c.evaluatedBefore}명)`, ` (${c.evaluatedBefore} Twins assessed the original concept)`)}. 나아진 사람 {c.improved}명,
        그대로 {c.unchanged}명, 나빠진 사람 {c.worsened}명
        {c.unknown > 0 && t(`, 판단 불가 ${c.unknown}명`, `, ${c.unknown} unable to assess`)}.
      </p>
      <p>
        별로: {c.lowBefore}명 → {c.lowAfter}명
      </p>
      <ReasonList title="풀린 이유" rows={c.resolved} empty="풀린 이유가 없습니다." />
      <ReasonList title="남은 이유" rows={c.remaining} empty="남은 이유가 없습니다." />
      {c.introduced.length > 0 && <ReasonList title="새로 생긴 이유" rows={c.introduced} empty="" />}
      <p>
        {c.explanation} {ai && <small>({ai})</small>}
      </p>
    </div>
  );
}

function CompareSection({ lt, onDecide, pending }: { lt: LaunchTest; onDecide: (d: Decision) => void; pending: boolean }) {
  const navigate = useNavigate();
  const [note, setNote] = useState("");
  const before = lt.result!;
  const after = lt.revisedResult!;
  const low = (r: LaunchResult) => r.verdicts.find((v) => v.level === "LOW")?.count ?? 0;
  const open = lt.status === "WAITING_CONFIRM";
  const goal = t(`미국 온라인몰에서 ${lt.revisedConcept?.name ?? lt.concept.name}을 처음 구매하는 소비자의 구매 불안을 줄이고, 경쟁 제품과 차별화된 출시 구성과 프로모션을 정해 줘.`, `Help first-time shoppers feel confident buying ${lt.revisedConcept?.name ?? lt.concept.name} from our US online store. Recommend a launch offer and promotion that set it apart.`);
  return (
    <section aria-labelledby="sec-compare">
      <h2 id="sec-compare">4. 비교 — 가상 평가</h2>
      <table>
        <thead>
          <tr>
            <th>평가</th>
            <th>원안</th>
            <th>수정안</th>
          </tr>
        </thead>
        <tbody>
          {before.verdicts.map((v) => (
            <tr key={v.level}>
              <td>{ui(FIT_LABEL[v.level] ?? v.level)}</td>
              <td>
                {v.count} ({pct(v.share)})
              </td>
              <td>
                {after.verdicts.find((x) => x.level === v.level)?.count ?? 0} (
                {pct(after.verdicts.find((x) => x.level === v.level)?.share ?? 0)})
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        별로 수: {low(before)}명 → {low(after)}명 (평가한 Twin {after.evaluated}명, 샘플 Twin {after.twins.sample}명)
      </p>
      {lt.comparison && <ComparisonView c={lt.comparison} />}
      {lt.revisedConcept && (
        <>
          <h3>수정안</h3>
          <ConceptSummary c={lt.revisedConcept} />
        </>
      )}
      {open && (
        <div>
          <button type="button" disabled={pending} onClick={() => onDecide({ stage: "CONFIRM", action: "APPROVE" })}>
            확정
          </button>
          <p>
            <label htmlFor="confirm-note">반려 사유(필수)</label>
            <br />
            <textarea id="confirm-note" rows={2} cols={80} value={note} onChange={(e) => setNote(e.target.value)} />
            <br />
            <button
              type="button"
              disabled={pending || !note.trim()}
              onClick={() => onDecide({ stage: "CONFIRM", action: "REJECT", note: note.trim() })}
            >
              반려하고 다른 대안 받기
            </button>
          </p>
        </div>
      )}
      {lt.status === "CONFIRMED" && (
        <button type="button" onClick={() => navigate("/lab", { state: { goal } })}>
          이 제품으로 출시 구성 실험 시작
        </button>
      )}
    </section>
  );
}

function TraceView({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  const trace = useQuery({
    queryKey: ["launch-trace", id],
    queryFn: () => api.request<LaunchTrace>(`/admin/launch-tests/${id}/trace`),
    enabled: open,
  });
  return (
    <section>
      <button type="button" onClick={() => setOpen(!open)}>
        {open ? ui("에이전트가 한 일 접기") : ui("에이전트가 한 일")}
      </button>
      {open && trace.isPending && <p>불러오는 중이에요.</p>}
      {open && trace.isError && <p role="alert">실행 기록을 불러오지 못했어요.</p>}
      {open && trace.data && trace.data.traces.length === 0 && <p>아직 실행 기록이 없어요.</p>}
      {open &&
        trace.data?.traces.map((t, i) => (
          <div key={i}>
            <h3>{ui(STAGE_LABEL[t.stage] ?? t.stage)}</h3>
            <ol>
              {t.steps.map((s) => (
                <li key={s.seq}>
                  {s.type} {s.name}: {s.outputSummary} {s.ok ? "" : ui("(실패 또는 걸러 냄)")}
                </li>
              ))}
            </ol>
          </div>
        ))}
    </section>
  );
}

export default function LaunchTestDetail() {
  const { id = "" } = useParams();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["launch-test", id], queryFn: () => api.request<LaunchTest>(`/admin/launch-tests/${id}`) });
  const decide = useMutation({
    mutationFn: (body: components["schemas"]["LaunchDecisionRequest"]) =>
      api.request<LaunchTest>(`/admin/launch-tests/${id}/decision`, { body }),
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        return queryClient.invalidateQueries({ queryKey: ["launch-test", id] });
      }
    },
    onSuccess: (lt) => {
      queryClient.setQueryData(["launch-test", id], lt);
      queryClient.invalidateQueries({ queryKey: ["launch-tests"] });
      queryClient.invalidateQueries({ queryKey: ["launch-trace", id] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  if (query.isPending) return <p>불러오는 중이에요.</p>;
  if (query.isError)
    return (
      <p role="alert">
        테스트를 불러오지 못했어요. <Link to="/launch">목록으로</Link>
      </p>
    );
  const lt = query.data;
  const submitDecision = (d: Decision) => decide.mutate({ ...d, expectedVersion: lt.decisions.length });
  const pending = decide.isPending;
  const err = decide.error instanceof ApiError ? decide.error.message : ui("결정을 보내지 못했어요. 다시 시도해 주세요.");

  return (
    <section>
      <p>
        <Link to="/launch">Launch Test 목록</Link>
      </p>
      <h1>{lt.title}</h1>
      <p>
        상태: {ui(LAUNCH_STATUS[lt.status] ?? lt.status)}. 가상 평가이며 콘셉트는 가상 변경안으로 다룹니다.
      </p>
      <PlanSection key={lt.decisions.length} lt={lt} onDecide={submitDecision} pending={pending} />
      {lt.result && <SimulationSection r={lt.result} concept={lt.concept} />}
      {lt.result && lt.proposal && <ProposalSection key={lt.decisions.length} lt={lt} onDecide={submitDecision} pending={pending} />}
      {lt.result && lt.revisedResult && <CompareSection key={lt.decisions.length} lt={lt} onDecide={submitDecision} pending={pending} />}
      {pending && <p>평가하는 중이에요.</p>}
      {decide.isError && <p role="alert">{err}</p>}
      {lt.decisions.length > 0 && (
        <>
          <h2>결정 기록</h2>
          <ul>
            {lt.decisions.map((d, i) => (
              <li key={i}>
                {ui(STAGE_LABEL[d.stage] ?? d.stage)} {ui(ACTION_LABEL[d.action] ?? d.action)}
                {d.note ? ` — ${d.note}` : ""} ({new Date(d.at).toLocaleString(t("ko-KR", "en-US"))})
              </li>
            ))}
          </ul>
        </>
      )}
      <TraceView id={lt.id} />
    </section>
  );
}
