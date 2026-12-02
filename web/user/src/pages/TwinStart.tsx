import { brandName, productName } from "../sample-copy";
import { ui as phrase } from "@shared/i18n";
// Twin 만들기 /twin/start (docs/07 2-3절). 세 단계:
// 1. 잘 맞았던 제품 고르기(상품 검색, 한 개에서 세 개, 한 줄 메모). 건너뛰면 예전 방식의 고르는 항목.
// 2. Twin 리포트: 요약과 짐작 목록. 짐작마다 근거 제품·표기와 "맞아요", "아니에요"(고치기, 지우기).
// 3. 후속 질문 하나. 답하거나 건너뛰고 /pick 으로.
import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { api } from "../api";
import { ME_KEY } from "../auth";
import type { components } from "../api-types";
import { CatalogSearch } from "./CatalogSearch";
import { AiNote, CATEGORY_WORDS, CriterionLine, MY_TWIN_TEXT, SampleMark, errorText, valueText, type Criterion } from "./parts";

type S = components["schemas"];
type Category = S["ProductBrief"]["category"];
type Product = S["ProductBrief"];
type Bootstrap = S["BootstrapResponse"];
type Finding = S["ReportFinding"];

const CATEGORIES = Object.keys(CATEGORY_WORDS).filter((c) => c !== "SET") as Category[];
const MAX_LIKED = 3;
const FIELD_WORDS: Record<string, string> = { texture: "제형 표기", scent: "향 표기", finish: "마무리 표기", ingredient: "성분" };

function useBootstrap(onDone: (data: Bootstrap) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: S["BootstrapRequest"]) => api.request<Bootstrap>("/twin/bootstrap", { method: "POST", body }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ME_KEY });
      queryClient.invalidateQueries({ queryKey: ["twin"] });
      queryClient.invalidateQueries({ queryKey: ["routine"] });
      onDone(data);
    },
  });
}

function Header({ step }: { step: 1 | 2 | 3 }) {
  return (
    <>
      <p aria-label="진행">{step}/3</p>
      <p>{phrase(MY_TWIN_TEXT)}</p>
    </>
  );
}

// ---------------------------------------------------------------- 1단계

function LikedStep({ onDone, onSkip }: { onDone: (data: Bootstrap) => void; onSkip: () => void }) {
  const [picked, setPicked] = useState<Product[]>([]);
  const [note, setNote] = useState("");
  const create = useBootstrap(onDone);

  function add(p: Product) {
    if (picked.length >= MAX_LIKED || picked.some((x) => x.id === p.id)) return;
    setPicked([...picked, p]);
  }

  return (
    <section>
      <Header step={1} />
      <h1>잘 맞았던 제품을 알려 주세요</h1>
      <p>한 개에서 세 개까지 고를 수 있어요.</p>
      {picked.length === 0 ? (
        <p>아직 고른 제품이 없어요. 아래에서 검색해 골라 주세요.</p>
      ) : (
        <ul aria-label="고른 제품">
          {picked.map((p) => (
            <li key={p.id}>
              {brandName(p)} · {productName(p)}
              <SampleMark label={p.dataLabel} />{" "}
              <button type="button" onClick={() => setPicked(picked.filter((x) => x.id !== p.id))}>
                빼기
              </button>
            </li>
          ))}
        </ul>
      )}
      {picked.length < MAX_LIKED ? <CatalogSearch onPick={add} /> : <p>세 개를 모두 골랐어요.</p>}
      <label>
        왜 좋았는지 한 줄
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="예: 가볍고 끈적이지 않아요" />
      </label>
      <p>
        <button
          type="button"
          disabled={picked.length === 0 || create.isPending}
          onClick={() => create.mutate({ likedProductIds: picked.map((p) => p.id), likedNote: note.trim() || null })}
        >
          {create.isPending ? phrase("제품의 표기를 살펴보고 있어요") : phrase("Twin 리포트 보기")}
        </button>{" "}
        <button type="button" onClick={onSkip} disabled={create.isPending}>
          건너뛰기
        </button>
      </p>
      {create.isError && <p role="alert">{errorText(create.error)}</p>}
    </section>
  );
}

