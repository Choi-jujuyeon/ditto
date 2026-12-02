import { twinSummary } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 내 Twin /twin (docs/07 2-4절). 기준 목록과 확인·수정·삭제, 확정. 루틴으로 가는 길.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { CriterionLine, MY_TWIN_TEXT, errorText, valueText, type Criterion } from "./parts";

type S = components["schemas"];

export function useTwin() {
  return useQuery({ queryKey: ["twin"], queryFn: () => api.request<S["Twin"]>("/twin"), retry: false });
}

function CriterionRow({ c }: { c: Criterion }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(valueText(c.value));
  const done = () => queryClient.invalidateQueries({ queryKey: ["twin"] });
  const patch = useMutation({
    mutationFn: (body: S["CriterionPatch"]) =>
      api.request<Criterion>(`/twin/criteria/${c.id}`, { method: "PATCH", body }),
    onSuccess: () => {
      setEditing(false);
      done();
    },
  });
  const remove = useMutation({
    mutationFn: () => api.request<void>(`/twin/criteria/${c.id}`, { method: "DELETE" }),
    onSuccess: done,
  });

  function save() {
    const value = Array.isArray(c.value) ? text.split(",").map((v) => v.trim()).filter(Boolean) : text.trim();
    patch.mutate({ value, confirmed: true });
  }

  return (
    <li>
      <CriterionLine c={c} />{" "}
      {!c.confirmed && (
        <button type="button" onClick={() => patch.mutate({ confirmed: true })} disabled={patch.isPending}>
          맞아요
        </button>
      )}
      <button type="button" onClick={() => setEditing(!editing)}>
        고칠게요
      </button>
      <button
        type="button"
        onClick={() => window.confirm(phrase("이 기준을 지울까요?")) && remove.mutate()}
        disabled={remove.isPending}
      >
        지우기
      </button>
      {editing && (
        <span>
          <input value={text} onChange={(e) => setText(e.target.value)} aria-label="새 값" />
          <button type="button" onClick={save} disabled={patch.isPending}>
            저장
          </button>
        </span>
      )}
      {(patch.isError || remove.isError) && <span role="alert"> {errorText(patch.error ?? remove.error)}</span>}
    </li>
  );
}

export default function MyTwin() {
  const twin = useTwin();
  const queryClient = useQueryClient();
  const routine = useQuery({ queryKey: ["routine"], queryFn: () => api.request<S["RoutineList"]>("/routine") });
  const confirm = useMutation({
    mutationFn: () => api.request<S["Twin"]>("/twin/confirm", { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["twin"] }),
  });

  if (twin.isPending) return <p>불러오는 중이에요.</p>;
  if (twin.isError) {
    if (twin.error instanceof ApiError && twin.error.status === 404) {
      return (
        <section>
          <h1>내 Twin</h1>
          <p>{phrase(MY_TWIN_TEXT)}</p>
          <p>아직 Twin이 없어요. 몇 가지만 알려 주면 만들어 드려요.</p>
          <Link to="/twin/start">Twin 만들기</Link>
        </section>
      );
    }
    return <p role="alert">Twin을 불러오지 못했어요.</p>;
  }

  const pending = twin.data.criteria.filter((c) => !c.confirmed);
  const confirmed = twin.data.criteria.filter((c) => c.confirmed);
  const unconfirmedFromError =
    confirm.error instanceof ApiError
      ? ((confirm.error.details as { criteria?: Criterion[] })?.criteria ?? [])
      : [];

  return (
    <section>
      <h1>내 Twin</h1>
      <p>{phrase(MY_TWIN_TEXT)}</p>
      <p>
        {twinSummary(twin.data)} (상태 {twin.data.status}, 버전 {twin.data.version})
      </p>

      {pending.length > 0 && (
        <>
          <h2>확인을 기다리는 기준 {pending.length}개</h2>
          <ul>
            {pending.map((c) => (
              <CriterionRow key={c.id} c={c} />
            ))}
          </ul>
        </>
      )}

      <h2>기준</h2>
      {confirmed.length === 0 ? (
        <p>확인한 기준이 아직 없어요. 위의 기준을 확인하거나 Twin 만들기에서 더해 주세요.</p>
      ) : (
        <ul>
          {confirmed.map((c) => (
            <CriterionRow key={c.id} c={c} />
          ))}
        </ul>
      )}

      <h2>검증</h2>
      <p>
        {twin.data.validation
          ? (activeLocale() === "en" ? `Matched ${twin.data.validation.holdout.match} of ${twin.data.validation.holdout.total} retest questions` : `재검증 ${twin.data.validation.holdout.total}문항 중 ${twin.data.validation.holdout.match}개 일치`)
          : phrase("아직 검증하지 않았어요.")}
      </p>
      <Link to="/twin/validation">검증하기</Link>

      <h2>지금 쓰는 제품</h2>
      {routine.data && routine.data.items.length > 0 ? (
        <p>{routine.data.items.map((i) => i.product?.name ?? i.customName).join(", ")}</p>
      ) : (
        <p>등록한 제품이 없어요.</p>
      )}
      <Link to="/routine">루틴 고치기</Link>

      <h2>확정</h2>
      <button type="button" onClick={() => confirm.mutate()} disabled={confirm.isPending}>
        이 Twin으로 확정
      </button>
      {confirm.isSuccess && <p>확정했어요.</p>}
      {confirm.isError && (
        <div role="alert">
          <p>{errorText(confirm.error)}</p>
          <ul>
            {unconfirmedFromError.map((c) => (
              <li key={c.id}>
                <CriterionLine c={c} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
