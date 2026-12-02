import { ui, t } from "@shared/i18n";
// 미션 상세 /admin/lab/:missionId (docs/08 2-4절).
// 왼쪽에 9단계 진행 줄, 오른쪽에 고른 단계의 내용과 결정 영역. 2초마다 다시 읽는다.
// 결정 버튼은 allowedActions 에 있는 것만 보인다. 반려는 사유가 필수다.
/* eslint-disable @typescript-eslint/no-explicit-any */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import {
  ACTION_LABEL,
  CATEGORY_LABEL,
  DATA_LABEL,
  MISSION_STATUS,
  STEP_STATUS,
  aiLabel,
  segmentText,
  stepTitle,
  usd,
} from "./labels";

type Mission = components["schemas"]["Mission"];
type MissionStep = components["schemas"]["MissionStep"];
type MissionTrace = components["schemas"]["MissionTrace"];
type Experiment = components["schemas"]["Experiment"];
type Obj = { [key: string]: any };

const PLAN_STALE: Record<string, number[]> = {
  segment: [2, 4, 5, 6],
  competitorIds: [3, 6],
  strategyTypes: [4, 5, 6],
  panelFilters: [4, 5, 6],
  assumptions: [6, 8],
};

function errorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 409) return ui("지금 상태에서는 할 수 없는 결정이에요. 화면을 다시 확인해 주세요.");
    if (err.status === 422) return err.message || ui("입력을 확인해 주세요.");
  }
  return ui("처리하지 못했어요. 잠시 뒤 다시 시도해 주세요.");
}

// ---------------------------------------------------------------- 출력 화면

