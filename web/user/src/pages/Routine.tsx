import { productName } from "../sample-copy";
import { ui as phrase } from "@shared/i18n";
// 루틴 /routine (docs/07 2-6절). 아침·저녁 두 줄, 위아래 버튼으로 순서, 상품 검색이나 이름으로 넣기, 상태 고르기.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import type { components } from "../api-types";
import { CatalogSearch } from "./CatalogSearch";
import { CATEGORY_WORDS, SampleMark, errorText } from "./parts";

type S = components["schemas"];
type Item = S["RoutineItem"];
type Category = Item["category"];

const STATUS_WORDS: Record<string, string> = { IN_USE: "쓰는 중", OWNED: "갖고만 있음", STOPPED: "그만 씀" };
const SLOTS: { slot: Item["slot"]; label: string }[] = [
  { slot: "AM", label: "아침" },
  { slot: "PM", label: "저녁" },
  { slot: "BOTH", label: "아침과 저녁" },
];

function useInvalidate() {
  const queryClient = useQueryClient();
  return () => {
    queryClient.invalidateQueries({ queryKey: ["routine"] });
    queryClient.invalidateQueries({ queryKey: ["twin"] });
  };
}

function Row({ item, prev, next }: { item: Item; prev?: Item; next?: Item }) {
  const done = useInvalidate();
  const patch = useMutation({
    mutationFn: ({ id, body }: { id: string; body: S["RoutineItemPatch"] }) =>
      api.request<Item>(`/routine/items/${id}`, { method: "PATCH", body }),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: () => api.request<void>(`/routine/items/${item.id}`, { method: "DELETE" }),
    onSuccess: done,
  });
  function swap(other?: Item) {
    if (!other) return;
    patch.mutate({ id: item.id, body: { stepOrder: other.stepOrder } });
    patch.mutate({ id: other.id, body: { stepOrder: item.stepOrder } });
  }
  return (
    <li>
      {item.stepOrder}. {item.product ? productName(item.product) : item.customName} ({phrase(CATEGORY_WORDS[item.category])})
      <SampleMark label={item.product?.dataLabel} />{" "}
      <select
        value={item.status}
        onChange={(e) => patch.mutate({ id: item.id, body: { status: e.target.value as Item["status"] } })}
        aria-label="상태"
      >
        {Object.entries(STATUS_WORDS).map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
      <button type="button" onClick={() => swap(prev)} disabled={!prev}>
        위로
      </button>
      <button type="button" onClick={() => swap(next)} disabled={!next}>
        아래로
      </button>
      <button type="button" onClick={() => window.confirm(phrase("이 제품을 루틴에서 뺄까요?")) && remove.mutate()}>
        빼기
      </button>
      {(patch.isError || remove.isError) && <span role="alert"> {errorText(patch.error ?? remove.error)}</span>}
    </li>
  );
}

function AddForm() {
  const done = useInvalidate();
  const [selectedName, setSelectedName] = useState("");
  const [productId, setProductId] = useState("");
  const [customName, setCustomName] = useState("");
  const [category, setCategory] = useState<Category>("MOISTURIZER");
  const [slot, setSlot] = useState<Item["slot"]>("AM");
  const add = useMutation({
    mutationFn: (body: S["RoutineItemCreate"]) => api.request<Item>("/routine/items", { method: "POST", body }),
    onSuccess: () => {
      setProductId("");
      setCustomName("");
      setSelectedName("");
      done();
    },
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    add.mutate({ productId: productId || null, customName: customName.trim() || null, category, slot });
  }
  return (
    <form onSubmit={submit}>
      <h2>제품 넣기</h2>
      {productId ? <p>
        선택한 제품 · {selectedName} <button type="button" onClick={() => { setProductId(""); setSelectedName(""); }}>제품 변경</button>
      </p> : <CatalogSearch onPick={p => {
        setProductId(p.id);
        setSelectedName(p.name);
        setCategory(p.category);
        setCustomName("");
      }} />}
      <label>
        또는 이름 직접 적기
        <input value={customName} disabled={!!productId} onChange={(e) => setCustomName(e.target.value)} />
      </label>
      <br />
      <label>
        종류
        <select value={category} disabled={!!productId} onChange={(e) => setCategory(e.target.value as Category)}>
          {Object.entries(CATEGORY_WORDS).map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
      </label>
      <label>
        언제
        <select value={slot} onChange={(e) => setSlot(e.target.value as Item["slot"])}>
          {SLOTS.map((s) => (
            <option key={s.slot} value={s.slot}>
              {phrase(s.label)}
            </option>
          ))}
        </select>
      </label>
      <br />
      <button type="submit" disabled={add.isPending || (!productId && !customName.trim())}>
        넣기
      </button>
      {add.isError && <p role="alert">{errorText(add.error)}</p>}
    </form>
  );
}

export default function Routine() {
  const routine = useQuery({ queryKey: ["routine"], queryFn: () => api.request<S["RoutineList"]>("/routine") });
  if (routine.isPending) return <p>불러오는 중이에요.</p>;
  if (routine.isError) return <p role="alert">루틴을 불러오지 못했어요.</p>;
  const items = routine.data.items;
  return (
    <section>
      <h1>루틴</h1>
      {items.length === 0 && <p>등록한 제품이 없어요. 아래에서 지금 쓰는 제품을 넣어 주세요.</p>}
      {SLOTS.map(({ slot, label }) => {
        const rows = items.filter((i) => i.slot === slot).sort((a, b) => a.stepOrder - b.stepOrder);
        if (rows.length === 0) return null;
        return (
          <div key={slot}>
            <h2>{phrase(label)}</h2>
            <ul>
              {rows.map((item, i) => (
                <Row key={item.id} item={item} prev={rows[i - 1]} next={rows[i + 1]} />
              ))}
            </ul>
          </div>
        );
      })}
      <AddForm />
    </section>
  );
}
