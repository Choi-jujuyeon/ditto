import { ui, t } from "@shared/i18n";
// Dashboard /admin/ (docs/08 2-2절). 들어오면 먼저 보이는 트렌드 대시보드.
// 순서: 신제품 테스트 버튼과 오늘 정할 것, 트렌드, 최근 4주 보류 사유, 우리 브랜드를 고른 비율, 진행 중인 실험, 집계 자료.
// 수는 모두 서버가 센 값이다. 꾸미지 않는다(팀 디자인이 따로 온다).
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { CATEGORY_LABEL, EXPERIMENT_STATUS, LAUNCH_STATUS, valueLabel } from "./labels";

type Dashboard = components["schemas"]["Dashboard"];
type Trends = components["schemas"]["Trends"];

function when(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString(t("ko-KR", "en-US"));
}

function Bars({ title, rows, empty }: { title: string; rows: { label: string; count: number }[]; empty: string }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <>
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p>{ui(empty)}</p>
      ) : (
        <table>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label}>
                <td>{r.label}</td>
                <td>{r.count}명</td>
                <td>
                  <progress max={max} value={r.count} aria-label={t(`${r.label} ${r.count}명`, `${r.label}: ${r.count} people`)} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function TrendSection() {
  const trends = useQuery({ queryKey: ["trends"], queryFn: () => api.request<Trends>("/admin/trends") });
  if (trends.isPending) return <p>트렌드를 불러오는 중이에요.</p>;
  if (trends.isError) return <p role="alert">트렌드를 불러오지 못했어요.</p>;
  const t = trends.data;
  const values = (rows: { value: string; count: number }[]) => rows.map((r) => ({ label: valueLabel(r.value), count: r.count }));
  return (
    <section aria-labelledby="sec-trends">
      <h2 id="sec-trends">트렌드</h2>
      <p>
        실제 사용자 Twin {t.twins.real}명, 샘플 Twin {t.twins.sample}명. 집계에 동의한 사용자가 Twin에 확인한 기준만
        셌어요.
      </p>
      <Bars
        title="소비자가 선호로 적은 성분"
        rows={t.preferIngredients.map((r) => ({ label: valueLabel(r.name), count: r.count }))}
        empty="선호 성분 기록이 아직 없어요."
      />
      <Bars
        title="소비자가 기피로 적은 성분"
        rows={t.avoidIngredients.map((r) => ({ label: valueLabel(r.name), count: r.count }))}
        empty="기피 성분 기록이 아직 없어요."
      />
      <Bars title="제형" rows={values(t.texture)} empty="제형 기록이 아직 없어요." />
      <Bars title="향" rows={values(t.scent)} empty="향 기록이 아직 없어요." />
      <Bars title="마무리감" rows={values(t.finish)} empty="마무리감 기록이 아직 없어요." />
      <Bars title="피부 타입" rows={values(t.skinType)} empty="피부 타입 기록이 아직 없어요." />
    </section>
  );
}

