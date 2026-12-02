import { getLocale, ui } from "@shared/i18n";
// Launch Test 목록과 새 테스트 /admin/launch (docs/08 2-2-1절). 꾸미지 않는다(팀 디자인이 따로 온다).
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation, useNavigate } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { LAUNCH_STATUS, PRODUCT_CATEGORY_LABEL } from "./labels";

type LaunchTest = components["schemas"]["LaunchTest"];
type LaunchTestList = components["schemas"]["LaunchTestList"];
type ProductConcept = components["schemas"]["ProductConcept"];
type Category = ProductConcept["category"];

const CATEGORIES = Object.keys(PRODUCT_CATEGORY_LABEL) as Category[];

// 시연용 예시: 향료 표기가 있는 가벼운 선크림. 전성분은 시드 상품의 표기 방식을 참고해 만든 가상 값이다.
const EXAMPLE: Form = {
  name: "가벼운 데일리 선크림",
  category: "SUNSCREEN",
  texture: "light",
  scent: "floral",
  finish: "natural",
  fullIngredients:
    "Water, Ethylhexyl Methoxycinnamate, Propanediol, Niacinamide, Butylene Glycol, Glycerin, " +
    "Diethylamino Hydroxybenzoyl Hexyl Benzoate, Panthenol, Carbomer, Arginine, 1,2-Hexanediol, Fragrance, Tocopherol",
  keyIngredients: "Niacinamide, Panthenol",
  priceUsd: "19",
  volumeMl: "50",
};

type Form = {
  name: string;
  category: Category;
  texture: string;
  scent: string;
  finish: string;
  fullIngredients: string;
  keyIngredients: string;
  priceUsd: string;
  volumeMl: string;
};

const EMPTY: Form = {
  name: "",
  category: "SUNSCREEN",
  texture: "",
  scent: "",
  finish: "",
  fullIngredients: "",
  keyIngredients: "",
  priceUsd: "",
  volumeMl: "",
};

function toConcept(f: Form): ProductConcept {
  const num = (v: string) => (v.trim() === "" ? null : Number(v));
  const keys = f.keyIngredients
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return {
    name: f.name.trim(),
    category: f.category,
    texture: f.texture.trim() || null,
    scent: f.scent.trim() || null,
    finish: f.finish.trim() || null,
    fullIngredients: f.fullIngredients.trim() || null,
    keyIngredients: keys.length ? keys : null,
    priceUsd: num(f.priceUsd),
    volumeMl: num(f.volumeMl),
  };
}

// 상세 화면의 "전성분을 넣어 새 테스트 만들기"가 넘긴 콘셉트로 입력 칸을 채운다
function fromConcept(c: ProductConcept): Form {
  return {
    name: c.name,
    category: c.category,
    texture: c.texture ?? "",
    scent: c.scent ?? "",
    finish: c.finish ?? "",
    fullIngredients: c.fullIngredients ?? "",
    keyIngredients: (c.keyIngredients ?? []).join(", "),
    priceUsd: c.priceUsd == null ? "" : String(c.priceUsd),
    volumeMl: c.volumeMl == null ? "" : String(c.volumeMl),
  };
}

