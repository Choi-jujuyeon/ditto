import { ui } from "@shared/i18n";
// Experiments /admin/experiments (docs/08 2-7절). 목록: 제목, 상태, 노출·선택·보류.
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { EXPERIMENT_STATUS } from "./labels";

type ExperimentList = components["schemas"]["ExperimentList"];

export default function Experiments() {
  const list = useQuery({ queryKey: ["experiments"], queryFn: () => api.request<ExperimentList>("/admin/experiments") });
  return (
    <section>
      <h1>Experiments</h1>
      {list.isPending && <p>불러오는 중이에요.</p>}
      {list.isError && <p role="alert">실험을 불러오지 못했어요.</p>}
      {list.data && list.data.items.length === 0 && <p>아직 열린 실험이 없어요. AI Beauty Lab에서 실험안을 승인하면 생겨요.</p>}
      {list.data && list.data.items.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>제목</th>
              <th>상태</th>
              <th>노출</th>
              <th>선택</th>
              <th>보류</th>
            </tr>
          </thead>
          <tbody>
            {list.data.items.map((e) => (
              <tr key={e.id}>
                <td>
                  <Link to={`/experiments/${e.id}`}>{e.title}</Link>
                </td>
                <td>{ui(EXPERIMENT_STATUS[e.status] ?? e.status)}</td>
                <td>{e.counts.shown}</td>
                <td>{e.counts.chosen}</td>
                <td>{e.counts.held}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
