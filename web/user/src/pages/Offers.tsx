import { productName } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// 실험 선택지 /offers (docs/07 2-11절). 카드: 왜 보이는지, 상품, 혜택, 고를 수 있는 샘플.
// Twin이 권하지 않는 샘플은 고를 수 없게 하고 이유를 적는다. 버튼: 이걸로 할게요, 보류(이유 입력).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { priceText } from "./parts";
import { api } from "../api";
import type { components } from "../api-types";

type Offer = components["schemas"]["Offer"];
type OfferList = components["schemas"]["OfferList"];
type OfferRespondResponse = components["schemas"]["OfferRespondResponse"];

const OUTCOME: Record<string, string> = {
  SHOWN: "",
  CHOSEN: "구매 후보로 담았어요.",
  HELD: "보류했어요.",
  DISMISSED: "닫았어요.",
};

function OfferCard({ offer }: { offer: Offer }) {
  const queryClient = useQueryClient();
  const [sample, setSample] = useState<string>("");
  const [holding, setHolding] = useState(false);
  const [reason, setReason] = useState("");
  const respond = useMutation({
    mutationFn: (body: { outcome: "CHOSEN" | "HELD" | "DISMISSED"; sampleProductId?: string; reasonText?: string }) =>
      api.request<OfferRespondResponse>(`/offers/${offer.exposureId}/respond`, { body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["offers"] }),
  });
  const done = offer.outcome !== "SHOWN";
  const needSample = (offer.sampleOptions?.length ?? 0) > 0;
  return (
    <article>
      <h2>{offer.title}</h2>
      <p>{offer.description}</p>
      <p>
        {productName(offer.product)} · {offer.promotion.label} · {priceText(offer.product.priceUsd, offer.product.id)}
        {offer.product.dataLabel === "SAMPLE" && phrase(" (샘플)")} · 실험 중인 혜택
      </p>
      {needSample && (
        <fieldset disabled={done || respond.isPending}>
          <legend>고를 수 있는 샘플</legend>
          {offer.sampleOptions?.map((s) => (
            <p key={s.id}>
              <label>
                <input
                  type="radio"
                  name={`sample-${offer.exposureId}`}
                  disabled={!s.twinOk}
                  checked={sample === s.id}
                  onChange={() => setSample(s.id)}
                />
                {s.name}
                {!s.twinOk && (activeLocale() === "en" ? ` · Your Twin suggests skipping this: ${s.twinNote ?? 'It doesn’t meet a required preference.'}` : ` · Twin이 권하지 않음: ${s.twinNote ?? "필수 조건에 걸려요"}`)}
              </label>
            </p>
          ))}
        </fieldset>
      )}
      {done && <p>{OUTCOME[offer.outcome]}</p>}
      {!done && (
        <p>
          <button
            type="button"
            disabled={respond.isPending || (needSample && !sample)}
            onClick={() => respond.mutate({ outcome: "CHOSEN", ...(sample ? { sampleProductId: sample } : {}) })}
          >
            이걸로 할게요
          </button>{" "}
          <button type="button" disabled={respond.isPending} onClick={() => setHolding(!holding)}>
            보류
          </button>{" "}
          <button type="button" disabled={respond.isPending} onClick={() => respond.mutate({ outcome: "DISMISSED" })}>
            닫기
          </button>
        </p>
      )}
      {!done && holding && (
        <p>
          <label>
            보류하는 이유
            <br />
            <textarea rows={2} cols={50} value={reason} placeholder="예: 아직 안 맞을까 봐요" onChange={(e) => setReason(e.target.value)} />
          </label>
          <br />
          <button
            type="button"
            disabled={respond.isPending}
            onClick={() => respond.mutate({ outcome: "HELD", ...(reason.trim() ? { reasonText: reason.trim() } : {}) })}
          >
            보류 보내기
          </button>
        </p>
      )}
      {respond.isPending && <p>보내는 중이에요.</p>}
      {respond.isError && <p role="alert">보내지 못했어요. 다시 시도해 주세요.</p>}
    </article>
  );
}

export default function Offers() {
  const offers = useQuery({ queryKey: ["offers"], queryFn: () => api.request<OfferList>("/offers") });
  return (
    <section>
      <h1>실험 선택지</h1>
      {offers.isPending && <p>불러오는 중이에요.</p>}
      {offers.isError && <p role="alert">선택지를 불러오지 못했어요.</p>}
      {offers.data && offers.data.items.length === 0 && (
        <p>지금 보여 드릴 실험 혜택이 없어요. 설정에서 실험 참여를 켜 두면 새 혜택을 먼저 보여 드려요.</p>
      )}
      {offers.data?.items.map((o) => <OfferCard key={o.exposureId} offer={o} />)}
    </section>
  );
}