function NewTest() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const from = (useLocation().state as { concept?: ProductConcept } | null)?.concept;
  const [form, setForm] = useState<Form>(from ? fromConcept(from) : EMPTY);
  const fullRef = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (from) fullRef.current?.focus();
  }, [from]);
  const create = useMutation({
    mutationFn: (concept: ProductConcept) => api.request<LaunchTest>("/admin/launch-tests", { body: { concept } }),
    onSuccess: (lt) => {
      queryClient.invalidateQueries({ queryKey: ["launch-tests"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      navigate(`/launch/${lt.id}`);
    },
  });
  const set = (key: keyof Form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });
  const noIngredients = !form.fullIngredients.trim() && !form.keyIngredients.trim();
  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (form.name.trim() && !noIngredients) create.mutate(toConcept(form));
  }
  const err = create.error instanceof ApiError ? create.error.message : ui("테스트를 만들지 못했어요. 다시 시도해 주세요.");

  return (
    <form onSubmit={onSubmit}>
      <h2>새 테스트</h2>
      <p>
        <button type="button" onClick={() => setForm({ ...EXAMPLE, name: ui(EXAMPLE.name) })}>
          예시 콘셉트 채우기
        </button>{" "}
        향료 표기가 있는 가벼운 선크림(가상 콘셉트)
      </p>
      <p>
        <label>
          제품 이름 <input value={form.name} onChange={set("name")} required maxLength={200} />
        </label>
      </p>
      <p>
        <label>
          종류{" "}
          <select value={form.category} onChange={set("category")}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {ui(PRODUCT_CATEGORY_LABEL[c])}
              </option>
            ))}
          </select>
        </label>
      </p>
      <p>
        <label>
          제형 <input value={form.texture} onChange={set("texture")} placeholder="light, moist, rich" />
        </label>{" "}
        <label>
          향 <input value={form.scent} onChange={set("scent")} placeholder="none, floral, herbal" />
        </label>{" "}
        <label>
          마무리감 <input value={form.finish} onChange={set("finish")} placeholder="natural, matte, dewy" />
        </label>
      </p>
      <p>
        <label htmlFor="lt-full">전성분 표기(붙여 넣기)</label>
        <br />
        <textarea
          id="lt-full"
          ref={fullRef}
          rows={4}
          cols={90}
          value={form.fullIngredients}
          onChange={set("fullIngredients")}
        />
      </p>
      <p>
        <label>
          주요 성분(쉼표로 나눔) <input size={50} value={form.keyIngredients} onChange={set("keyIngredients")} />
        </label>
      </p>
      <p>
        <label>
          가격(달러) <input type="number" min={0} step="0.01" value={form.priceUsd} onChange={set("priceUsd")} />
        </label>{" "}
        <label>
          용량(mL) <input type="number" min={0} value={form.volumeMl} onChange={set("volumeMl")} />
        </label>
      </p>
      {noIngredients && <p>전성분 표기나 주요 성분 가운데 하나는 적어 주세요.</p>}
      <button type="submit" disabled={create.isPending || !form.name.trim() || noIngredients}>
        계획 세우기
      </button>
      {create.isPending && <p>트렌드에서 관련 항목을 고르는 중이에요.</p>}
      {create.isError && <p role="alert">{err}</p>}
    </form>
  );
}

export default function LaunchTestsPage() {
  const list = useQuery({ queryKey: ["launch-tests"], queryFn: () => api.request<LaunchTestList>("/admin/launch-tests") });
  return (
    <section>
      <h1>Launch Test</h1>
      <p>신제품 콘셉트를 소비자 Twin 전체에 돌려 보는 가상 평가입니다. 실제 판매 반응과 비교한 적이 없습니다.</p>
      <NewTest />
      <h2>테스트 목록</h2>
      {list.isPending && <p>불러오는 중이에요.</p>}
      {list.isError && <p role="alert">목록을 불러오지 못했어요.</p>}
      {list.data && list.data.items.length === 0 && <p>아직 만든 테스트가 없어요. 위에서 콘셉트를 적어 시작해 보세요.</p>}
      {list.data && list.data.items.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>제품</th>
              <th>상태</th>
              <th>평가한 Twin</th>
              <th>별로(원안)</th>
              <th>별로(수정안)</th>
              <th>만든 시각</th>
            </tr>
          </thead>
          <tbody>
            {list.data.items.map((t) => (
              <tr key={t.id}>
                <td>
                  <Link to={`/launch/${t.id}`}>{t.title}</Link>
                  {" · "}<Link to={`/test/${t.status === "WAITING_PLAN" ? 2 : 3}?id=${encodeURIComponent(t.id)}`}>
                    {t.status === "WAITING_PLAN" ? ui("조사 계획") : ui("개별 설문 결과")}
                  </Link>
                </td>
                <td>{ui(LAUNCH_STATUS[t.status] ?? t.status)}</td>
                <td>{t.evaluated ?? "-"}</td>
                <td>{t.lowCount ?? "-"}</td>
                <td>{t.revisedLowCount ?? "-"}</td>
                <td>{new Date(t.createdAt).toLocaleString(getLocale() === "en" ? "en-US" : "ko-KR")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
