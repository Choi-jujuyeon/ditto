import { brandName, productName } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// Twin Review /reviews, /products/:id (docs/07 2-7절). 꾸미지 않고 기능과 구조만.
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { CatalogSearch } from "./CatalogSearch";
import { ProductEvidence } from "./ProductEvidence";
import { priceText, AiNote, CATEGORY_WORDS, SampleMark, errorText } from "./parts";

type S = components["schemas"];

export default function Reviews() {
  return <section><h1>리뷰</h1><CatalogSearch /></section>;
}

function Highlight({ text, quote }: { text: string; quote: string }) {
  const at = quote ? text.indexOf(quote) : -1;
  if (at < 0) return <span>{text}</span>;
  return (
    <span>
      {text.slice(0, at)}
      <mark>{quote}</mark>
      {text.slice(at + quote.length)}
    </span>
  );
}

function ReviewCard({ productId, r }: { productId: string; r: S["MatchedReview"] }) {
  const [open, setOpen] = useState(false);
  const helpful = useMutation({
    mutationFn: () =>
      api.request<void>(`/products/${productId}/reviews/${r.reviewId}/helpful`, { body: { helpful: true } }),
  });
  const quote = r.keyQuote.verified ? r.keyQuote.text : "";
  const sameRoutine = r.usedWith.some((u) => u.isInMyRoutine);
  return (
    <article>
      <p>
        {r.matched.map((m) => (
          <span key={m.key + m.label}>[{m.label}] </span>
        ))}
        {r.unmatched.map((m) => (
          <span key={m.key + m.label}>[다름: {m.label}] </span>
        ))}
        {sameRoutine && <span>내 루틴과 같은 조합</span>}
      </p>
      {r.translatedText ? <p>{r.translatedText}</p> : <Highlight text={r.originalText} quote={quote} />}
      {r.translatedText && (
        <button type="button" onClick={() => setOpen(!open)}>
          {open ? phrase("원문 접기") : phrase("원문 보기")}
        </button>
      )}
      {open && r.translatedText && (
        <p lang={r.lang}>
          <Highlight text={r.originalText} quote={quote} />
        </p>
      )}
      {r.usedWith.length > 0 && (
        <p>같이 쓴 제품: {r.usedWith.map((u) => `${phrase(CATEGORY_WORDS[u.category])}(${u.text})`).join(", ")}</p>
      )}
      <p>
        {r.rating != null && (activeLocale() === "en" ? `Rating: ${r.rating} · ` : `별점 ${r.rating} · `)}
        <SampleMark label={r.dataLabel} />
      </p>
      <button type="button" onClick={() => helpful.mutate()} disabled={helpful.isPending || helpful.isSuccess}>
        {helpful.isSuccess ? phrase("고마워요") : phrase("도움이 됐어요")}
      </button>
      {helpful.isError && <span role="alert"> {errorText(helpful.error)}</span>}
    </article>
  );
}

export function ProductPage() {
  const { id = "" } = useParams();
  const [all, setAll] = useState(false);
  const product = useQuery({
    queryKey: ["product", id],
    queryFn: () => api.request<S["ProductDetail"]>(`/products/${id}`),
  });
  const matched = useQuery({
    queryKey: ["matched", id, all, activeLocale()],
    queryFn: () => api.request<S["MatchedReviewList"]>(`/products/${id}/reviews/matched?limit=${all ? 20 : 5}`),
  });
  if (product.isPending) return <p>불러오는 중이에요.</p>;
  if (product.isError) return <p role="alert">상품을 불러오지 못했어요.</p>;
  const p = product.data;
  return (
    <section>
      <h1>
        {productName(p)}
        <SampleMark label={p.dataLabel} />
      </h1>
      <p>
        {brandName(p)} · {phrase(CATEGORY_WORDS[p.category])} · {priceText(p.priceUsd, p.id)}
        {p.volumeMl ? ` · ${p.volumeMl}mL` : ""}
      </p>
      <ProductEvidence key={p.id} product={p} />
      {p.promotions.length > 0 && (
        <ul>
          {p.promotions.map((x) => (
            <li key={x.id}>진행 중인 혜택: {x.label}</li>
          ))}
        </ul>
      )}
      <h2>나와 비슷한 사람의 후기</h2>
      {matched.isPending && <p>후기를 찾고 있어요.</p>}
      {matched.isError && <p role="alert">후기를 불러오지 못했어요.</p>}
      {matched.data && (
        <>
          {matched.data.insufficient && (
            <p>
              조건이 비슷한 후기가 아직 적어요.{" "}
              {!all && (
                <button type="button" onClick={() => setAll(true)}>
                  맞춤 후기 더 보기
                </button>
              )}
            </p>
          )}
          {matched.data.items.length === 0 && <p>맞춤 비교에 쓸 수 있는 후기 원문이 아직 없어요.</p>}
          {matched.data.items.map((r) => (
            <ReviewCard key={r.reviewId} productId={id} r={r} />
          ))}
          <AiNote ai={matched.data.ai} />
        </>
      )}
      <p>
        <Link to={`/chat?productId=${id}`}>이 상품 물어보기</Link>
      </p>
    </section>
  );
}