function Strategies({ items }: { items: Obj[] }) {
  return (
    <ul>
      {items.map((s) => (
        <li key={s.id}>
          <strong>{s.label}안</strong> {s.composition} · {s.benefitText} · 판매가 {usd(s.priceUsd)} · 건당 부담{" "}
          {usd(s.promoCostUsd)} (코드 계산)
          {s.targetRule && <> · 대상 {segmentText(s.targetRule)}</>}
          {s.quantityCap != null && <> · 수량 상한 {s.quantityCap}</>}
          {s.estimatedMonthlyUnits != null && <> · 예상 월 수량 {s.estimatedMonthlyUnits}</>}
          <br />
          <small>근거 문장: {s.rationale}</small>
          {s.evidence?.length > 0 && (
            <ul>
              {s.evidence.map((e: Obj, i: number) => (
                <li key={i}>
                  {e.kind === "SIGNALS" ? ui("실제 기록") : e.kind === "COMPETITOR" ? ui("경쟁 채널") : ui("가상 선택")}: {e.text}
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  );
}

function Simulation({ sim }: { sim: Obj }) {
  return (
    <section aria-label="가상 선택">
      <h4>
        {sim.label} (라운드 {sim.round})
      </h4>
      <p>
        패널 {sim.panel.size}명: 실제 Twin {sim.panel.realValidated}명, 시연용 페르소나 {sim.panel.demoPersona}명.
        미국 소비자 전체의 반응으로 보지 않습니다.
      </p>
      <ul>
        {sim.results.map((r: Obj) => (
          <li key={r.label}>
            {r.label === "NONE" ? ui("구매하지 않음") : t(`${r.label}안`, `Option ${r.label}`)}: {r.count}명 ({Math.round(r.share * 100)}%)
            {r.topReasons.length > 0 && <> · 이유: {r.topReasons.join(" / ")}</>}
          </li>
        ))}
      </ul>
      <p>유형별 선택</p>
      <ul>
        {sim.byType.map((group: Obj) => (
          <li key={group.type}>
            {ui(group.type)}:{" "}
            {Object.entries(group.choices)
              .map(([k, v]) => t(`${k === "NONE" ? "구매 안 함" : k} ${v}`, `${k === "NONE" ? "No purchase" : k}: ${v}`))
              .join(", ")}
          </li>
        ))}
      </ul>
    </section>
  );
}

function PlanView({ out, ai }: { out: Obj; ai?: string }) {
  const p = out.plan;
  return (
    <div>
      <p>
        <small>{aiLabel(ai)}</small>
      </p>
      <p>목표: {p.objective}</p>
      <p>대상 조건: {segmentText(p.segment)}</p>
      <p>볼 기록: {p.records.join(", ")}</p>
      <p>경쟁 채널: {p.competitorIds.join(", ")}</p>
      <p>출시 구성안 유형: {p.strategyTypes.join(", ")}</p>
      <p>패널 조건: {segmentText(p.panelFilters)}</p>
      <p>월 첫 구매자 수: {p.assumptions.monthlyFirstTimeBuyers} (가정)</p>
      <ol>
        {p.steps.map((s: Obj) => (
          <li key={s.stepNo}>
            {stepTitle(s.title)} ({s.tools.join(", ")})
          </li>
        ))}
      </ol>
      {out.notes?.length > 0 && (
        <ul>
          {out.notes.map((n: string, i: number) => (
            <li key={i}>{n}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function InsightView({ out, ai }: { out: Obj; ai?: string }) {
  return (
    <div>
      <p>
        분모(실제 기록):{" "}
        {out.previousDenominator != null && out.previousDenominator !== out.denominator
          ? t(`${out.previousDenominator}명 → ${out.denominator}명`, `${out.previousDenominator} → ${out.denominator}`)
          : t(`${out.denominator}명`, `${out.denominator}`)}{" "}
        · 대상 {segmentText(out.segment)} · 샘플 {out.dataLabels.sample}건, 실제 {out.dataLabels.real}건
      </p>
      {out.denominator === 0 && <p>조건에 맞는 기록이 없어요.</p>}
      <ul>
        {out.byCategory.map((c: Obj) => (
          <li key={c.category}>
            {ui(CATEGORY_LABEL[c.category] ?? c.category)}: {c.count}명 ({Math.round(c.share * 100)}%)
            <details>
              <summary>원문 보기</summary>
              <ul>
                {c.sampleQuotes.map((q: string, i: number) => (
                  <li key={i}>{q}</li>
                ))}
              </ul>
            </details>
          </li>
        ))}
      </ul>
      <p>
        루틴: 수분크림 보유 {out.routine.ownsMoisturizer}명, 선크림 전에 기초 제품을 덧바름 {out.routine.layersBeforeSunscreen}명
      </p>
      <p>
        비교 대상 언급:{" "}
        {out.competitorMentions.map((m: Obj) => t(`${m.name} ${m.count}명`, `${m.name}: ${m.count} people`)).join(", ") || ui("없음")}
      </p>
      <p>
        지난주와 이번 주:{" "}
        {out.weeklyDelta
          .map((w: Obj) => `${ui(CATEGORY_LABEL[w.category] ?? w.category)} ${w.lastWeek}→${w.thisWeek}`)
          .join(", ") || ui("없음")}
      </p>
      <h4>인사이트 ({aiLabel(ai)})</h4>
      <ul>
        {out.insights.map((ins: Obj, i: number) => (
          <li key={i}>
            {ins.text} <small>근거: {ins.supportingCounts.map((s: Obj) => `${s.label} ${s.value}`).join(", ")}</small>
          </li>
        ))}
      </ul>
    </div>
  );
}

function OfferRow({ o }: { o: Obj }) {
  return (
    <tr>
      <td>{o.competitorName}</td>
      <td>{o.offerType}</td>
      <td>{o.benefitText ?? "-"}</td>
      <td>{o.minOrderUsd != null ? usd(o.minOrderUsd) : "-"}</td>
      <td>{o.freeShippingThresholdUsd != null ? usd(o.freeShippingThresholdUsd) : "-"}</td>
      <td>{o.conditionText ?? "-"}</td>
      <td>{o.singleItemGap ? t(`${usd(o.singleItemGap.shortOfMinOrderUsd)} 모자람`, `${usd(o.singleItemGap.shortOfMinOrderUsd)} short of the minimum`) : "-"}</td>
      <td>{o.checkedAt ?? "-"}</td>
      <td>{o.dataLabel ? ui(DATA_LABEL[o.dataLabel]) : ui("확인 필요")}</td>
      <td>
        <details>
          <summary>원문</summary>
          {Object.entries(o.sourceQuotes as Obj).map(([k, v]) => (
            <p key={k}>
              {k}: {String(v)} {o.quotesVerified?.[k] ? ui("(원문 확인)") : ui("(확인 필요)")}
            </p>
          ))}
          <p>{o.sourceUrl}</p>
        </details>
      </td>
    </tr>
  );
}

function MarketView({ out, ai }: { out: Obj; ai?: string }) {
  return (
    <div>
      <table>
        <thead>
          <tr>
            <th>판매 채널</th>
            <th>종류</th>
            <th>혜택</th>
            <th>최소 구매액</th>
            <th>무료 배송</th>
            <th>조건</th>
            <th>선크림 하나만 살 때</th>
            <th>확인 일자</th>
            <th>출처 표시</th>
            <th>인용</th>
          </tr>
        </thead>
        <tbody>
          {[...out.own, ...out.offers].map((o: Obj) => (
            <OfferRow key={o.id} o={o} />
          ))}
        </tbody>
      </table>
      {out.unverifiedCompetitors.length > 0 && <p>확인 필요: {out.unverifiedCompetitors.join(", ")}</p>}
      <h4>관찰 ({aiLabel(ai)})</h4>
      <ul>
        {out.observations.map((o: Obj, i: number) => (
          <li key={i}>{o.text}</li>
        ))}
      </ul>
    </div>
  );
}

function CostView({ out, ai, strategies }: { out: Obj; ai?: string; strategies: Obj[] }) {
  const label = (id: string) => strategies.find((s) => s.id === id)?.label ?? id;
  return (
    <div>
      <table>
        <thead>
          <tr>
            <th>출시 구성안</th>
            <th>건당 부담</th>
            <th>예상 월 수량</th>
            <th>예상 월 비용</th>
            <th>가상 선택 수</th>
            <th>차별점</th>
          </tr>
        </thead>
        <tbody>
          {out.comparison.map((c: Obj) => (
            <tr key={c.strategyId}>
              <td>{c.label}안</td>
              <td>{usd(c.promoCostUsd)}</td>
              <td>{c.estimatedMonthlyUnits}</td>
              <td>{usd(c.estimatedMonthlyCostUsd)}</td>
              <td>{c.panelChoiceCount}</td>
              <td>{c.differentiation}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        추천({aiLabel(ai)}): {label(out.recommendedStrategyId)}안 · {out.reason}
      </p>
      <ul>
        {out.evidence.map((e: Obj, i: number) => (
          <li key={i}>
            {e.kind === "SIGNALS" ? ui("실제 기록") : e.kind === "COMPETITOR" ? ui("경쟁 채널") : ui("가상 선택")}: {e.text}
          </li>
        ))}
      </ul>
    </div>
  );
}

function RevisionView({ out, ai }: { out: Obj; ai?: string }) {
  return (
    <div>
      <p>반려 사유: {out.rejectReason}</p>
      <p>뽑아낸 제약 ({aiLabel(ai)}):</p>
      <ul>
        {out.constraints.map((c: Obj, i: number) => (
          <li key={i}>
            {c.type} {c.value != null ? c.value : ""} · {c.text}
          </li>
        ))}
      </ul>
      <p>바뀐 점</p>
      <ul>
        {out.changes.map((c: string, i: number) => (
          <li key={i}>{c}</li>
        ))}
      </ul>
      <Strategies items={[out.revisedStrategy]} />
      <p>
        예상 월 수량 {out.feasibility.estimatedMonthlyUnits} ·{" "}
        {out.feasibility.withinLimit ? ui("상한 안에 들어옴") : ui("상한을 넘음. 대상을 더 좁히거나 상한을 고쳐야 해요")}
      </p>
      <Simulation sim={out.simulation} />
    </div>
  );
}

function FinalView({ out }: { out: Obj }) {
  return (
    <div>
      <Strategies items={[out.strategy]} />
      <p>대상 조건: {segmentText(out.targetRule)}</p>
      <p>수량 상한: {out.quantityCap ?? ui("없음")}</p>
      <p>대상 사용자 수: {out.eligibleUsers}명 (실험 참여 동의가 있는 사용자)</p>
      <p>Twin 규칙: {out.twinRule}</p>
      <p>이후 계획: {out.followUpPlan}</p>
    </div>
  );
}

function RolloutView({ out }: { out: Obj }) {
  const exp = useQuery({
    queryKey: ["experiment", out.experimentId],
    queryFn: () => api.request<Experiment>(`/admin/experiments/${out.experimentId}`),
    refetchInterval: 2000,
  });
  if (exp.isPending) return <p>불러오는 중이에요.</p>;
  if (exp.isError) return <p role="alert">실험을 불러오지 못했어요.</p>;
  const c = exp.data.counts;
  return (
    <div>
      <p>
        <Link to={`/experiments/${exp.data.id}`}>{exp.data.title}</Link>
      </p>
      <p>
        대상 {c.eligible} · 노출 {c.shown} · 선택 {c.chosen} · 보류 {c.held} · 닫음 {c.dismissed} · 보이지 않음(Twin이 권하지
        않음) {c.suppressed}
      </p>
      <ul>
        {exp.data.heldReasons.map((h) => (
          <li key={h.category}>
            {ui(CATEGORY_LABEL[h.category] ?? h.category)} {h.count}건: {h.sampleQuotes.join(" / ")}
          </li>
        ))}
      </ul>
    </div>
  );
}

function StepOutput({ step, mission }: { step: MissionStep; mission: Mission }) {
  const out = step.output as Obj | null | undefined;
  if (step.status === "RUNNING") return <p>실행 중이에요.</p>;
  if (step.status === "FAILED") return <p role="alert">{step.error ?? ui("실패했어요.")}</p>;
  if (!out) return <p>{step.status === "SKIPPED" ? ui("건너뛴 단계예요.") : ui("아직 실행하지 않았어요.")}</p>;
  const ai = step.ai?.mode;
  switch (step.key) {
    case "PLAN":
      return <PlanView out={out} ai={ai} />;
    case "CONSUMER_INSIGHT":
      return <InsightView out={out} ai={ai} />;
    case "MARKET_ANALYSIS":
      return <MarketView out={out} ai={ai} />;
    case "PANEL_AND_CANDIDATES":
      return (
        <div>
          <p>
            패널 {out.panel.size}명: 실제 Twin {out.panel.realValidated}명, 시연용 페르소나 {out.panel.demoPersona}명
            {out.panel.realValidated === 0 && " (모두 시연용 페르소나)"}
          </p>
          <p>
            <small>출시 구성안 문장: {aiLabel(ai)}</small>
          </p>
          <Strategies items={out.strategies} />
        </div>
      );
    case "SIMULATION":
      return <Simulation sim={out} />;
    case "COST_AND_DIFFERENTIATION":
      return <CostView out={out} ai={ai} strategies={mission.strategies as Obj[]} />;
    case "REVISION":
      return <RevisionView out={out} ai={ai} />;
    case "FINAL_EXPERIMENT":
      return <FinalView out={out} />;
    case "ROLLOUT_FEEDBACK":
      return <RolloutView out={out} />;
    default:
      return <pre>{JSON.stringify(out, null, 2)}</pre>;
  }
}

// ---------------------------------------------------------------- 결정

function PlanRevise({ mission, onSend, busy }: { mission: Mission; onSend: (patch: Obj) => void; busy: boolean }) {
  const plan = mission.plan as Obj;
  const [first, setFirst] = useState<string>(
    plan.segment.firstTimeBuyer === true ? "true" : plan.segment.firstTimeBuyer === false ? "false" : "",
  );
  const [monthly, setMonthly] = useState<string>(String(plan.assumptions.monthlyFirstTimeBuyers));
  const patch: Obj = {};
  const firstValue = first === "" ? null : first === "true";
  if (firstValue !== (plan.segment.firstTimeBuyer ?? null)) patch.segment = { firstTimeBuyer: firstValue };
  if (Number(monthly) !== plan.assumptions.monthlyFirstTimeBuyers && monthly !== "")
    patch.assumptions = { monthlyFirstTimeBuyers: Number(monthly) };
  const rerun = Array.from(new Set(Object.keys(patch).flatMap((k) => PLAN_STALE[k] ?? []))).sort();
  return (
    <fieldset disabled={busy}>
      <legend>계획 수정</legend>
      <label>
        대상{" "}
        <select value={first} onChange={(e) => setFirst(e.target.value)}>
          <option value="">전체 구매자</option>
          <option value="true">첫 구매 고객만</option>
          <option value="false">재구매 고객만</option>
        </select>
      </label>{" "}
      <label>
        월 첫 구매자 수(가정){" "}
        <input type="number" min={0} value={monthly} onChange={(e) => setMonthly(e.target.value)} />
      </label>
      {rerun.length > 0 && <p>{rerun.join(", ")}단계를 다시 실행합니다.</p>}
      <button type="button" disabled={Object.keys(patch).length === 0} onClick={() => onSend(patch)}>
        수정 보내기
      </button>
    </fieldset>
  );
}

function StrategyRevise({ step, onSend, busy }: { step: MissionStep; onSend: (patch: Obj) => void; busy: boolean }) {
  const items = ((step.output as Obj)?.strategies ?? []) as Obj[];
  const [prices, setPrices] = useState<Record<string, string>>({});
  const changes = items
    .filter((s) => prices[s.id] !== undefined && prices[s.id] !== "" && Number(prices[s.id]) !== s.priceUsd)
    .map((s) => ({ id: s.id, priceUsd: Number(prices[s.id]) }));
  return (
    <fieldset disabled={busy}>
      <legend>출시 구성안 수정 (5, 6단계를 다시 실행합니다)</legend>
      {items.map((s) => (
        <p key={s.id}>
          <label>
            {s.label}안 판매가{" "}
            <input
              type="number"
              step="0.01"
              min={0}
              placeholder={String(s.priceUsd)}
              value={prices[s.id] ?? ""}
              onChange={(e) => setPrices({ ...prices, [s.id]: e.target.value })}
            />
          </label>
        </p>
      ))}
      <button type="button" disabled={changes.length === 0} onClick={() => onSend({ strategies: changes })}>
        수정 보내기
      </button>
    </fieldset>
  );
}

function FinalRevise({ step, onSend, busy }: { step: MissionStep; onSend: (patch: Obj) => void; busy: boolean }) {
  const [cap, setCap] = useState<string>(String((step.output as Obj)?.quantityCap ?? ""));
  return (
    <fieldset disabled={busy}>
      <legend>실험안 수정 (8단계를 다시 계산합니다)</legend>
      <label>
        수량 상한 <input type="number" min={1} value={cap} onChange={(e) => setCap(e.target.value)} />
      </label>{" "}
      <button type="button" onClick={() => onSend({ quantityCap: cap === "" ? null : Number(cap) })}>
        수정 보내기
      </button>
    </fieldset>
  );
}

function RejectForm({ step, onSend, busy }: { step: MissionStep; onSend: (body: Obj) => void; busy: boolean }) {
  const [reason, setReason] = useState("");
  const [stock, setStock] = useState("");
  const [budget, setBudget] = useState("");
  const constraints: Obj = {};
  if (stock) constraints.stockLimit = Number(stock);
  if (budget) constraints.budgetUsd = Number(budget);
  return (
    <fieldset disabled={busy}>
      <legend>반려</legend>
      <p>
        <label>
          사유(필수)
          <br />
          <textarea rows={3} cols={60} value={reason} placeholder="샘플 재고가 부족해 전체 고객에게 줄 수 없다" onChange={(e) => setReason(e.target.value)} />
        </label>
      </p>
      <p>
        <label>
          재고 상한(선택) <input type="number" min={1} value={stock} onChange={(e) => setStock(e.target.value)} />
        </label>{" "}
        <label>
          예산 달러(선택) <input type="number" min={1} value={budget} onChange={(e) => setBudget(e.target.value)} />
        </label>
      </p>
      <button
        type="button"
        disabled={!reason.trim()}
        onClick={() =>
          onSend({ action: "REJECT", reason: reason.trim(), ...(Object.keys(constraints).length ? { constraints } : {}) })
        }
      >
        {step.stepNo}단계 반려
      </button>
    </fieldset>
  );
}

function Decision({ mission, step, onDecided }: { mission: Mission; step: MissionStep; onDecided: () => void }) {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<"" | "REVISE" | "REJECT">("");
  const decide = useMutation({
    mutationFn: (body: Obj) =>
      api.request<Mission>(`/admin/missions/${mission.id}/steps/${step.stepNo}/decision`, { body }),
    onSuccess: (m) => {
      setMode("");
      onDecided();
      queryClient.setQueryData(["mission", mission.id], m);
    },
  });
  const retry = useMutation({
    mutationFn: () => api.request<Mission>(`/admin/missions/${mission.id}/steps/${step.stepNo}/retry`, { method: "POST" }),
    onSuccess: (m) => queryClient.setQueryData(["mission", mission.id], m),
  });
  const busy = decide.isPending;
  const lateRevise =
    step.stepNo === 1 && step.status === "DONE" && mission.status === "WAITING_DECISION" && !mission.experimentId;

  function act(action: string) {
    if (action === "REVISE" || action === "REJECT") {
      setMode(action);
      return;
    }
    if (action === "APPROVE" && step.stepNo === 8 && !window.confirm(ui("대상 고객 화면에 바로 열립니다. 승인할까요?"))) return;
    decide.mutate({ action });
  }

  const revise = (patch: Obj) => decide.mutate({ action: "REVISE", patch });
  return (
    <div>
      {step.status === "FAILED" && (
        <button type="button" disabled={retry.isPending} onClick={() => retry.mutate()}>
          다시 실행
        </button>
      )}
      {step.allowedActions.map((a) => (
        <button key={a} type="button" disabled={busy} onClick={() => act(a)}>
          {ui(ACTION_LABEL[a] ?? a)}
        </button>
      ))}
      {lateRevise && (
        <button type="button" disabled={busy} onClick={() => setMode("REVISE")}>
          계획 다시 고치기
        </button>
      )}
      {mode === "REVISE" && step.stepNo === 1 && <PlanRevise mission={mission} onSend={revise} busy={busy} />}
      {mode === "REVISE" && step.stepNo === 4 && <StrategyRevise step={step} onSend={revise} busy={busy} />}
      {mode === "REVISE" && step.stepNo === 8 && <FinalRevise step={step} onSend={revise} busy={busy} />}
      {mode === "REJECT" && <RejectForm step={step} onSend={(b) => decide.mutate(b)} busy={busy} />}
      {busy && <p>처리하는 중이에요.</p>}
      {decide.isError && <p role="alert">{errorText(decide.error)}</p>}
      {retry.isError && <p role="alert">{errorText(retry.error)}</p>}
    </div>
  );
}

function TracePanel({ missionId, stepNo }: { missionId: string; stepNo: number }) {
  const trace = useQuery({
    queryKey: ["mission-trace", missionId],
    queryFn: () => api.request<MissionTrace>(`/admin/missions/${missionId}/trace`),
  });
  if (trace.isPending) return <p>불러오는 중이에요.</p>;
  if (trace.isError) return <p role="alert">실행 기록을 불러오지 못했어요.</p>;
  const runs = trace.data.traces.filter((t) => t.stepNo === stepNo);
  if (runs.length === 0) return <p>이 단계의 실행 기록이 없어요.</p>;
  return (
    <div>
      {runs.map((r) => (
        <div key={r.runCount}>
          <p>{r.runCount}번째 실행</p>
          <ol>
            {r.steps.map((s) => (
              <li key={s.seq}>
                [{s.type === "tool" ? ui("도구") : s.type === "model" ? ui("모델") : ui("검증 장치")}] {s.name} · {s.outputSummary} ·{" "}
                {s.ms}ms {s.ok ? "" : ui("(실패 또는 걸러 냄)")}
              </li>
            ))}
          </ol>
        </div>
      ))}
    </div>
  );
}

export default function MissionDetail() {
  const { missionId = "" } = useParams();
  const [picked, setPicked] = useState<number | null>(null);
  const [showTrace, setShowTrace] = useState(false);
  const mission = useQuery({
    queryKey: ["mission", missionId],
    queryFn: () => api.request<Mission>(`/admin/missions/${missionId}`),
    refetchInterval: 2000,
  });

  if (mission.isPending) return <p>불러오는 중이에요.</p>;
  if (mission.isError) {
    const notFound = mission.error instanceof ApiError && mission.error.status === 404;
    return <p role="alert">{notFound ? ui("미션을 찾을 수 없어요.") : ui("미션을 불러오지 못했어요.")}</p>;
  }
  const m = mission.data;
  const waiting = m.steps.find((s) => s.status === "WAITING_DECISION")?.stepNo;
  const selectedNo = picked ?? waiting ?? m.currentStep;
  const step = m.steps.find((s) => s.stepNo === selectedNo) ?? m.steps[0];

  return (
    <section>
      <p>
        <Link to="/lab">미션 목록</Link>
      </p>
      <h1>{m.goalText}</h1>
      <p>
        상태: {ui(MISSION_STATUS[m.status] ?? m.status)} · 지금 {m.currentStep}단계
        {m.experimentId && (
          <>
            {" "}
            · <Link to={`/experiments/${m.experimentId}`}>열린 실험</Link>
          </>
        )}
      </p>
      <div className="app">
        <ol aria-label="단계">
          {m.steps.map((s) => (
            <li key={s.stepNo}>
              <button type="button" aria-current={s.stepNo === step.stepNo} onClick={() => setPicked(s.stepNo)}>
                {stepTitle(s.title)}
              </button>{" "}
              {ui(STEP_STATUS[s.status] ?? s.status)}
              {s.runCount > 1 && t(` · ${s.runCount}번 실행(다시 실행됨)`, ` · Run ${s.runCount} times`)}
              {s.decision && t(` · 받은 결정: ${ACTION_LABEL[s.decision.action] ?? s.decision.action}`, ` · Decision: ${ui(ACTION_LABEL[s.decision.action] ?? s.decision.action)}`)}
            </li>
          ))}
        </ol>
        <div>
          <h2>
            {step.stepNo}단계 {stepTitle(step.title)}
          </h2>
          <p>
            {ui(STEP_STATUS[step.status] ?? step.status)}
            {step.staleReason && ` · ${step.staleReason}`}
            {step.ai && ` · ${aiLabel(step.ai.mode)}`}
          </p>
          {step.decision?.reason && <p>받은 사유: {step.decision.reason}</p>}
          <StepOutput step={step} mission={m} />
          <Decision key={`${step.stepNo}-${step.runCount}-${step.status}`} mission={m} step={step} onDecided={() => setPicked(null)} />
          <p>
            <button type="button" onClick={() => setShowTrace(!showTrace)}>
              에이전트가 한 일 {showTrace ? ui("접기") : ui("펼치기")}
            </button>
          </p>
          {showTrace && <TracePanel key={`${step.stepNo}-${step.runCount}`} missionId={m.id} stepNo={step.stepNo} />}
        </div>
      </div>
    </section>
  );
}
