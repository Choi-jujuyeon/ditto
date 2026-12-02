import { ui, t } from "@shared/i18n";
// Market Radar /admin/market (docs/08 2-5절). 꾸미지 않는다(팀 디자인이 오면 바꾼다).
// 조건표(자사 줄이 맨 위), 칸을 누르면 원문 인용과 출처, 조건 추가(붙여 넣기 → 뽑힌 값과 인용 → 저장),
// 포지셔닝(근거 인용이 없으면 비워 둠), 포지셔닝 추가(소개 글 붙여 넣기 → 뽑힌 측면과 인용 → 확인되지 않은 항목은
// 고치거나 지워야 저장), 변경 이력.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { OFFER_TYPE, aiLabel, offerLabel, offerSummary, usd } from "./labels";

type CompetitorList = components["schemas"]["CompetitorList"];
type Competitor = components["schemas"]["CompetitorOut"];
type OfferTable = components["schemas"]["OfferTable"];
type Offer = components["schemas"]["CompetitorOffer"];
type Draft = components["schemas"]["OfferDraft"];
type ExtractResponse = components["schemas"]["ExtractResponse"];
type SaveOfferRequest = components["schemas"]["SaveOfferRequest"];
type SaveOfferResponse = components["schemas"]["SaveOfferResponse"];
type ChangeList = components["schemas"]["ChangeList"];

const FIELDS = [
  { key: "benefit_text", prop: "benefitText", label: "혜택", num: false },
  { key: "discount_usd", prop: "discountUsd", label: "할인 금액(달러)", num: true },
  { key: "discount_pct", prop: "discountPct", label: "할인율(%)", num: true },
  { key: "min_order_usd", prop: "minOrderUsd", label: "최소 구매액(달러)", num: true },
  { key: "free_shipping_threshold_usd", prop: "freeShippingThresholdUsd", label: "무료 배송 기준(달러)", num: true },
  { key: "price_usd", prop: "priceUsd", label: "가격(달러)", num: true },
  { key: "volume_ml", prop: "volumeMl", label: "용량(mL)", num: true },
  { key: "condition_text", prop: "conditionText", label: "붙는 조건", num: false },
] as const;
type FieldProp = (typeof FIELDS)[number]["prop"];

type PositioningItem = components["schemas"]["PositioningItem"];
type PositioningExtractResponse = components["schemas"]["PositioningExtractResponse"];
type SavePositioningRequest = components["schemas"]["SavePositioningRequest"];
type Aspect = PositioningItem["aspect"];

const ASPECTS: { key: Aspect; label: string }[] = [
  { key: "TARGET", label: "타깃" },
  { key: "PRICE_RANGE", label: "가격대" },
  { key: "CURATION", label: "큐레이션" },
  { key: "MESSAGE", label: "메시지" },
];

function aspectLabel(key: string | null | undefined): string {
  return ui(ASPECTS.find((a) => a.key === key)?.label ?? key ?? "");
}

// 포지셔닝의 출처 표시. 가상 소개 글에서 뽑은 것은 항목마다 그렇게 보인다
function positioningLabel(dataLabel?: string | null): string {
  if (dataLabel === "HYPOTHETICAL") return ui("가상 소개 글");
  return offerLabel(dataLabel);
}

function today(): string {
  return new Date().toISOString().slice(0, 10);
}

function saveError(err: unknown): string {
  if (err instanceof ApiError && err.status === 422) {
    const fields = (err.details as { fields?: string[] })?.fields;
    const names = fields?.map((k) => ui(FIELDS.find((f) => f.key === k)?.label ?? k)).join(", ");
    return names ? `${err.message} (${names})` : err.message || ui("입력을 확인해 주세요.");
  }
  return ui("저장하지 못했어요. 잠시 뒤 다시 시도해 주세요.");
}

// ---------------------------------------------------------------- 조건표

