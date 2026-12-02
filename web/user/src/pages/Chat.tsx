import { ui as phrase } from "@shared/i18n";
// 대화 /chat (docs/07 2-10절). 말풍선 대화, 근거 후기, 고치려는 기준 제안과 확인, 실행 기록.
import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { api } from "../api";
import type { components } from "../api-types";
import { AiNote, CriterionLine, EVIDENCE_WORDS, SIGNAL_WORDS, errorText } from "./parts";

type S = components["schemas"];
type Turn = { me: string; answer?: S["ChatResponse"] };

function Confirm({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const confirm = useMutation({
    mutationFn: () => api.request<S["Criterion"]>(`/twin/criteria/${id}`, { method: "PATCH", body: { confirmed: true } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["twin"] }),
  });
  return (
    <button type="button" onClick={() => confirm.mutate()} disabled={confirm.isPending || confirm.isSuccess}>
      {confirm.isSuccess ? phrase("확인했어요") : phrase("맞아요")}
    </button>
  );
}

function Answer({ a }: { a: S["ChatResponse"] }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <div>
      <p>{a.reply}</p>
      {a.followUpQuestion && <p>{a.followUpQuestion}</p>}
      {a.signal && <p>기록한 이유: {phrase(SIGNAL_WORDS[a.signal.category])}</p>}
      {a.evidence.length > 0 && (
        <ul>
          {a.evidence.map((e, i) => (
            <li key={e.reviewId ?? i}>
              <button type="button" onClick={() => setOpen(open === e.reviewId ? null : (e.reviewId ?? null))}>
                {phrase(EVIDENCE_WORDS[e.level])}
              </button>
              {open === e.reviewId && e.quote && <span> "{e.quote}"</span>}
            </li>
          ))}
        </ul>
      )}
      {(a.proposedCriteria.length > 0 || a.changedCriteria.length > 0) && (
        <ul>
          {a.proposedCriteria.map((c) => (
            <li key={c.id}>
              <CriterionLine c={c} /> <Confirm id={c.id} />
            </li>
          ))}
          {a.changedCriteria.map((c) => (
            <li key={c.after.id}>
              <CriterionLine c={c.before} /> → <CriterionLine c={c.after} /> <Confirm id={c.after.id} />
            </li>
          ))}
        </ul>
      )}
      <AiNote ai={a.ai} />
    </div>
  );
}

export default function Chat() {
  const [params] = useSearchParams();
  const productId = params.get("productId") ?? undefined;
  const [text, setText] = useState(params.get("q") ?? "");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversationId, setConversationId] = useState<string | undefined>(undefined);
  const send = useMutation({
    mutationFn: (message: string) =>
      api.request<S["ChatResponse"]>("/twin/chat", {
        body: { message, conversationId, context: productId ? { productId } : undefined },
      }),
    onSuccess: (data, message) => {
      setConversationId(data.conversationId);
      setTurns((prev) => [...prev.slice(0, -1), { me: message, answer: data }]);
    },
    onError: () => setTurns((prev) => prev.slice(0, -1)),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    const message = text.trim();
    if (!message) return;
    setTurns((prev) => [...prev, { me: message }]);
    setText("");
    send.mutate(message);
  }

  return (
    <section>
      <h1>Twin에게 묻기</h1>
      {productId && <p>보고 있는 상품과 같이 물어요.</p>}
      {turns.length === 0 && <p>"아침 트리트먼트 위에 이 선크림을 덧바른 후기가 있어?"처럼 물어보세요.</p>}
      {turns.map((t, i) => (
        <div key={i}>
          <p>나: {t.me}</p>
          {t.answer ? <Answer a={t.answer} /> : <p>후기와 라벨을 확인하고 있어요.</p>}
        </div>
      ))}
      {send.isError && <p role="alert">{errorText(send.error)}</p>}
      <form onSubmit={submit}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="아침 트리트먼트 위에 이 선크림을 덧바른 후기가 있어?"
          aria-label="Twin에게 할 말"
        />
        <button type="submit" disabled={send.isPending || !text.trim()}>
          보내기
        </button>
      </form>
    </section>
  );
}
