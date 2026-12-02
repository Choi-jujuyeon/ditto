import { ui, t } from "@shared/i18n";
// Consumer Panel /admin/panel (docs/08 2-6절). 실제 Twin 수와 시연용 페르소나 수를 따로 보여 준다.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { segmentText } from "./labels";

type Panel = components["schemas"]["Panel"];
type PanelList = components["schemas"]["PanelList"];

const TYPES = ["제품 중시", "가격 중시", "트렌드 중시", "루틴 중시", "실용성 중시", "신규 구매 불안"];

function PanelCard({ p }: { p: Panel }) {
  return (
    <article>
      <h3>{p.name}</h3>
      <p>조건: {segmentText(p.filters as Record<string, unknown>)}</p>
      <p>
        {p.realValidated === 0
          ? t(`모두 시연용 페르소나 ${p.demoPersona}명.`, `All ${p.demoPersona} panelists are demo personas.`)
          : t(`실제 사용자 기반 ${p.realValidated}명, 시연용 ${p.demoPersona}명.`, `${p.realValidated} real user Twins and ${p.demoPersona} demo personas.`)}{" "}
        미국 소비자 전체의 반응으로 보지 않습니다.
      </p>
      <ul>
        {p.members.map((m) => (
          <li key={m.id}>
            {ui(m.type)} · {ui(m.label)} · {m.kind === "DEMO_PERSONA" ? ui("시연용 페르소나") : ui("실제 Twin")}
            {m.holdout && t(` · 재검증 ${m.holdout.match}/${m.holdout.total} 일치`, ` · Retest: ${m.holdout.match} of ${m.holdout.total} matched`)}
            <br />
            <small>{m.keyCriteria.join(", ")}</small>
          </li>
        ))}
      </ul>
    </article>
  );
}

export default function PanelPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("선크림 첫 구매 패널");
  const [first, setFirst] = useState("true");
  const [types, setTypes] = useState<string[]>([]);
  const list = useQuery({ queryKey: ["panels"], queryFn: () => api.request<PanelList>("/admin/panels") });
  const create = useMutation({
    mutationFn: () =>
      api.request<Panel>("/admin/panels", {
        body: {
          name,
          filters: {
            country: "US",
            category: "SUNSCREEN",
            firstTimeBuyer: first === "" ? null : first === "true",
            types: types.length ? types : null,
          },
        },
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["panels"] }),
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (name.trim()) create.mutate();
  }

  return (
    <section>
      <h1>Consumer Panel</h1>
      <form onSubmit={onSubmit}>
        <p>
          <label>
            이름 <input value={name} onChange={(e) => setName(e.target.value)} />
          </label>{" "}
          국가 US · 카테고리 SUNSCREEN{" "}
          <label>
            첫 구매{" "}
            <select value={first} onChange={(e) => setFirst(e.target.value)}>
              <option value="true">첫 구매 고객</option>
              <option value="">전체</option>
            </select>
          </label>
        </p>
        <p>
          유형:{" "}
          {TYPES.map((t) => (
            <label key={t}>
              <input
                type="checkbox"
                checked={types.includes(t)}
                onChange={() => setTypes(types.includes(t) ? types.filter((x) => x !== t) : [...types, t])}
              />
              {ui(t)}{" "}
            </label>
          ))}
        </p>
        <button type="submit" disabled={create.isPending}>
          패널 만들기
        </button>
        {create.isError && <p role="alert">패널을 만들지 못했어요.</p>}
      </form>
      {create.data && <PanelCard p={create.data} />}
      <h2>패널 목록</h2>
      {list.isPending && <p>불러오는 중이에요.</p>}
      {list.isError && <p role="alert">패널을 불러오지 못했어요.</p>}
      {list.data && list.data.items.length === 0 && <p>패널이 없어요.</p>}
      {list.data?.items.map((p) => <PanelCard key={p.id} p={p} />)}
    </section>
  );
}
