import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { t } from "@shared/i18n";
import { PageControls } from "../pages/CatalogSearch";
import { brandName, productName } from "../sample-copy";
import { briefImage, categoryWord, searchProducts } from "./data";
import { PAGE_SIZE } from "./search-filter";

export default function IngredientSearch({ onPick }: { onPick: (productId: string) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [search, setSearch] = useState({ term: "", offset: 0 });
  const term = draft.trim();

  useEffect(() => {
    if (term === search.term) return;
    const timer = window.setTimeout(() => setSearch({ term, offset: 0 }), 200);
    return () => window.clearTimeout(timer);
  }, [term, search.term]);

  const products = useQuery({
    queryKey: ["ingredient-product-search", search.term, search.offset],
    queryFn: () => searchProducts(search.term, PAGE_SIZE, search.offset),
    enabled: open && term === search.term,
    staleTime: 30_000,
    retry: false,
  });
  const waiting = term !== search.term || products.isPending;
  const results = !waiting ? products.data : undefined;
  const searchLabel = t("분석할 제품 검색", "Search products to analyze");

  function choose(id: string) {
    input.current?.focus();
    setOpen(false);
    setDraft("");
    setSearch({ term: "", offset: 0 });
    onPick(id);
  }

  return (
    <div
      className="ingredient-search"
      role="search"
      aria-label={searchLabel}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          event.preventDefault();
          input.current?.focus();
          setOpen(false);
        }
      }}
    >
      <label htmlFor="ingredient-product-search">{searchLabel}</label>
      <div className="ingredient-search-field">
        <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <circle cx="10.5" cy="10.5" r="6.5" />
          <path d="m16 16 4.5 4.5" />
        </svg>
        <input
          ref={input}
          id="ingredient-product-search"
          type="search"
          autoComplete="off"
          maxLength={100}
          placeholder={t("제품명이나 브랜드명을 입력하세요", "Enter a product or brand name")}
          aria-controls={open ? "ingredient-search-results" : undefined}
          value={draft}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onChange={(event) => { setDraft(event.target.value); setOpen(true); }}
        />
      </div>
      {open && (
        <div className="ingredient-search-results" id="ingredient-search-results">
          {waiting && <p role="status">{t("제품을 찾고 있어요.", "Searching the catalog…")}</p>}
          {!waiting && products.isError && (
            <p role="alert">
              {t("제품 검색에 실패했어요.", "We couldn’t search the catalog.")}{" "}
              <button type="button" onClick={() => { input.current?.focus(); void products.refetch(); }}>
                {t("다시 시도", "Try again")}
              </button>
            </p>
          )}
          {results && (results.items.length === 0
            ? <p role="status">{t("찾는 제품이 없어요. 다른 이름으로 검색해 보세요.", "No matches. Try another name.")}</p>
            : <>
                <ul aria-label={t("제품 검색 결과", "Product search results")}>
                  {results.items.map(product => (
                    <li key={product.id}>
                      <button type="button" onClick={() => choose(product.id)}>
                        <img src={briefImage(product.category)} alt="" />
                        <span>
                          <strong translate="no">{productName(product)}</strong>
                          <small>
                            <span translate="no">{brandName(product)}</span> · {categoryWord(product.category)}
                            {product.dataLabel === "SAMPLE" && t(" · 샘플", " · Sample")}
                          </small>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
                <PageControls total={results.total} offset={search.offset} limit={PAGE_SIZE} move={offset => {
                  input.current?.focus();
                  setSearch(previous => ({ ...previous, offset }));
                }} />
              </>)}
        </div>
      )}
    </div>
  );
}
