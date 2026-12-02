import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { PageControls } from "./CatalogSearch";

const PAGE_SIZE = 5;

export function ProductEvidence({ product }: { product: components["schemas"]["ProductDetail"] }) {
  const [offset, setOffset] = useState(0);
  const [skin, setSkin] = useState("");
  const external = product.dataLabel === "REAL";
  const sources = useQuery({
    queryKey: ["catalog-sources", product.id, skin, offset],
    queryFn: () => {
      const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
      if (skin) params.set("skinType", skin);
      return api.request<components["schemas"]["ProductSources"]>(`/products/${product.id}/sources?${params}`);
    },
    enabled: external,
  });
  const evidence = sources.data?.productEvidence;
  const label = evidence?.ingredient_label;
  const related = evidence?.historical_product_id;
  const current = evidence?.current_product_id;
  const dataset = sources.data?.dataset;
  return (
    <section aria-label="상품 근거">
      <h2>전성분</h2>
      {product.dataLabel === "SAMPLE" && <p>시연용 상품 성분표</p>}
      <p>{typeof label === "string" ? label : product.fullIngredients || phrase("성분 표기 확인 필요")}</p>
      {typeof evidence?.price_as_of === "string" && <p>가격 확인 시점 · {evidence.price_as_of}</p>}
      {product.usageNote && <p>{product.usageNote}</p>}
      {sources.data?.sourceUrl && <p><a href={sources.data.sourceUrl} target="_blank" rel="noreferrer">상품 자료 출처</a></p>}
      {dataset && <p>자료 출처: <a href={dataset.url} target="_blank" rel="noreferrer">{dataset.name}</a>{dataset.uploader ? ` (${dataset.uploader})` : ""} · 올린 사람이 표기한 라이선스: {dataset.licenseUrl && dataset.licenseAsListed ? <a href={dataset.licenseUrl} target="_blank" rel="noreferrer">{dataset.licenseAsListed}</a> : dataset.licenseAsListed ?? phrase("표기 없음")}</p>}
      {typeof related === "string" && <p><Link to={`/products/${related}`}>2023년 상품의 성분표와 당시 후기</Link></p>}
      {typeof current === "string" && <p><Link to={`/products/${current}`}>별도로 확인한 미국 판매 옵션</Link></p>}
      {external && <details>
        <summary>이 상품 ID의 외부 후기 기록{sources.data && !skin ? (activeLocale() === "en" ? ` (${sources.data.total.toLocaleString('en-US')} records)` : ` (${sources.data.total.toLocaleString()}건)`) : ""}</summary>
        <label>작성자가 밝힌 피부 타입 <select value={skin} onChange={e => { setSkin(e.target.value); setOffset(0); }}>
          <option value="">전체</option><option value="dry">건성</option><option value="oily">지성</option>
          <option value="combination">복합성</option><option value="normal">중성</option>
        </select></label>
        {sources.isPending && <p role="status">출처를 조회하고 있어요.</p>}
        {sources.isError && <p role="alert">출처를 불러오지 못했어요. <button type="button" onClick={() => sources.refetch()}>다시 시도</button></p>}
        {sources.data && <>
          <p>{sources.data.total ? (activeLocale() === "en" ? `${sources.data.total.toLocaleString('en-US')} records` : `${sources.data.total.toLocaleString()}건`) : phrase("이 조건으로 연결된 외부 후기 기록이 없어요.")}</p>
          <ul>{sources.data.items.map(r => <li key={r.id}>
            <strong>별점 {r.rating ?? phrase("미기재")}</strong> · {r.submittedOn ?? phrase("작성일 미상")} · {r.skinType ?? phrase("피부 타입 미기재")}
            {r.originalText ? <blockquote>{r.originalText}</blockquote> : <p>원문은 이 환경에 포함되지 않았어요.</p>}
            <small>{r.sourceFile} · 원본 {r.recordNumber.toLocaleString()}행</small>
          </li>)}</ul>
          <PageControls total={sources.data.total} offset={offset} limit={PAGE_SIZE} move={setOffset} />
        </>}
      </details>}
    </section>
  );
}