export default function DashboardPage() {
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api.request<Dashboard>("/admin/dashboard") });

  if (dash.isPending) return <p>불러오는 중이에요.</p>;
  if (dash.isError) return <p role="alert">대시보드를 불러오지 못했어요.</p>;
  const d = dash.data;
  const maxHold = Math.max(1, ...d.topHoldCategories.map((c) => c.count));
  const labelled = d.dataLabels.real + d.dataLabels.sample;
  const samplePct = labelled ? Math.round((d.dataLabels.sample / labelled) * 100) : 0;
  const bc = d.brandChoice;
  const nothingWaiting = d.launchTestsWaiting.length === 0 && d.missionsWaiting.length === 0 && d.recheckNotices.length === 0;

  return (
    <section>
      <h1>Dashboard</h1>
      <p>
        <Link to="/launch">신제품 테스트</Link>
      </p>

      <h2>오늘 정할 것</h2>
      {nothingWaiting && <p>지금 결정을 기다리는 일은 없어요.</p>}
      {d.launchTestsWaiting.length > 0 && (
        <>
          <h3>결정을 기다리는 출시 시뮬레이션 {d.launchTestsWaiting.length}개</h3>
          <ul>
            {d.launchTestsWaiting.map((t) => (
              <li key={t.id}>
                <Link to={`/launch/${t.id}`}>{t.title}</Link> — {ui(LAUNCH_STATUS[t.status] ?? t.status)}
              </li>
            ))}
          </ul>
        </>
      )}
      {d.missionsWaiting.length > 0 && (
        <>
          <h3>결정을 기다리는 미션 {d.missionsWaiting.length}개</h3>
          <ul>
            {d.missionsWaiting.map((m) => (
              <li key={m.id}>
                <Link to={`/lab/${m.id}`}>{m.goalText}</Link> — {m.stepNo}단계 결정 대기
              </li>
            ))}
          </ul>
        </>
      )}
      {d.recheckNotices.length > 0 && (
        <>
          <h3>재검토가 필요한 실험 {d.recheckNotices.length}개</h3>
          <ul>
            {d.recheckNotices.map((n) => (
              <li key={n.experimentId}>
                <Link to={`/experiments/${n.experimentId}`}>{n.summary}</Link> — 알게 된 시각 {when(n.detectedAt)}
              </li>
            ))}
          </ul>
        </>
      )}

      <TrendSection />

      <h2>최근 4주 보류 사유</h2>
      <p>
        신호 {d.signalsLast4Weeks}건. 사용자마다 가장 최근의 보류·반려 사유 하나로 셌어요. 사유는 AI 분류이거나
        규칙으로 처리한 것이에요.
      </p>
      {d.topHoldCategories.length === 0 ? (
        <p>최근 4주에 남은 보류 사유가 없어요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>사유</th>
              <th>사용자 수</th>
              <th>막대</th>
            </tr>
          </thead>
          <tbody>
            {d.topHoldCategories.map((c) => (
              <tr key={c.category}>
                <td>{ui(CATEGORY_LABEL[c.category] ?? c.category)}</td>
                <td>{c.count}</td>
                <td>
                  <progress max={maxHold} value={c.count} aria-label={t(`${CATEGORY_LABEL[c.category] ?? c.category} ${c.count}명`, `${ui(CATEGORY_LABEL[c.category] ?? c.category)}: ${c.count} people`)} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>추천에서 우리 브랜드를 고른 비율</h2>
      {bc.exposures === 0 ? (
        <p>아직 기록이 없어요.</p>
      ) : (
        <>
          <p>
            최근 {bc.weeks}주, 우리 상품이 든 추천 {bc.exposures}건 (샘플 {bc.dataLabels.sample}건, 실제 기록{" "}
            {bc.dataLabels.real}건)
          </p>
          <table>
            <tbody>
              <tr>
                <td>우리 상품을 고름</td>
                <td>{bc.pickedOwn}건</td>
              </tr>
              <tr>
                <td>다른 브랜드를 고름</td>
                <td>{bc.pickedOther}건</td>
              </tr>
              <tr>
                <td>고르지 않음</td>
                <td>{bc.noPick}건</td>
              </tr>
              <tr>
                <td>우리 브랜드를 고른 비율</td>
                <td>{bc.ownShare == null ? "-" : `${Math.round(bc.ownShare * 1000) / 10}%`}</td>
              </tr>
            </tbody>
          </table>
        </>
      )}
      <p>다른 브랜드는 합계로만 보여요.</p>

      <h2>진행 중인 실험</h2>
      {d.activeExperiments.length === 0 ? (
        <p>진행 중인 실험이 없어요. AI Beauty Lab에서 실험안을 승인하면 생겨요.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>실험</th>
              <th>상태</th>
              <th>노출</th>
              <th>선택</th>
              <th>보류</th>
            </tr>
          </thead>
          <tbody>
            {d.activeExperiments.map((e) => (
              <tr key={e.id}>
                <td>
                  <Link to={`/experiments/${e.id}`}>{e.title}</Link>
                </td>
                <td>{ui(EXPERIMENT_STATUS[e.status] ?? e.status)}</td>
                <td>{e.shown}</td>
                <td>{e.chosen}</td>
                <td>{e.held}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>집계 자료</h2>
      <p>집계에 동의한 사용자 {d.consentedUsers}명</p>
      <p>
        최근 4주 신호 가운데 샘플 {d.dataLabels.sample}건, 실제 기록 {d.dataLabels.real}건
        {labelled > 0 && t(` (샘플 비율 ${samplePct}%)`, ` (sample share: ${samplePct}%)`)}
      </p>
    </section>
  );
}
