import { useLayoutEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { t, useLocale } from "@shared/i18n";
import { useTitle } from "@shared/ditto/runtime";
import DittoHeader from "./DittoHeader";
import IngredientSearch from "./IngredientSearch";
import { getPick, loadIngredientData, presentProduct, type IngredientData } from "./data";
import { renderIngredients, type IngredientView } from "./wire";
import "./ingredients.css";

function IngredientResult({ data, view, onView }: {
  data: IngredientData;
  view: IngredientView;
  onView: (view: IngredientView) => void;
}) {
  const language = useLocale();
  const breakdown = useRef<HTMLDivElement>(null);
  const product = presentProduct(data.product);
  const views: [IngredientView, string][] = [
    ["twin", t("내 Twin", "My Twin")],
    ["dry", t("건성", "Dry")],
    ["oily", t("지성", "Oily")],
    ["sensitive", t("민감성", "Sensitive")],
  ];

  useLayoutEffect(() => {
    if (breakdown.current) renderIngredients(breakdown.current, data, view);
  }, [data, view, language]);

  return (
    <>
      <section className="ingredient-product" aria-labelledby="ingredient-product-name">
        <img src={product.img} alt="" />
        <div>
          <h2 id="ingredient-product-name" translate="no">{product.full}</h2>
          <p translate="no">{product.brand}</p>
        </div>
        {product.label === "SAMPLE" && <span className="ingredient-sample">{t("샘플", "Sample")}</span>}
      </section>
      {product.ing.length === 0 ? (
        <p className="ingredient-message">{t("등록된 성분 정보가 없어요.", "No ingredient information is listed for this product.")}</p>
      ) : (
        <div className="ingredient-breakdown" ref={breakdown}>
          <div data-dyn="summary" className="ingredient-summary" />
          <div className="ingredient-skin-views" role="group" aria-label={t("피부 타입별로 보기", "View by skin type")}>
            <span>{t("피부 타입별로 보기", "View by skin type")}</span>
            {views.map(([id, label]) => (
              <button key={id} type="button" data-skin-view={id} aria-pressed={view === id} onClick={() => onView(id)}>
                {label}
              </button>
            ))}
          </div>
          <div data-dyn="skin" />
          <div data-dyn="table" />
          <p className="ingredient-source">
            {t(
              "성분은 등록된 상품 자료의 전성분 표기예요. 성분의 목적은 자주 쓰이는 쓰임을 적은 것이고, 피부 반응을 뜻하지 않아요.",
              "Ingredients come from the product label. The functions listed are common cosmetic uses. Your skin may respond differently.",
            )}
          </p>
        </div>
      )}
    </>
  );
}

export default function Ingredients() {
  useTitle("Ditto · 성분 분석");
  const [params, setParams] = useSearchParams();
  const productId = params.get("productId") || null;
  const saved = productId ? null : getPick();
  const viewParam = params.get("view");
  const view = viewParam === "dry" || viewParam === "oily" || viewParam === "sensitive" ? viewParam : "twin";
  const data = useQuery({
    queryKey: ["ingredients", productId, saved?.A, saved?.B],
    queryFn: () => loadIngredientData(productId),
    retry: false,
  });

  function chooseProduct(id: string) {
    if (id === productId) return;
    setParams(previous => {
      const next = new URLSearchParams(previous);
      next.set("productId", id);
      return next;
    }, { preventScrollReset: true });
  }

  function chooseView(nextView: IngredientView) {
    setParams(previous => {
      const next = new URLSearchParams(previous);
      if (nextView === "twin") next.delete("view");
      else next.set("view", nextView);
      return next;
    }, { replace: true, preventScrollReset: true });
  }

  return (
    <div className="ingredient-page">
      <DittoHeader />
      <main className="ingredient-main">
        <IngredientSearch onPick={chooseProduct} />
        <div className="ingredient-heading">
          <div>
            <h1>Ingredients</h1>
            <svg width="220" height="18" viewBox="0 0 188 16" fill="none" aria-hidden="true">
              <path d="M4 9q11-10 22 0t22 0 22 0 22 0 22 0 22 0 22 0" stroke="#2FD18A" strokeWidth="6" strokeLinecap="round" />
            </svg>
            <p>{t("전성분을 내 Twin 기준으로 풀어 봤어요.", "See how this product’s ingredients compare with your Twin’s preferences.")}</p>
          </div>
          <Link className="cta ingredient-try" to="/try">
            {t("Twin에게 발라 보기", "Try on my Twin")}
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M4 10h12M11 5l5 5-5 5" />
            </svg>
          </Link>
        </div>
        {data.data ? (
          <IngredientResult data={data.data} view={view} onView={chooseView} />
        ) : data.isError && !data.isFetching ? (
          <div className="ingredient-message" role="alert">
            {t("성분 정보를 불러오지 못했어요.", "We couldn’t load this product’s ingredients.")}{" "}
            <button type="button" onClick={() => void data.refetch()}>{t("다시 시도", "Try again")}</button>
          </div>
        ) : (
          <p className="ingredient-message" role="status">{t("성분 정보를 불러오는 중이에요.", "Loading ingredient information…")}</p>
        )}
      </main>
    </div>
  );
}