function QuoteDetail({ o }: { o: Offer }) {
  const quotes = Object.entries(o.sourceQuotes ?? {});
  return (
    <div>
      <h3>
        {o.competitorName} · {ui(OFFER_TYPE[o.offerType] ?? o.offerType)} ({offerLabel(o.dataLabel)})
      </h3>
      <p>{offerSummary(o)}</p>
      {quotes.length === 0 && <p>저장된 원문 인용이 없어요.</p>}
      <ul>
        {quotes.map(([k, v]) => (
          <li key={k}>
            {FIELDS.find((f) => f.key === k)?.label ?? k}: "{v}" {o.quotesVerified?.[k] ? ui("(원문 확인)") : ui("(확인 필요)")}
          </li>
        ))}
      </ul>
      <p>
        출처: {o.sourceUrl || ui("없음")} · 확인 일자 {o.checkedAt ?? "-"}
      </p>
    </div>
  );
}

function Cell({ o, text, onPick }: { o?: Offer; text: string; onPick: (o: Offer) => void }) {
  if (!o) return <td>-</td>;
  return (
    <td>
      <button type="button" onClick={() => onPick(o)}>
        {text}
      </button>
    </td>
  );
}

function OfferTableView({ competitors, table }: { competitors: Competitor[]; table: OfferTable }) {
  const [picked, setPicked] = useState<Offer | null>(null);
  const all = [...table.own, ...table.items];
  const unverified = new Set(table.unverifiedCompetitors);
  return (
    <div>
      <table>
        <thead>
          <tr>
            <th>판매 채널</th>
            <th>신규 고객 혜택</th>
            <th>붙는 조건</th>
            <th>무료 배송</th>
            <th>증정</th>
            <th>확인 일자</th>
            <th>출처 표시</th>
          </tr>
        </thead>
        <tbody>
          {competitors.map((c) => {
            const mine = all.filter((o) => o.competitorId === c.id);
            if (mine.length === 0 || unverified.has(c.name)) {
              return (
                <tr key={c.id}>
                  <td>{c.isOwn ? t(`${c.name} (우리 판매 채널)`, `${c.name} (our sales channel)`) : c.name}</td>
                  <td colSpan={6}>확인 필요. 판매 페이지를 직접 확인하기 전까지 값을 비워 둡니다.</td>
                </tr>
              );
            }
            const by = (t: string) => mine.find((o) => o.offerType === t);
            const welcome = by("NEW_CUSTOMER");
            const ship = by("SHIPPING");
            const gift = by("GIFT");
            const condition = welcome
              ? [
                  welcome.minOrderUsd != null ? t(`${usd(welcome.minOrderUsd)} 이상 주문`, `On orders of ${usd(welcome.minOrderUsd)} or more`) : null,
                  welcome.conditionText,
                  welcome.singleItemGap
                    ? t(`선크림 한 개(${usd(welcome.singleItemGap.itemPriceUsd)})로는 ${usd(welcome.singleItemGap.shortOfMinOrderUsd)} 모자람`, `One sunscreen (${usd(welcome.singleItemGap.itemPriceUsd)}) falls ${usd(welcome.singleItemGap.shortOfMinOrderUsd)} short of the minimum`)
                    : null,
                ]
                  .filter(Boolean)
                  .join(" · ") || ui("없음")
              : "";
            const shipText = ship
              ? `${t(`${usd(ship.freeShippingThresholdUsd)} 기준`, `Orders of ${usd(ship.freeShippingThresholdUsd)} or more`)}${
                  ship.singleItemGap ? t(` · 선크림 한 개로는 ${usd(ship.singleItemGap.shortOfMinOrderUsd)} 모자람`, ` · One sunscreen falls ${usd(ship.singleItemGap.shortOfMinOrderUsd)} short`) : ""
                }`
              : "";
            const checked = mine.map((o) => o.checkedAt ?? "").sort().pop() || "-";
            const labels = [...new Set(mine.map((o) => offerLabel(o.dataLabel)))].join(", ");
            return (
              <tr key={c.id}>
                <td>{c.isOwn ? t(`${c.name} (우리 판매 채널)`, `${c.name} (our sales channel)`) : c.name}</td>
                <Cell o={welcome} text={welcome?.benefitText ?? offerSummary(welcome ?? {})} onPick={setPicked} />
                <Cell o={welcome} text={condition} onPick={setPicked} />
                <Cell o={ship} text={shipText} onPick={setPicked} />
                <Cell o={gift} text={gift ? offerSummary(gift) : ""} onPick={setPicked} />
                <td>{checked}</td>
                <td>{labels}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>
        <small>모자란 금액은 코드가 계산했어요. 칸을 누르면 원문 인용과 출처가 보여요.</small>
      </p>
      {picked && <QuoteDetail o={picked} />}
    </div>
  );
}

// ---------------------------------------------------------------- 조건 추가

function DraftEditor({ draft, rawText, onSaved }: { draft: Draft; rawText: string; onSaved: (r: SaveOfferResponse) => void }) {
  const init = () => {
    const v: Record<string, string> = {};
    for (const f of FIELDS) {
      const x = draft[f.prop as FieldProp];
      v[f.prop] = x === null || x === undefined ? "" : String(x);
    }
    return v;
  };
  const [values, setValues] = useState<Record<string, string>>(init);
  const [quotes, setQuotes] = useState<Record<string, string>>({ ...(draft.sourceQuotes ?? {}) });
  const [touched, setTouched] = useState<Set<string>>(new Set());
  const [checkedAt, setCheckedAt] = useState(today());
  const save = useMutation({
    mutationFn: () => {
      const body: SaveOfferRequest = {
        competitorId: draft.competitorId,
        offerType: draft.offerType,
        productRef: draft.productRef ?? null,
        sourceUrl: draft.sourceUrl,
        dataLabel: draft.dataLabel ?? "REAL",
        checkedAt,
        rawText,
        sourceQuotes: Object.fromEntries(Object.entries(quotes).filter(([, q]) => q.trim())),
      };
      for (const f of FIELDS) {
        const raw = values[f.prop].trim();
        (body as Record<string, unknown>)[f.prop] = raw === "" ? null : f.num ? Number(raw) : raw;
      }
      return api.request<SaveOfferResponse>("/admin/competitor-offers", { body });
    },
    onSuccess: onSaved,
  });

  const touch = (key: string) => setTouched((t) => new Set(t).add(key));
  const blocked = FIELDS.filter((f) => values[f.prop].trim() !== "" && !draft.quotesVerified?.[f.key] && !touched.has(f.key));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (blocked.length === 0) save.mutate();
  }

  return (
    <form onSubmit={onSubmit}>
      <h3>
        {ui(OFFER_TYPE[draft.offerType] ?? draft.offerType)} ({offerLabel(draft.dataLabel)})
      </h3>
      <table>
        <thead>
          <tr>
            <th>칸</th>
            <th>값</th>
            <th>원문 인용</th>
            <th>확인</th>
          </tr>
        </thead>
        <tbody>
          {FIELDS.map((f) => {
            const has = values[f.prop].trim() !== "";
            const status = !has
              ? "-"
              : touched.has(f.key)
                ? ui("고쳤어요. 저장할 때 원문과 다시 대조해요")
                : draft.quotesVerified?.[f.key]
                  ? ui("원문 확인")
                  : ui("확인 필요. 값이나 인용을 고치거나 값을 지워야 저장돼요");
            return (
              <tr key={f.key}>
                <td>{ui(f.label)}</td>
                <td>
                  <input
                    value={values[f.prop]}
                    inputMode={f.num ? "decimal" : undefined}
                    onChange={(e) => {
                      setValues({ ...values, [f.prop]: e.target.value });
                      touch(f.key);
                    }}
                  />
                </td>
                <td>
                  <input
                    size={60}
                    value={quotes[f.key] ?? ""}
                    onChange={(e) => {
                      setQuotes({ ...quotes, [f.key]: e.target.value });
                      touch(f.key);
                    }}
                  />
                </td>
                <td>{status}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {draft.singleItemGap && (
        <p>
          선크림 한 개({usd(draft.singleItemGap.itemPriceUsd)})로는 {usd(draft.singleItemGap.shortOfMinOrderUsd)} 모자라요 (코드 계산).
        </p>
      )}
      <p>
        <label>
          확인 일자 <input type="date" value={checkedAt} onChange={(e) => setCheckedAt(e.target.value)} />
        </label>{" "}
        <button type="submit" disabled={save.isPending || blocked.length > 0 || save.isSuccess}>
          이 조건 저장
        </button>
      </p>
      {blocked.length > 0 && <p role="alert">확인되지 않은 칸: {blocked.map((f) => f.label).join(", ")}</p>}
      {save.isError && <p role="alert">{saveError(save.error)}</p>}
      {save.isSuccess && <p>저장했어요.</p>}
    </form>
  );
}

function AddOffer({ competitors }: { competitors: Competitor[] }) {
  const queryClient = useQueryClient();
  const [competitorId, setCompetitorId] = useState(competitors.find((c) => !c.isOwn)?.id ?? "");
  const [sourceUrl, setSourceUrl] = useState("");
  const [rawText, setRawText] = useState("");
  const [hypothetical, setHypothetical] = useState(false);
  const [saved, setSaved] = useState<SaveOfferResponse[]>([]);
  // 저장할 때 서버가 인용을 다시 대조하는 원문. 뽑은 뒤에 붙여 넣기 칸을 고쳐도 뽑을 때의 글을 쓴다
  const extract = useMutation({
    mutationFn: (text: string) =>
      api.request<ExtractResponse>("/admin/competitor-offers/extract", {
        body: { competitorId, sourceUrl: sourceUrl.trim() || null, rawText: text, isHypothetical: hypothetical },
      }),
    onSuccess: () => setSaved([]),
  });
  const text = extract.variables ?? rawText;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (competitorId && rawText.trim()) extract.mutate(rawText);
  }

  function onSaved(r: SaveOfferResponse) {
    setSaved((s) => [...s, r]);
    for (const key of ["competitor-offers", "competitor-changes", "experiments", "experiment"])
      queryClient.invalidateQueries({ queryKey: [key] });
  }

  return (
    <div>
      <form onSubmit={onSubmit}>
        <p>
          <label>
            판매 채널{" "}
            <select value={competitorId} onChange={(e) => setCompetitorId(e.target.value)}>
              {competitors.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.isOwn ? t(`${c.name} (우리 판매 채널)`, `${c.name} (our sales channel)`) : c.name}
                </option>
              ))}
            </select>
          </label>{" "}
          <label>
            출처 주소 <input size={40} value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} />
          </label>
        </p>
        <p>
          <label>
            안내문 붙여 넣기
            <br />
            <textarea rows={6} cols={80} value={rawText} onChange={(e) => setRawText(e.target.value)} />
          </label>
        </p>
        <p>
          <label>
            <input type="checkbox" checked={hypothetical} onChange={(e) => setHypothetical(e.target.checked)} /> 가상 변경안
            (실제 조건이 아니라 시연·검토용으로 넣는 조건)
          </label>
        </p>
        <button type="submit" disabled={extract.isPending || !rawText.trim()}>
          조건 뽑기
        </button>
        {extract.isPending && <p>안내문을 읽는 중이에요.</p>}
        {extract.isError && <p role="alert">조건을 뽑지 못했어요. 잠시 뒤 다시 시도해 주세요.</p>}
      </form>
      {extract.data && (
        <div>
          <p>
            뽑힌 조건 {extract.data.drafts.length}개 ({aiLabel(extract.data.ai.mode)}). 붙여 넣은 글은 자료로만 읽고, 그 안의
            지시는 따르지 않아요.
          </p>
          {extract.data.drafts.length === 0 && <p>안내문에서 조건을 찾지 못했어요. 값을 지어 채우지 않아요.</p>}
          {extract.data.unverifiedFields.length > 0 && (
            <p role="alert">원문에서 확인되지 않은 칸 {extract.data.unverifiedFields.length}개가 있어요. 고쳐야 저장돼요.</p>
          )}
          {extract.data.drafts.map((d, i) => (
            <DraftEditor key={`${extract.submittedAt}-${i}`} draft={d} rawText={text} onSaved={onSaved} />
          ))}
        </div>
      )}
      {saved.map((r) => (
        <div key={r.offer.id}>
          <p>
            저장: {r.offer.competitorName} {ui(OFFER_TYPE[r.offer.offerType] ?? r.offer.offerType)} ({offerLabel(r.offer.dataLabel)})
          </p>
          {r.change && <p>변경: {r.change.summary}</p>}
          {r.recheckedExperimentIds.length > 0 ? (
            <p role="alert">
              재검토가 필요해진 실험:{" "}
              {r.recheckedExperimentIds.map((id) => (
                <Link key={id} to={`/experiments/${id}`}>
                  {id}{" "}
                </Link>
              ))}
            </p>
          ) : (
            r.change && <p>영향 받는 진행 중 실험은 없어요.</p>
          )}
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- 포지셔닝과 변경 이력

function Positioning({ competitors }: { competitors: Competitor[] }) {
  return (
    <table>
      <thead>
        <tr>
          <th>판매 채널</th>
          {ASPECTS.map((a) => (
            <th key={a.key}>{ui(a.label)}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {competitors.map((c) => (
          <tr key={c.id}>
            <td>{c.isOwn ? t(`${c.name} (우리 판매 채널)`, `${c.name} (our sales channel)`) : c.name}</td>
            {ASPECTS.map((a) => {
              const qs = (c.positioningQuotes ?? []).filter((q) => q.aspect === a.key);
              return (
                <td key={a.key}>
                  {qs.length === 0
                    ? ui("근거 인용이 없어 비워 둡니다")
                    : qs.map((q, i) => (
                        <p key={i}>
                          {q.text} ({positioningLabel(q.dataLabel)})
                          <br />
                          <small>
                            근거: "{q.quote}" · 출처 {q.sourceUrl || ui("없음")}
                          </small>
                        </p>
                      ))}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

type Row = { id: number; aspect: Aspect; text: string; quote: string; verified: boolean; touched: boolean; sourceUrl?: string | null };

function positioningError(err: unknown, rows: Row[]): string {
  if (err instanceof ApiError && err.status === 422) {
    const idx = (err.details as { items?: number[] })?.items;
    const names = idx?.map((i) => t(`${i + 1}번째 ${aspectLabel(rows[i]?.aspect)}`, `${aspectLabel(rows[i]?.aspect)} (item ${i + 1})`)).join(", ");
    return names ? `${err.message} (${names})` : err.message || ui("입력을 확인해 주세요.");
  }
  return ui("저장하지 못했어요. 잠시 뒤 다시 시도해 주세요.");
}

function PositioningEditor({
  competitorId,
  result,
  rawText,
  hypothetical,
  onSaved,
}: {
  competitorId: string;
  result: PositioningExtractResponse;
  rawText: string;
  hypothetical: boolean;
  onSaved: () => void;
}) {
  const [rows, setRows] = useState<Row[]>(() =>
    result.items.map((it, i) => ({
      id: i,
      aspect: it.aspect,
      text: it.text ?? "",
      quote: it.quote ?? "",
      verified: !!it.quoteVerified,
      touched: false,
      sourceUrl: it.sourceUrl,
    })),
  );
  const save = useMutation({
    mutationFn: () => {
      const body: SavePositioningRequest = {
        // quoteVerified 는 서버가 다시 대조하므로 참고 값일 뿐이다
        items: rows.map((r) => ({
          aspect: r.aspect,
          text: r.text.trim(),
          quote: r.quote.trim(),
          quoteVerified: r.verified && !r.touched,
          sourceUrl: r.sourceUrl ?? null,
        })),
        rawText,
        isHypothetical: hypothetical,
      };
      return api.request<Competitor>(`/admin/competitors/${encodeURIComponent(competitorId)}/positioning`, { method: "PUT", body });
    },
    onSuccess: onSaved,
  });

  const update = (id: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r) => (r.id === id ? { ...r, ...patch, touched: true } : r)));
  const remove = (id: number) => setRows((rs) => rs.filter((r) => r.id !== id));
  const blocked = rows.filter((r) => !r.verified && !r.touched);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (blocked.length === 0 && rows.length > 0) save.mutate();
  }

  if (result.items.length === 0) {
    return <p>소개 글에서 근거 문장이 있는 측면을 찾지 못했어요. 비워 두고 지어 채우지 않아요.</p>;
  }
  return (
    <form onSubmit={onSubmit}>
      <table>
        <thead>
          <tr>
            <th>측면</th>
            <th>한 문장 요약</th>
            <th>근거 인용(소개 글 그대로)</th>
            <th>확인</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{aspectLabel(r.aspect)}</td>
              <td>
                <input size={40} value={r.text} onChange={(e) => update(r.id, { text: e.target.value })} />
              </td>
              <td>
                <input size={60} value={r.quote} onChange={(e) => update(r.id, { quote: e.target.value })} />
              </td>
              <td>
                {r.touched
                  ? ui("고쳤어요. 저장할 때 원문과 다시 대조해요")
                  : r.verified
                    ? ui("원문 확인")
                    : ui("확인 필요. 요약이나 인용을 고치거나 지워야 저장돼요")}
              </td>
              <td>
                <button type="button" onClick={() => remove(r.id)}>
                  지우기
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && <p>남은 항목이 없어요. 저장할 것이 없어요.</p>}
      <p>
        <button type="submit" disabled={save.isPending || blocked.length > 0 || rows.length === 0 || save.isSuccess}>
          포지셔닝 저장
        </button>{" "}
        {hypothetical && <small>가상 소개 글로 저장해요. 항목마다 가상 표시가 남아요.</small>}
      </p>
      {blocked.length > 0 && <p role="alert">확인되지 않은 항목: {blocked.map((r) => aspectLabel(r.aspect)).join(", ")}</p>}
      {save.isError && <p role="alert">{positioningError(save.error, rows)}</p>}
      {save.isSuccess && <p>저장했어요. 위 포지셔닝 표와 미션 3단계에서 보여요.</p>}
    </form>
  );
}

function AddPositioning({ competitors }: { competitors: Competitor[] }) {
  const queryClient = useQueryClient();
  const [competitorId, setCompetitorId] = useState(competitors.find((c) => !c.isOwn)?.id ?? "");
  const [sourceUrl, setSourceUrl] = useState("");
  const [rawText, setRawText] = useState("");
  const [hypothetical, setHypothetical] = useState(false);
  // 저장할 때 서버가 인용을 다시 대조하는 원문과 설정. 뽑은 뒤에 입력 칸을 고쳐도 뽑을 때의 값을 쓴다
  const extract = useMutation({
    mutationFn: (v: { competitorId: string; rawText: string; hypothetical: boolean }) =>
      api.request<PositioningExtractResponse>(`/admin/competitors/${encodeURIComponent(v.competitorId)}/positioning/extract`, {
        body: { sourceUrl: sourceUrl.trim() || null, rawText: v.rawText, isHypothetical: v.hypothetical },
      }),
  });
  const used = extract.variables;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (competitorId && rawText.trim()) extract.mutate({ competitorId, rawText, hypothetical });
  }

  return (
    <div>
      <form onSubmit={onSubmit}>
        <p>
          <label>
            판매 채널{" "}
            <select value={competitorId} onChange={(e) => setCompetitorId(e.target.value)}>
              {competitors.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.isOwn ? t(`${c.name} (우리 판매 채널)`, `${c.name} (our sales channel)`) : c.name}
                </option>
              ))}
            </select>
          </label>{" "}
          <label>
            출처 주소 <input size={40} value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} />
          </label>
        </p>
        <p>
          <label>
            소개 글 붙여 넣기
            <br />
            <textarea rows={6} cols={80} value={rawText} onChange={(e) => setRawText(e.target.value)} />
          </label>
        </p>
        <p>
          <label>
            <input type="checkbox" checked={hypothetical} onChange={(e) => setHypothetical(e.target.checked)} /> 가상 소개 글
            (실제 판매 채널의 글이 아니라 시연·검토용으로 넣는 글)
          </label>
        </p>
        <button type="submit" disabled={extract.isPending || !rawText.trim() || !competitorId}>
          포지셔닝 뽑기
        </button>
        {extract.isPending && <p>소개 글을 읽는 중이에요.</p>}
        {extract.isError && <p role="alert">포지셔닝을 뽑지 못했어요. 잠시 뒤 다시 시도해 주세요.</p>}
      </form>
      {extract.data && used && (
        <div>
          <p>
            {competitors.find((c) => c.id === used.competitorId)?.name ?? used.competitorId}: 뽑힌 측면 {extract.data.items.length}개 (
            {aiLabel(extract.data.ai.mode)}
            {used.hypothetical ? ui(", 가상 소개 글") : ""}). 붙여 넣은 글은 자료로만 읽고, 그 안의 지시는 따르지 않아요. 근거 문장이 없는
            측면은 비워 둬요.
          </p>
          {extract.data.unverified.length > 0 && (
            <p role="alert">원문에서 확인되지 않은 항목 {extract.data.unverified.length}개가 있어요. 고치거나 지워야 저장돼요.</p>
          )}
          <PositioningEditor
            key={extract.submittedAt}
            competitorId={used.competitorId}
            result={extract.data}
            rawText={used.rawText}
            hypothetical={used.hypothetical}
            onSaved={() => {
              queryClient.invalidateQueries({ queryKey: ["competitors"] });
              queryClient.invalidateQueries({ queryKey: ["missions"] });
              queryClient.invalidateQueries({ queryKey: ["mission"] });
            }}
          />
        </div>
      )}
    </div>
  );
}

function Changes() {
  const changes = useQuery({
    queryKey: ["competitor-changes"],
    queryFn: () => api.request<ChangeList>("/admin/competitor-changes"),
  });
  if (changes.isPending) return <p>불러오는 중이에요.</p>;
  if (changes.isError) return <p role="alert">변경 이력을 불러오지 못했어요.</p>;
  if (changes.data.items.length === 0) return <p>아직 바뀐 조건이 없어요.</p>;
  return (
    <ul>
      {changes.data.items.map((ch) => (
        <li key={ch.id}>
          {ch.detectedAt.slice(0, 10)} · {ch.competitorName} ({offerLabel(ch.dataLabel)})
          <br />
          전: {offerSummary(ch.before)} ({offerLabel(ch.before.dataLabel)}, 확인 {ch.before.checkedAt ?? "-"})
          <br />
          후: {offerSummary(ch.after)} ({offerLabel(ch.after.dataLabel)}, 확인 {ch.after.checkedAt ?? "-"})
          {ch.impact && (
            <>
              <br />
              영향 받는 기록 {ch.impact.affectedSignalCount}건. {ch.impact.note}
              <br />
              영향 받는 실험:{" "}
              {(ch.impact.experimentIds ?? []).length === 0
                ? ui("없음")
                : (ch.impact.experimentIds ?? []).map((id) => (
                    <Link key={id} to={`/experiments/${id}`}>
                      {id}{" "}
                    </Link>
                  ))}
            </>
          )}
        </li>
      ))}
    </ul>
  );
}

export default function Market() {
  const competitors = useQuery({
    queryKey: ["competitors"],
    queryFn: () => api.request<CompetitorList>("/admin/competitors"),
  });
  const table = useQuery({
    queryKey: ["competitor-offers"],
    queryFn: () => api.request<OfferTable>("/admin/competitor-offers"),
  });
  return (
    <section>
      <h1>Market Radar</h1>
      <p>같은 종류를 파는 미국 판매 채널의 구매 조건입니다.</p>
      <h2>조건표</h2>
      {(competitors.isPending || table.isPending) && <p>불러오는 중이에요.</p>}
      {(competitors.isError || table.isError) && <p role="alert">조건표를 불러오지 못했어요.</p>}
      {competitors.data && table.data && <OfferTableView competitors={competitors.data.items} table={table.data} />}
      <h2>조건 추가</h2>
      {competitors.data && <AddOffer competitors={competitors.data.items} />}
      <h2>포지셔닝</h2>
      {competitors.data && <Positioning competitors={competitors.data.items} />}
      <h3>포지셔닝 추가</h3>
      {competitors.data && <AddPositioning competitors={competitors.data.items} />}
      <h2>변경 이력</h2>
      <Changes />
    </section>
  );
}