function ManualStep({ onDone }: { onDone: (data: Bootstrap) => void }) {
  const [skinType, setSkinType] = useState("");
  const [texture, setTexture] = useState("");
  const [avoid, setAvoid] = useState("");
  const [budget, setBudget] = useState("");
  const [firstTime, setFirstTime] = useState<Category[]>([]);
  const [freeText, setFreeText] = useState("");
  const create = useBootstrap(onDone);

  function submit(e: FormEvent) {
    e.preventDefault();
    create.mutate({
      skinType: skinType || null,
      texture: texture || null,
      avoidIngredients: avoid ? [avoid] : null,
      budgetUsd: budget ? Number(budget) : null,
      firstTimeCategories: firstTime.length ? firstTime : null,
      freeText: freeText.trim() || null,
    });
  }

  return (
    <form onSubmit={submit}>
      <Header step={1} />
      <h1>Twin 만들기</h1>
      <p>아는 것만 골라 주세요. 모두 건너뛰어도 돼요.</p>
      <label>
        피부 타입
        <select value={skinType} onChange={(e) => setSkinType(e.target.value)}>
          <option value="">건너뛰기</option>
          <option value="dry">건성</option>
          <option value="oily">지성</option>
          <option value="combination">복합성</option>
          <option value="normal">중성</option>
        </select>
      </label>
      <br />
      <label>
        좋아하는 제형
        <select value={texture} onChange={(e) => setTexture(e.target.value)}>
          <option value="">건너뛰기</option>
          <option value="light">가벼운 제형</option>
          <option value="moist">촉촉한 제형</option>
          <option value="rich">진한 제형</option>
        </select>
      </label>
      <br />
      <label>
        피하는 성분
        <select value={avoid} onChange={(e) => setAvoid(e.target.value)}>
          <option value="">건너뛰기</option>
          <option value="Fragrance">향료</option>
          <option value="Alcohol">알코올</option>
        </select>
      </label>
      <br />
      <label>
        예산(달러)
        <input type="number" min={0} value={budget} onChange={(e) => setBudget(e.target.value)} />
      </label>
      <fieldset>
        <legend>처음 사 보는 종류</legend>
        {CATEGORIES.map((c) => (
          <label key={c}>
            <input
              type="checkbox"
              checked={firstTime.includes(c)}
              onChange={() => setFirstTime(firstTime.includes(c) ? firstTime.filter((x) => x !== c) : [...firstTime, c])}
            />
            {phrase(CATEGORY_WORDS[c])}
          </label>
        ))}
      </fieldset>
      <label>
        더 알려 주고 싶은 것
        <br />
        <textarea
          value={freeText}
          onChange={(e) => setFreeText(e.target.value)}
          placeholder="예: 가벼운 게 좋고 향이 강한 건 싫어요"
        />
      </label>
      <br />
      <button type="submit" disabled={create.isPending}>
        {create.isPending ? phrase("Twin을 만드는 중이에요") : phrase("Twin 만들기")}
      </button>
      {create.isError && <p role="alert">{errorText(create.error)}</p>}
    </form>
  );
}

// ---------------------------------------------------------------- 2단계

type Answer = "confirmed" | "edited" | "deleted";

function GuessRow({ criterion, finding }: { criterion: Criterion; finding?: Finding }) {
  const queryClient = useQueryClient();
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [fixing, setFixing] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [text, setText] = useState(valueText(criterion.value));
  const done = (a: Answer) => {
    setAnswer(a);
    setChoosing(false);
    setFixing(false);
    queryClient.invalidateQueries({ queryKey: ["twin"] });
  };
  const patch = useMutation({
    mutationFn: (body: S["CriterionPatch"]) =>
      api.request<Criterion>(`/twin/criteria/${criterion.id}`, { method: "PATCH", body }),
    onSuccess: (_d, body) => done(body.value !== undefined ? "edited" : "confirmed"),
  });
  const remove = useMutation({
    mutationFn: () => api.request<void>(`/twin/criteria/${criterion.id}`, { method: "DELETE" }),
    onSuccess: () => done("deleted"),
  });
  const busy = patch.isPending || remove.isPending;

  return (
    <li>
      <p>{finding ? finding.text : <CriterionLine c={criterion} />}</p>
      {finding && (
        <ul aria-label="근거">
          {finding.basis.map((b) => (
            <li key={`${b.productId}-${b.field}-${b.value}`}>
              {b.productName} · {phrase(FIELD_WORDS[b.field] ?? b.field)}: {b.value}
            </li>
          ))}
        </ul>
      )}
      {answer === null && <p>AI 추론 · 확인해 주세요</p>}
      {answer === "confirmed" && <p>맞다고 확인했어요.</p>}
      {answer === "edited" && <p>고친 값으로 확인했어요.</p>}
      {answer === "deleted" && <p>지웠어요.</p>}
      {answer === null && (
        <p>
          <button type="button" onClick={() => patch.mutate({ confirmed: true })} disabled={busy}>
            맞아요
          </button>{" "}
          <button type="button" onClick={() => setChoosing(!choosing)} disabled={busy}>
            아니에요
          </button>
        </p>
      )}
      {answer === null && choosing && (
        <p>
          <button type="button" onClick={() => setFixing(!fixing)} disabled={busy}>
            고치기
          </button>{" "}
          <button
            type="button"
            onClick={() => window.confirm(phrase("이 짐작을 지울까요?")) && remove.mutate()}
            disabled={busy}
          >
            지우기
          </button>
        </p>
      )}
      {answer === null && fixing && (
        <p>
          <input value={text} onChange={(e) => setText(e.target.value)} aria-label="고칠 값" />
          <button
            type="button"
            onClick={() => text.trim() && patch.mutate({ value: text.trim(), confirmed: true })}
            disabled={busy || !text.trim()}
          >
            저장
          </button>
        </p>
      )}
      {(patch.isError || remove.isError) && <p role="alert">{errorText(patch.error ?? remove.error)}</p>}
    </li>
  );
}

