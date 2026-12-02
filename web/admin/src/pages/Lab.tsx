import { ui } from "@shared/i18n";
// AI Beauty Lab 목록 /admin/lab (docs/08 2-3절). 목표 입력과 미션 목록.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation, useNavigate } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { MISSION_STATUS } from "./labels";

type Mission = components["schemas"]["Mission"];
type MissionList = components["schemas"]["MissionList"];

const EXAMPLE =
  "미국 온라인몰에서 우리 선크림을 처음 구매하는 소비자의 구매 불안을 줄이고, 경쟁 제품과 차별화된 출시 구성과 프로모션을 정해 줘.";

export default function Lab() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // Launch Test 에서 확정한 뒤 넘어오면 목표 문장에 제품 이름이 들어 있다(docs/08 2-2-1절)
  const location = useLocation();
  const [goal, setGoal] = useState((location.state as { goal?: string } | null)?.goal ?? "");
  const list = useQuery({ queryKey: ["missions"], queryFn: () => api.request<MissionList>("/admin/missions") });
  const create = useMutation({
    mutationFn: (goalText: string) => api.request<Mission>("/admin/missions", { body: { goalText } }),
    onSuccess: (m) => {
      queryClient.invalidateQueries({ queryKey: ["missions"] });
      navigate(`/lab/${m.id}`);
    },
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (goal.trim()) create.mutate(goal.trim());
  }

  return (
    <section>
      <h1>AI Beauty Lab</h1>
      <p>콘셉트를 정한 제품을 어떤 구성과 혜택으로 낼지 정하는 실험입니다.</p>
      <form onSubmit={onSubmit}>
        <p>
          <label htmlFor="goal">목표</label>
          <br />
          <textarea id="goal" rows={4} cols={80} value={goal} placeholder={ui(EXAMPLE)} onChange={(e) => setGoal(e.target.value)} />
        </p>
        <button type="button" onClick={() => setGoal(ui(EXAMPLE))}>
          예시 목표 넣기
        </button>{" "}
        <button type="submit" disabled={create.isPending || !goal.trim()}>
          미션 시작
        </button>
        {create.isPending && <p>계획을 세우는 중이에요.</p>}
        {create.isError && <p role="alert">미션을 만들지 못했어요. 다시 시도해 주세요.</p>}
      </form>

      <h2>미션 목록</h2>
      {list.isPending && <p>불러오는 중이에요.</p>}
      {list.isError && <p role="alert">목록을 불러오지 못했어요.</p>}
      {list.data && list.data.items.length === 0 && <p>아직 미션이 없어요. 위에 목표를 적어 시작해 보세요.</p>}
      {list.data && list.data.items.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>목표</th>
              <th>상태</th>
              <th>지금 단계</th>
            </tr>
          </thead>
          <tbody>
            {list.data.items.map((m) => (
              <tr key={m.id}>
                <td>
                  <Link to={`/lab/${m.id}`}>{m.goalText}</Link>
                </td>
                <td>{ui(MISSION_STATUS[m.status] ?? m.status)}</td>
                <td>{m.currentStep}단계</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
