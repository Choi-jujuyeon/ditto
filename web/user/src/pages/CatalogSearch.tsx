import { brandName, productName } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale, t } from "@shared/i18n";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { CATEGORY_WORDS, catalogKind } from "./parts";

type Product = components["schemas"]["ProductBrief"];
const PAGE_SIZE = 20;

export function PageControls({ total, offset, limit, move }: {
  total: number; offset: number; limit: number; move: (offset: number) => void;
}) {
  if (total <= limit) return null;
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.ceil(total / limit);
  return (
    <div role="group" aria-label={t("결과 페이지", "Result pages")}>
      <button type="button" onClick={() => move(Math.max(0, offset - limit))} disabled={offset === 0}>이전</button>
      <span aria-live="polite">{t(`${page} / ${pages}쪽`, `Page ${page} of ${pages}`)}</span>
      <button type="button" onClick={() => move(offset + limit)} disabled={offset + limit >= total}>다음</button>
    </div>
  );
}

export function CatalogSearch({ onPick }: { onPick?: (product: Product) => void }) {
  const [draft, setDraft] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [offset, setOffset] = useState(0);
  useEffect(() => {
    const timer = window.setTimeout(() => { setSearch(draft.trim()); setOffset(0); }, 250);
    return () => window.clearTimeout(timer);
  }, [draft]);
  const products = useQuery({
    queryKey: ["catalog", search, category, offset],
    queryFn: () => {
      const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
      if (search) params.set("q", search);
      if (category) params.set("category", category);
      return api.request<components["schemas"]["ProductList"]>(`/products?${params}`);
    },
  });
  return (
    <section aria-label="기초 스킨케어 상품 검색">
      <label>상품 검색 <input type="search" value={draft} onChange={e => setDraft(e.target.value)} placeholder="상품명, 브랜드, 영문 성분명" /></label>{" "}
      <label>제품 종류 <select value={category} onChange={e => { setCategory(e.target.value); setOffset(0); }}>
        <option value="">전체</option>
        {Object.entries(CATEGORY_WORDS).map(([key, label]) => <option key={key} value={key}>{phrase(label)}</option>)}
      </select></label>
      {products.isPending && <p role="status">상품을 찾고 있어요.</p>}
      {products.isError && <p role="alert">상품을 불러오지 못했어요. <button type="button" onClick={() => products.refetch()}>다시 시도</button></p>}
      {products.data && <>
        <p role="status">{products.data.total > 0 ? (activeLocale() === "en" ? `Showing ${offset + 1}–${offset + products.data.items.length} of ${products.data.total.toLocaleString('en-US')}` : `총 ${products.data.total.toLocaleString()}개 · ${offset + 1}–${offset + products.data.items.length}번째`) : phrase("찾는 상품이 없어요. 다른 검색어나 종류를 선택해 주세요.")}</p>
        <ul>{products.data.items.map(p => <li key={p.id}>
          {onPick
            ? <button type="button" onClick={() => onPick(p)}>{brandName(p)} · {productName(p)}</button>
            : <Link to={`/products/${p.id}`}>{brandName(p)} · {productName(p)}</Link>}
          {" "}<small>{phrase(CATEGORY_WORDS[p.category])} · {catalogKind(p)}</small>
        </li>)}</ul>
        <PageControls total={products.data.total} limit={PAGE_SIZE} offset={offset} move={setOffset} />
      </>}
    </section>
  );
}
