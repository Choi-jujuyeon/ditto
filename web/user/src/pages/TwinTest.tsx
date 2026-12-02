import { productName } from "../sample-copy";
import { ui as phrase } from "@shared/i18n";
// Twin Test /test, /test/:id (docs/07 2-8절). 고르기와 결과.
import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { CatalogSearch } from "./CatalogSearch";
import { AiNote, CATEGORY_WORDS, EVIDENCE_WORDS, FIT_WORDS, SampleMark, errorText } from "./parts";

type S = components["schemas"];
type Kind = S["TwinTestRequest"]["kind"];

const KINDS: { kind: Kind; label: string }[] = [
  { kind: "PRODUCT", label: "이 상품만" },
  { kind: "COMBINATION", label: "지금 쓰는 것과 같이" },
  { kind: "SET", label: "세트" },
  { kind: "PROMOTION", label: "혜택" },
];
const DIMENSION_WORDS: Record<string, string> = {
  PRODUCT_FIT: "제품 적합도",
  COMBO_FIT: "조합",
  LIFESTYLE_FIT: "생활 습관",
  OVERLAP: "가진 제품과 중복",
  BENEFIT: "혜택",
  REGRET_RISK: "후회 위험",
};
const SUGGESTION_WORDS: Record<string, string> = {
  BUY: "사도 괜찮아요",
  BUY_SINGLE_INSTEAD: "세트 대신 단품을 권해요",
  LOOK_FOR_OTHERS: "다른 상품을 보세요",
  HOLD: "지금은 보류해요",
};

function AlternativeLink({ id }: { id: string }) {
  const result = useQuery({ queryKey: ["product", id], queryFn: () => api.request<S["ProductDetail"]>(`/products/${id}`) });
  return <Link to={`/products/${id}`}>{result.data?.name ?? phrase("대안 상품 상세")}</Link>;
}

export function TestResultView({ test }: { test: S["TwinTestOut"] }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section>
      <h1>
        {productName(test.product)} 테스트 결과
        <SampleMark label={test.product.dataLabel} />
      </h1>
      <ul>
        {test.result.dimensions.map((d) => (
          <li key={d.key}>
            <button type="button" onClick={() => setOpen(open === d.key ? null : d.key)}>
              {phrase(DIMENSION_WORDS[d.key])}: {phrase(FIT_WORDS[d.level])}
            </button>{" "}
            {d.summary}
            {d.noDirectReview && <span> 이 조합을 같이 쓴 후기는 아직 없어요.</span>}
            {open === d.key && (
              <ul>
                {(d.evidence ?? []).length === 0 && <li>근거로 보여 줄 후기가 없어요.</li>}
                {(d.evidence ?? []).map((e, i) => (
                  <li key={e.reviewId ?? i}>
                    {phrase(EVIDENCE_WORDS[e.level])}: {e.quote ? `"${e.quote}"` : e.note}
                    {e.quote && !e.quoteVerified && phrase(" (원문 확인 안 됨)")}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
      {test.result.regretRisks.length > 0 && (
        <>
          <h2>후회할 수 있는 점</h2>
          <ul>
            {test.result.regretRisks.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </>
      )}
      <h2>제안: {phrase(SUGGESTION_WORDS[test.result.suggestion])}</h2>
      {test.result.alternatives.length > 0 && <><h3>대신 볼 상품</h3><ul>{test.result.alternatives.map(id => <li key={id}><AlternativeLink id={id} /></li>)}</ul></>}
      <AiNote ai={test.ai} />
      <Link to="/test">다른 테스트 하기</Link>
    </section>
  );
}

export function TestResultPage() {
  const { id } = useParams();
  const test = useQuery({
    queryKey: ["twin-test", id],
    queryFn: () => api.request<S["TwinTestOut"]>(`/twin/tests/${id}`),
  });
  if (test.isPending) return <p>불러오는 중이에요.</p>;
  if (test.isError) return <p role="alert">테스트 결과를 불러오지 못했어요.</p>;
  return <TestResultView test={test.data} />;
}

export default function TwinTest() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const routine = useQuery({ queryKey: ["routine"], queryFn: () => api.request<S["RoutineList"]>("/routine") });
  const [productId, setProductId] = useState(() => params.get("productId") ?? "");
  const selected = useQuery({
    queryKey: ["product", productId], enabled: !!productId,
    queryFn: () => api.request<S["ProductDetail"]>(`/products/${productId}`),
  });
  const [kind, setKind] = useState<Kind>("PRODUCT");
  const [withIds, setWithIds] = useState<string[]>([]);

  // 같이 쓸 제품은 루틴에서 미리 골라 둔다
  useEffect(() => {
    if (routine.data) {
      setWithIds(routine.data.items.flatMap((i) => (i.product && i.status === "IN_USE" ? [i.product.id] : [])));
    }
  }, [routine.data]);

  const run = useMutation({
    mutationFn: (body: S["TwinTestRequest"]) => api.request<S["TwinTestOut"]>("/twin/tests", { method: "POST", body }),
    onSuccess: (data) => navigate(`/test/${data.id}`),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    run.mutate({
      kind,
      productId,
      withProductIds: kind === "COMBINATION" && withIds.length ? withIds.filter((id) => id !== productId) : null,
    });
  }

  const routineProducts = routine.data?.items.filter((i) => i.product) ?? [];

  return (
    <form onSubmit={submit}>
      <h1>Twin Test</h1>
      {productId ? <div>
        {selected.isPending && <p role="status">선택한 제품을 불러오고 있어요.</p>}
        {selected.isError && <p role="alert">해당 상품을 찾을 수 없어요. 다른 제품을 선택해 주세요.</p>}
        {selected.data && <p>선택한 상품 · {productName(selected.data)} ({phrase(CATEGORY_WORDS[selected.data.category])})</p>}
        <button type="button" onClick={() => setProductId("")}>다른 제품 선택</button>
      </div> : <CatalogSearch onPick={p => setProductId(p.id)} />}
      <fieldset>
        <legend>테스트 종류</legend>
        {KINDS.map((k) => (
          <label key={k.kind}>
            <input type="radio" name="kind" checked={kind === k.kind} onChange={() => setKind(k.kind)} />
            {phrase(k.label)}
          </label>
        ))}
      </fieldset>
      {kind === "COMBINATION" && (
        <fieldset>
          <legend>같이 쓸 제품</legend>
          {routineProducts.length === 0 && <p>루틴에 등록한 상품이 없어요. 비워 두면 루틴의 종류로 봐요.</p>}
          {routineProducts.map((i) => (
            <label key={i.id}>
              <input
                type="checkbox"
                checked={withIds.includes(i.product!.id)}
                onChange={() =>
                  setWithIds(
                    withIds.includes(i.product!.id)
                      ? withIds.filter((x) => x !== i.product!.id)
                      : [...withIds, i.product!.id],
                  )
                }
              />
              {productName(i.product!)}
            </label>
          ))}
        </fieldset>
      )}
      <button type="submit" disabled={!selected.data || run.isPending}>
        {run.isPending ? phrase("후기를 찾고 있어요") : phrase("테스트하기")}
      </button>
      {run.isError && <p role="alert">{errorText(run.error)}</p>}
    </form>
  );
}
