import { ui as phrase, getLocale as activeLocale } from "@shared/i18n";
// Twin 검증 /twin/validation (docs/07 2-5절). 문항 하나씩, 답한 뒤에 예상 공개, 불일치 이유, 끝 화면.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { AiNote, CriterionLine, errorText } from "./parts";

type S = components["schemas"];
type Kind = S["SessionCreate"]["kind"];

const KIND_WORDS: Record<string, string> = { CALIBRATION: "보정용 문항", HOLDOUT: "재검증 문항" };

function Item({ item, onNext }: { item: S["ItemOut"]; onNext: () => void }) {
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const answer = useMutation({
    mutationFn: (optionKey: string) =>
      api.request<S["AnswerOut"]>(`/twin/validation/items/${item.id}/answer`, { body: { optionKey } }),
  });
  const mismatch = useMutation({
    mutationFn: (text: string) =>
      api.request<S["MismatchOut"]>(`/twin/validation/items/${item.id}/mismatch-reason`, { body: { text } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["twin"] }),
  });
  const result = answer.data;
  const label = (key: string) => phrase(item.options.find((o) => o.key === key)?.label ?? key);
  return (
    <article>
      <h2>{phrase(item.prompt)}</h2>
      {item.options.map((o) => (
        <p key={o.key}>
          <button type="button" onClick={() => answer.mutate(o.key)} disabled={answer.isPending || !!result}>
            {o.key}. {phrase(o.label)}
          </button>
        </p>
      ))}
      {answer.isError && <p role="alert">{errorText(answer.error)}</p>}
      {result && (
        <div>
          <p>
            {activeLocale() === "en" ? `Twin prediction: ${label(result.predictedOptionKey)} (saved ${new Date(result.predictedAt).toLocaleString("en-US")})` : `Twin의 예상: ${label(result.predictedOptionKey)} (${new Date(result.predictedAt).toLocaleString("ko-KR")}에 저장)`}
          </p>
          <p>이유: {result.predictedReason}</p>
          <p>{result.match ? phrase("Twin의 예상과 같아요.") : phrase("Twin의 예상과 달라요.")}</p>
          {!result.match && !mismatch.data && (
            <div>
              <label>
                왜 이걸 골랐어요?
                <input value={reason} onChange={(e) => setReason(e.target.value)} />
              </label>
              <button type="button" disabled={!reason.trim() || mismatch.isPending} onClick={() => mismatch.mutate(reason)}>
                보내기
              </button>
              {mismatch.isError && <p role="alert">{errorText(mismatch.error)}</p>}
            </div>
          )}
          {mismatch.data && (
            <div>
              {mismatch.data.proposedCriteria.length + mismatch.data.changedCriteria.length === 0 ? (
                <p>고칠 기준을 찾지 못했어요.</p>
              ) : (
                <>
                  <p>고쳐질 기준이에요. 내 Twin에서 확인해 주세요.</p>
                  <ul>
                    {mismatch.data.proposedCriteria.map((c) => (
                      <li key={c.id}>
                        <CriterionLine c={c} />
                      </li>
                    ))}
                    {mismatch.data.changedCriteria.map((c) => (
                      <li key={c.after.id}>
                        <CriterionLine c={c.before} /> → <CriterionLine c={c.after} />
                      </li>
                    ))}
                  </ul>
                  <Link to="/twin/criteria">내 Twin에서 확인하기</Link>
                </>
              )}
              <AiNote ai={mismatch.data.ai} />
            </div>
          )}
          <p>
            <button type="button" onClick={onNext}>
              다음
            </button>
          </p>
          <p>
            {result.session.answered}/{result.session.total} 문항, 일치 {result.session.matchCount}건
          </p>
        </div>
      )}
    </article>
  );
}

export default function Validation() {
  const queryClient = useQueryClient();
  const [created, setCreated] = useState<S["SessionCreated"] | null>(null);
  const [index, setIndex] = useState(0);
  const summary = useQuery({
    queryKey: ["validation-summary"],
    queryFn: () => api.request<S["ValidationSummary"]>("/twin/validation/summary"),
    retry: false,
  });
  const start = useMutation({
    mutationFn: (kind: Kind) => api.request<S["SessionCreated"]>("/twin/validation/sessions", { body: { kind } }),
    onSuccess: (data) => {
      setCreated(data);
      setIndex(0);
    },
  });
  function next() {
    setIndex(index + 1);
    queryClient.invalidateQueries({ queryKey: ["validation-summary"] });
  }

  if (created && index < created.items.length) {
    return (
      <section>
        <p>
          {phrase(KIND_WORDS[created.session.kind])} · {index + 1}/{created.session.total}
        </p>
        <Item key={created.items[index].id} item={created.items[index]} onNext={next} />
      </section>
    );
  }

  const s = summary.data;
  return (
    <section>
      <h1>Twin 검증</h1>
      {created && <p>{phrase(KIND_WORDS[created.session.kind])}을 다 풀었어요.</p>}
      {summary.isPending && <p>불러오는 중이에요.</p>}
      {summary.isError && <p role="alert">검증 기록을 불러오지 못했어요. Twin을 먼저 만들어 주세요.</p>}
      {s && (
        <>
          <p>
            {activeLocale() === "en" ? `Calibration: ${s.calibration.match} of ${s.calibration.total} matched · Holdout: ${s.holdout.match} of ${s.holdout.total} matched` : `보정용 ${s.calibration.total}문항 중 ${s.calibration.match}건 일치 · 재검증 ${s.holdout.total}문항 중 ${s.holdout.match}건 일치`}
          </p>
          {s.byVersion.length > 0 && (
            <ul>
              {s.byVersion.map((v) => (
                <li key={`${v.twinVersion}-${v.kind}`}>
                  {activeLocale() === "en" ? `Twin v${v.twinVersion} · ${phrase(KIND_WORDS[v.kind])} · ${v.match} of ${v.total} matched` : `Twin ${v.twinVersion}판 · ${phrase(KIND_WORDS[v.kind])} · ${v.total}문항 중 ${v.match}건`}
                </li>
              ))}
            </ul>
          )}
          {s.sessions.length === 0 && <p>아직 검증하지 않았어요. 아래 버튼으로 시작해 보세요.</p>}
        </>
      )}
      <p>
        <button type="button" onClick={() => start.mutate("CALIBRATION")} disabled={start.isPending}>
          보정용 문항으로 재기
        </button>{" "}
        <button type="button" onClick={() => start.mutate("HOLDOUT")} disabled={start.isPending}>
          새 문항으로 다시 재기
        </button>
      </p>
      {start.isPending && <p>Twin이 먼저 답을 예상하고 있어요.</p>}
      {start.isError && <p role="alert">{errorText(start.error)}</p>}
    </section>
  );
}