function ReportStep({ data, onNext }: { data: Bootstrap; onNext: () => void }) {
  const report = data.report;
  const byId = new Map(data.twin.criteria.map((c) => [c.id, c]));
  const reported = new Set(report?.findings.map((f) => f.criterionId) ?? []);
  // 한 줄 메모에서 뽑은 짐작(근거 제품 없음)
  const others = data.twin.criteria.filter((c) => !c.confirmed && !reported.has(c.id));
  return (
    <section>
      <Header step={2} />
      <h1>Twin 리포트</h1>
      {report && <p>{report.summary}</p>}
      {report && report.findings.length > 0 && (
        <ul aria-label="짐작">
          {report.findings.map((f) => {
            const c = byId.get(f.criterionId);
            return c ? <GuessRow key={f.criterionId} criterion={c} finding={f} /> : null;
          })}
        </ul>
      )}
      {report && report.findings.length === 0 && (
        <p>고르신 제품에서 공통된 표기를 찾지 못했어요. 다음 단계에서 Twin에게 직접 알려 주세요.</p>
      )}
      {!report && <p>고르신 항목으로 Twin을 만들었어요. {data.twin.summary}</p>}
      {others.length > 0 && (
        <>
          <h2>적어 주신 말에서 짐작한 것</h2>
          <ul>
            {others.map((c) => (
              <GuessRow key={c.id} criterion={c} />
            ))}
          </ul>
        </>
      )}
      <AiNote ai={data.ai} />
      <button type="button" onClick={onNext}>
        다음
      </button>
    </section>
  );
}

// ---------------------------------------------------------------- 3단계

function FollowUpStep({ question }: { question?: string | null }) {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const send = useMutation({
    mutationFn: (message: string) => api.request<S["ChatResponse"]>("/twin/chat", { body: { message } }),
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    if (text.trim()) send.mutate(text.trim());
  }
  return (
    <section>
      <Header step={3} />
      <h1>하나만 더 알려 주세요</h1>
      {question ? (
        <form onSubmit={submit}>
          <label>
            {question}
            <input value={text} onChange={(e) => setText(e.target.value)} disabled={send.isPending || send.isSuccess} />
          </label>
          <button type="submit" disabled={!text.trim() || send.isPending || send.isSuccess}>
            답하기
          </button>
        </form>
      ) : (
        <p>지금은 더 여쭤볼 것이 없어요.</p>
      )}
      {send.isPending && <p>답을 Twin에 적고 있어요.</p>}
      {send.isError && <p role="alert">{errorText(send.error)}</p>}
      {send.data && (
        <>
          <p>{send.data.reply}</p>
          {send.data.proposedCriteria.length > 0 && <p>내 Twin에서 새 기준을 확인해 주세요.</p>}
          <AiNote ai={send.data.ai} />
        </>
      )}
      <button type="button" onClick={() => navigate("/pick")}>
        {send.isSuccess ? phrase("추천받기") : phrase("건너뛰고 추천받기")}
      </button>
    </section>
  );
}

export default function TwinStart() {
  const [manual, setManual] = useState(false);
  const [result, setResult] = useState<Bootstrap | null>(null);
  const [step, setStep] = useState<1 | 2 | 3>(1);

  function done(data: Bootstrap) {
    setResult(data);
    setStep(2);
  }

  if (step === 2 && result) return <ReportStep data={result} onNext={() => setStep(3)} />;
  if (step === 3 && result) return <FollowUpStep question={result.followUpQuestion} />;
  return manual ? <ManualStep onDone={done} /> : <LikedStep onDone={done} onSkip={() => setManual(true)} />;
}
