import { ui } from "@shared/i18n";
// 실험 상세 /admin/experiments/:id (docs/08 2-7절). 전략, 대상 조건, 건수, 보류 사유와 원문.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { CATEGORY_LABEL, EXPERIMENT_STATUS, offerLabel, offerSummary, segmentText, usd } from "./labels";

type Experiment = components["schemas"]["Experiment"];

const MOVES: Record<string, { to: "ACTIVE" | "PAUSED" | "ENDED"; label: string }[]> = {
  ACTIVE: [
    { to: "PAUSED", label: "멈추기" },
    { to: "ENDED", label: "끝내기" },
  ],
  PAUSED: [
    { to: "ACTIVE", label: "다시 열기" },
    { to: "ENDED", label: "끝내기" },
  ],
  NEEDS_RECHECK: [{ to: "ENDED", label: "끝내기" }],
  ENDED: [],
};

export default function ExperimentDetail() {
  const { id = "" } = useParams();
  const queryClient = useQueryClient();
  const exp = useQuery({
    queryKey: ["experiment", id],
    queryFn: () => api.request<Experiment>(`/admin/experiments/${id}`),
    refetchInterval: 5000,
  });
  const move = useMutation({
    mutationFn: (status: string) => api.request<Experiment>(`/admin/experiments/${id}/status`, { body: { status } }),
    onSuccess: (e) => queryClient.setQueryData(["experiment", id], e),
  });
  const recheck = useMutation({
    mutationFn: (action: "KEEP" | "REOPEN") =>
      api.request<Experiment>(`/admin/experiments/${id}/recheck`, { body: { action } }),
    onSuccess: (e) => {
      queryClient.setQueryData(["experiment", id], e);
      queryClient.invalidateQueries({ queryKey: ["experiments"] });
    },
  });

  function onRecheck(action: "KEEP" | "REOPEN") {
    const text =
      action === "KEEP"
        ? ui("바뀐 조건을 확인했고 실험을 그대로 진행합니다.")
        : ui("실험을 멈추고 미션의 3, 6, 7, 8단계를 다시 실행합니다. 6단계부터 다시 결정해야 합니다.");
    if (window.confirm(text)) recheck.mutate(action);
  }

  if (exp.isPending) return <p>불러오는 중이에요.</p>;
  if (exp.isError) {
    const notFound = exp.error instanceof ApiError && exp.error.status === 404;
    return <p role="alert">{notFound ? ui("실험을 찾을 수 없어요.") : ui("실험을 불러오지 못했어요.")}</p>;
  }
  const e = exp.data;
  const c = e.counts;
  return (
    <section>
      <p>
        <Link to="/experiments">실험 목록</Link> · <Link to={`/lab/${e.missionId}`}>미션 보기</Link>
      </p>
      <h1>{e.title}</h1>
      {e.status === "NEEDS_RECHECK" && (
        <div role="alert">
          <h2>재검토 필요</h2>
          <p>경쟁 채널 조건이 바뀌었어요. {e.recheck?.reason}</p>
          {e.recheck?.change && (
            <>
              <p>
                {e.recheck.change.competitorName} ({offerLabel(e.recheck.change.dataLabel)})
                <br />
                전: {offerSummary(e.recheck.change.before)} ({offerLabel(e.recheck.change.before.dataLabel)})
                <br />
                후: {offerSummary(e.recheck.change.after)} ({offerLabel(e.recheck.change.after.dataLabel)})
              </p>
              {e.recheck.change.impact && <p>영향 받는 기록 {e.recheck.change.impact.affectedSignalCount}건</p>}
            </>
          )}
          <button type="button" disabled={recheck.isPending} onClick={() => onRecheck("KEEP")}>
            그대로 진행
          </button>{" "}
          <button type="button" disabled={recheck.isPending} onClick={() => onRecheck("REOPEN")}>
            다시 검토
          </button>
          {recheck.isError && <p role="alert">처리하지 못했어요. 화면을 다시 확인해 주세요.</p>}
        </div>
      )}
      {e.status === "PAUSED" && e.recheck && (
        <p>
          재검토로 멈춘 실험이에요. {e.recheck.reason} <Link to={`/lab/${e.missionId}`}>미션에서 다시 결정하기</Link>
        </p>
      )}
      <p>상태: {ui(EXPERIMENT_STATUS[e.status] ?? e.status)}</p>
      {MOVES[e.status]?.map((m) => (
        <button key={m.to} type="button" disabled={move.isPending} onClick={() => move.mutate(m.to)}>
          {ui(m.label)}
        </button>
      ))}
      {move.isError && <p role="alert">상태를 바꾸지 못했어요.</p>}
      <p>
        출시 구성안: {e.strategy.label}안 {e.strategy.composition} · {e.strategy.benefitText} · {usd(e.strategy.priceUsd)} · 건당
        부담 {usd(e.strategy.promoCostUsd)}
      </p>
      <p>대상 조건: {segmentText(e.targetRule as Record<string, unknown>)}</p>
      <p>수량 상한: {e.quantityCap ?? ui("없음")}</p>
      <p>
        실제 기록: 대상 {c.eligible} · 노출 {c.shown} · 선택 {c.chosen} · 보류 {c.held} · 닫음 {c.dismissed} · 보이지
        않음(Twin이 권하지 않음) {c.suppressed}
      </p>
      <h2>보류 사유</h2>
      {e.heldReasons.length === 0 && <p>아직 보류 사유가 없어요.</p>}
      <ul>
        {e.heldReasons.map((h) => (
          <li key={h.category}>
            {ui(CATEGORY_LABEL[h.category] ?? h.category)} {h.count}건
            <ul>
              {h.sampleQuotes.map((q, i) => (
                <li key={i}>{q}</li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </section>
  );
}
