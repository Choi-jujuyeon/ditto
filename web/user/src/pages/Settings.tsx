import { ui as phrase } from "@shared/i18n";
// 설정 /settings (docs/07 2-12절). 동의 세 가지를 따로 켜고 끈다. 데모 계정 표시와 로그아웃.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { ME_KEY, useMe, useSignOut, type Me } from "../auth";
import type { components } from "../api-types";

type Consents = components["schemas"]["Consents"];

const CONSENT_ITEMS: { key: keyof Consents; label: string; description: string }[] = [
  {
    key: "personalization",
    label: "개인 추천",
    description: "내 Twin과 루틴으로 후기, 평가, 추천을 맞춰 보여 줘요.",
  },
  {
    key: "marketing",
    label: "마케팅 집계",
    description: "구매를 미룬 이유를 이름 없이 모아 상품과 혜택을 정하는 데 써요. 끄면 그 뒤 기록은 집계에서 빠져요.",
  },
  {
    key: "experiment",
    label: "실험 참여",
    description: "새 혜택을 먼저 보여 드리고 고른 결과를 실험에 반영해요. 끄면 실험 선택지가 보이지 않아요.",
  },
];

function BrandResearchConsent({ userId }: { userId: string }) {
  type Preference = components["schemas"]["BrandResearchPreference"];
  const cache = useQueryClient();
  const key = ["brand-research-consent", userId];
  const preference = useQuery({
    queryKey: key, queryFn: () => api.request<Preference>("/me/brand-research-consent"),
  });
  const update = useMutation({
    mutationFn: (body: Preference) => api.request<Preference>("/me/brand-research-consent", { method: "PUT", body }),
    onSuccess: (saved) => cache.setQueryData(key, saved),
    onError: () => { void cache.invalidateQueries({ queryKey: key }); },
  });
  return <fieldset disabled={update.isPending || preference.isFetching}>
    <legend>브랜드 신제품 조사</legend>
    {preference.data && <label><input type="checkbox" checked={preference.data.granted}
      onChange={(event) => update.mutate({ brand: preference.data.brand, granted: event.target.checked })} />
      {preference.data.brand} 조사에 내 Twin 참여</label>}
    <p><small>동의하면 내 Twin의 취향과 예산을 바탕으로 만든 익명 설문 응답을 브랜드가 볼 수 있어요. 동의를 끄면 이후 조사에서 빠져요.</small></p>
    {preference.isPending && <p role="status">동의 상태를 불러오는 중이에요.</p>}
    {preference.isError && <p role="alert">동의 상태를 가져오지 못했어요. <button onClick={() => preference.refetch()}>다시 시도</button></p>}
    {update.isError && <p role="alert">변경을 저장하지 못했어요. 동의 상태를 확인하고 다시 시도해 주세요.</p>}
  </fieldset>;
}

export default function Settings() {
  const me = useMe();
  const signOut = useSignOut();
  const queryClient = useQueryClient();

  const save = useMutation({
    mutationFn: (body: Consents) => api.request<Consents>("/me/consents", { method: "PUT", body }),
    onSuccess: (consents) => {
      queryClient.setQueryData<Me>(ME_KEY, (old) => (old ? { ...old, consents } : old));
    },
  });

  if (me.isPending) return <p>불러오는 중이에요.</p>;
  if (me.isError) return <p role="alert">설정을 불러오지 못했어요.</p>;

  const consents = me.data.consents;

  function toggle(key: keyof Consents) {
    save.mutate({ ...consents, [key]: !consents[key] });
  }

  return (
    <section>
      <h1>설정</h1>
      <p>
        {me.data.displayName}
        {me.data.isDemo && phrase(" (데모 계정)")}
      </p>

      <fieldset disabled={save.isPending}>
        <legend>동의</legend>
        {CONSENT_ITEMS.map((item) => (
          <p key={item.key}>
            <label>
              <input type="checkbox" checked={consents[item.key]} onChange={() => toggle(item.key)} />
              {phrase(item.label)}
            </label>
            <br />
            <small>{phrase(item.description)}</small>
          </p>
        ))}
      </fieldset>
      {save.isPending && <p>저장하는 중이에요.</p>}
      {save.isError && <p role="alert">저장하지 못했어요. 다시 시도해 주세요.</p>}

      <BrandResearchConsent userId={me.data.id} />

      <button type="button" onClick={signOut}>
        로그아웃
      </button>
    </section>
  );
}
