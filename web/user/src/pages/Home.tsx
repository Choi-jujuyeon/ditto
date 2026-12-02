import { productName, twinSummary } from "../sample-copy";
import { ui as phrase } from "@shared/i18n";
// 홈 / (docs/07 2-2절). Twin 한 줄 요약과 확인 대기 수, "추천받기", 실험 선택지, 아래 입력창(대화로).
// 서버에 GET /home 이 아직 없어 GET /twin 과 GET /offers 로 채운다. 최근 테스트는 그리지 않는다.
import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router";
import { ApiError } from "@shared/api";
import { api } from "../api";
import type { components } from "../api-types";
import { useTwin } from "./MyTwin";
import { priceText } from "./parts";

type OfferList = components["schemas"]["OfferList"];

function TwinLine() {
  const twin = useTwin();
  if (twin.isPending) return <p>Twin을 불러오는 중이에요.</p>;
  if (twin.isError) {
    if (twin.error instanceof ApiError && twin.error.status === 404) {
      return (
        <p>
          아직 Twin이 없어요. <Link to="/twin/start">Twin 만들기</Link>
        </p>
      );
    }
    return <p role="alert">Twin을 불러오지 못했어요.</p>;
  }
  const pending = twin.data.criteria.filter((c) => !c.confirmed).length;
  return (
    <p>
      {twinSummary(twin.data)}
      {pending > 0 && (
        <>
          {" "}
          · <Link to="/twin/criteria">확인을 기다리는 기준 {pending}개</Link>
        </>
      )}
    </p>
  );
}

function OfferCards() {
  const offers = useQuery({ queryKey: ["offers"], queryFn: () => api.request<OfferList>("/offers") });
  const items = offers.data?.items ?? [];
  if (items.length === 0) return null; // 없으면 이 영역을 그리지 않는다
  return (
    <section aria-label="실험 선택지">
      {items.map((o) => (
        <article key={o.exposureId}>
          <p>{o.title}</p>
          <p>
            {productName(o.product)} · {o.promotion.label} · {priceText(o.product.priceUsd, o.product.id)}
            {o.product.dataLabel === "SAMPLE" && phrase(" (샘플)")}
          </p>
          <Link to="/offers">선택지 보기</Link>
        </article>
      ))}
    </section>
  );
}

export default function Home() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  function submit(e: FormEvent) {
    e.preventDefault();
    const q = text.trim();
    if (q) navigate(`/chat?q=${encodeURIComponent(q)}`);
  }
  return (
    <section>
      <h1>홈</h1>
      <TwinLine />
      <button type="button" onClick={() => navigate("/pick")}>
        추천받기
      </button>
      <OfferCards />
      <form onSubmit={submit}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="이 트리트먼트 위에 선크림을 덧바른 후기가 있어?"
          aria-label="Twin에게 묻기"
        />
        <button type="submit" disabled={!text.trim()}>
          보내기
        </button>
      </form>
    </section>
  );
}
