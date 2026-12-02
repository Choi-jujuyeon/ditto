import { brandName, productName } from "../sample-copy";
import { ui as phrase, getLocale as activeLocale, t } from "@shared/i18n";
// Twin Pick /pick (docs/07 2-9절). 상품 추천, 올리브영 이동, 피드백과 기준 반영.
import { useLayoutEffect, useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { useTitle } from "@shared/ditto/runtime";
import { api } from "../api";
import type { components } from "../api-types";
import DittoHeader from "../ditto/DittoHeader";
import { briefImage } from "../ditto/data";
import { categoryFromQuestion } from "./pick-category";
import "./pick.css";
import {
  AiNote,
  CATEGORY_WORDS,
  catalogKind,
  priceText,
  CriterionLine,
  EVIDENCE_WORDS,
  FIT_WORDS,
  SIGNAL_WORDS,
  SampleMark,
  errorText,
  type Criterion,
} from "./parts";

type S = components["schemas"];
type Rec = S["RecommendationOut"];
type Item = S["PickItem"];
type Action = S["FeedbackRequest"]["action"];

const ACTION_WORDS: Record<Action, string> = { APPROVE: "구매하러 가기", HOLD: "보류", REJECT: "별로예요" };

const EXAMPLE_QUESTIONS = ["아침에 쓸 30달러 이하 선크림 추천해 줘", "겨울 저녁에 쓸 수분크림을 찾고 있어"];

function Suggestions({ fb, onConfirmed }: { fb: S["FeedbackOut"]; onConfirmed: () => void }) {
  const queryClient = useQueryClient();
  const all: Criterion[] = [...fb.proposedCriteria, ...fb.changedCriteria.map((c) => c.after)];
  const confirm = useMutation({
    mutationFn: async () => {
      for (const c of all) {
        await api.request<Criterion>(`/twin/criteria/${c.id}`, { method: "PATCH", body: { confirmed: true } });
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["twin"] });
      onConfirmed();
    },
  });
  return (
    <div className="pick-note">
      {fb.signal && (
        <p>
          이유를 "{phrase(SIGNAL_WORDS[fb.signal.category])}"(으)로 기록했어요. ({fb.signal.classifiedBy === "RULE" ? phrase("규칙 분류") : phrase("모델 분류")})
        </p>
      )}
      {all.length > 0 ? (
        <>
          <p>Twin을 이렇게 고치려고 해요.</p>
          <ul>
            {fb.changedCriteria.map((c) => (
              <li key={c.after.id}>
                <CriterionLine c={c.before} /> → <CriterionLine c={c.after} />
              </li>
            ))}
            {fb.proposedCriteria.map((c) => (
              <li key={c.id}>
                <CriterionLine c={c} />
              </li>
            ))}
          </ul>
          <button type="button" onClick={() => confirm.mutate()} disabled={confirm.isPending || confirm.isSuccess}>
            맞아요, 고쳐 주세요
          </button>
          {confirm.isPending && <p>Twin을 고치고 추천을 다시 불러오는 중이에요.</p>}
          {confirm.isError && <p role="alert">{errorText(confirm.error)}</p>}
        </>
      ) : (
        <p>Twin에서 고칠 내용은 찾지 못했어요.</p>
      )}
      <AiNote ai={fb.ai} />
    </div>
  );
}

function PickCard({ rec, item, previousRank, onConfirmed }: {
  rec: Rec; item: Item; previousRank?: number; onConfirmed: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [action, setAction] = useState<Action | null>(null);
  const [reason, setReason] = useState("");
  const send = useMutation({
    mutationFn: (body: S["FeedbackRequest"]) =>
      api.request<S["FeedbackOut"]>(`/recommendations/${rec.id}/feedback`, { method: "POST", body }),
  });
  const counts = item.counts;
  function submit(e: FormEvent) {
    e.preventDefault();
    if (action) send.mutate({ productId: item.product.id, action, reasonText: reason.trim() || null });
  }
  return (
    <li className="pick-card">
      <div className="pick-card-head">
        <div className="pick-thumbnail" aria-hidden="true">
          <img src={briefImage(item.product.category)} alt="" />
        </div>
        <div>
          <p className="pick-meta"><strong>{activeLocale() === "en" ? `#${item.rank}` : `${item.rank}위`}</strong>{previousRank !== undefined && previousRank !== item.rank && t(` (전에는 ${previousRank}위)`, ` (previous rank: ${previousRank})`)} · {brandName(item.product)} · {phrase(CATEGORY_WORDS[item.product.category])}</p>
          <h3>{productName(item.product)}</h3>
          <p>{priceText(item.product.priceUsd, item.product.id)} · {catalogKind(item.product)}</p>
        </div>
      </div>
      <div className="pick-fit" aria-label="적합도">
        <span>제품 적합도 <b>{phrase(FIT_WORDS[item.fit.product])}</b></span>
        <span>루틴 적합도 <b>{phrase(FIT_WORDS[item.fit.routine])}</b></span>
        <span>혜택 적합도 <b>{phrase(FIT_WORDS[item.fit.benefit])}</b></span>
      </div>
      <p>{t(`기준 ${counts.total}개 중 ${counts.matched}개 일치`, `Matched ${counts.matched} of ${counts.total} preferences`)}{counts.conflicts ? t(` · ${counts.conflicts}개 걸림`, ` · ${counts.conflicts} conflicts`) : ""} · {phrase(EVIDENCE_WORDS[item.evidenceLevel])}</p>
      {item.promotion && <p>혜택: {item.promotion.label}</p>}
      <button type="button" className="pick-disclosure" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? phrase("이유 접기") : phrase("이유 보기")}
      </button>
      {open && (
        <div className="pick-evidence">
          <ul>
            {item.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
          {item.expectedDownsides.length > 0 && (
            <>
              <p>걱정되는 점</p>
              <ul>
                {item.expectedDownsides.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </>
          )}
          {item.topReviews.map((r) => (
            <blockquote key={r.reviewId}>
              {r.keyQuote.text || r.originalText} <SampleMark label={r.dataLabel} />
            </blockquote>
          ))}
        </div>
      )}
      <div className="pick-actions">
        {(Object.keys(ACTION_WORDS) as Action[]).map((a) => (
          <button
            key={a}
            type="button"
            className={a === "APPROVE" ? "pick-product-link" : undefined}
            aria-pressed={a === "APPROVE" ? undefined : action === a}
            onClick={() => {
              setAction(a);
              if (a === "APPROVE") {
                send.mutate({ productId: item.product.id, action: a }, {
                  onSuccess: () => window.location.assign("https://us.oliveyoung.com/"),
                });
              }
            }}
            disabled={send.isPending}
          >
            {phrase(ACTION_WORDS[a])}
          </button>
        ))}
      </div>
      {action && action !== "APPROVE" && !send.data && (
        <form className="pick-feedback" onSubmit={submit}>
          <label>
            이유를 알려 주세요
            <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="예: 크림은 집에 남았어요" />
          </label>
          <button type="submit" disabled={send.isPending}>
            보내기
          </button>
        </form>
      )}
      {send.isPending && <p>{action === "APPROVE" ? phrase("선택을 기록하고 있어요.") : phrase("이유를 읽고 있어요.")}</p>}
      {send.isError && <p role="alert">{errorText(send.error)}</p>}
      {send.data && action !== "APPROVE" && <Suggestions fb={send.data} onConfirmed={onConfirmed} />}
    </li>
  );
}

const SITUATION_WORDS: Record<string, string> = { AM: "아침", PM: "밤", summer: "여름", winter: "겨울" };

// 받침이 있으면 "이라", 없으면 "라"
function ira(word: string): string {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  return code >= 0 && code <= 11171 && code % 28 !== 0 ? `${word}이라` : `${word}라`;
}

// 적용한 상황 한 줄(docs/04 9절의 context)
function ContextLine({ rec, category }: { rec: Rec; category: string }) {
  const lines: string[] = [];
  for (const c of [rec.context.timeOfDay, rec.context.season]) {
    if (!c) continue;
    const word = phrase(SITUATION_WORDS[c.value] ?? c.value);
    if (c.source === "CATEGORY") lines.push((activeLocale() === "en" ? `For ${phrase(CATEGORY_WORDS[category] ?? category).toLowerCase()}, we used your ${word.toLowerCase()} preferences.` : `${ira(CATEGORY_WORDS[category] ?? category)} ${word} 기준으로 골랐어요.`));
    else if (c.source === "QUESTION") lines.push((activeLocale() === "en" ? `We used the ${word.toLowerCase()} preferences in your question.` : `질문에 맞춰 ${word} 기준으로 골랐어요.`));
    else lines.push((activeLocale() === "en" ? `Based on your ${word.toLowerCase()} preferences.` : `${word} 기준으로 골랐어요.`));
  }
  if (rec.context.budgetUsd) lines.push((activeLocale() === "en" ? `We limited these picks to $${rec.context.budgetUsd.value}.` : `이번에는 ${rec.context.budgetUsd.value}달러 이하로 골랐어요.`));
  if (lines.length === 0) return null;
  return <p>{lines.join(" ")}</p>;
}

export default function Pick() {
  useLayoutEffect(() => {
    const viewport = document.querySelector<HTMLMetaElement>('meta[name="viewport"]');
    if (!viewport) return;
    const previous = viewport.content;
    viewport.content = "width=device-width, initial-scale=1";
    return () => { viewport.content = previous; };
  }, []);
  useTitle("Ditto · 제품 추천", 900);
  const [category, setCategory] = useState<S["RecommendationRequest"]["category"] | "">("");
  const [question, setQuestion] = useState("");
  const [attempted, setAttempted] = useState(false);
  const [previous, setPrevious] = useState<Record<string, number>>({});
  const [excludedOpen, setExcludedOpen] = useState(false);
  const load = useMutation({
    mutationFn: (body: S["RecommendationRequest"]) => api.request<Rec>("/recommendations", { method: "POST", body }),
  });
  const { mutate } = load;

  const resolved = category || categoryFromQuestion(question);
  const needsCategory = attempted && !resolved;
  const asked = load.variables?.category ?? "";

  function submit(e: FormEvent) {
    e.preventDefault();
    setAttempted(true);
    if (load.isPending) return;
    if (!resolved) {
      load.reset();
      return;
    }
    setPrevious({});
    setExcludedOpen(false);
    mutate({ category: resolved, question: question.trim() || null, limit: 5 });
  }
  function reloadAfterConfirm(context = load.variables?.context) {
    if (!load.data || !load.variables) return;
    setPrevious(Object.fromEntries(load.data.items.map((item) => [item.product.id, item.rank])));
    mutate({ ...load.variables, context });
  }
  function answer(slot: S["ContextQuestion"]["slot"], value: string) {
    const next: S["UseContextIn"] = { ...load.variables?.context };
    if (slot === "time_of_day") next.timeOfDay = value as "AM" | "PM";
    else next.season = value as "summer" | "winter";
    reloadAfterConfirm(next);
  }

  const rec = load.data;
  return (
    <div className="pick-page">
      <DittoHeader />
      <main className="pick-main">
        <section className="pick-composer" aria-labelledby="pick-title">
          <div className="pick-intro">
            <div>
              <h1 id="pick-title">내 Twin의 제품 추천</h1>
              <p>쓰고 싶은 상황이나 예산을 알려 주세요.<br /> 내 기준에 맞는 제품과 추천 이유를 함께 볼 수 있어요.</p>
            </div>
            <div className="pick-still" aria-hidden="true">
              <img src={briefImage("SUNSCREEN")} alt="" />
              <img src={briefImage("MOISTURIZER")} alt="" />
              <img src={briefImage("SERUM")} alt="" />
            </div>
          </div>
          <form className="pick-form" onSubmit={submit}>
            <label>제품 종류
              <select value={category} onChange={(e) => setCategory(e.target.value as typeof category)} aria-label="카테고리" aria-describedby={needsCategory ? "pick-category-hint" : undefined}>
                <option value="">질문에서 찾기</option>
                {Object.entries(CATEGORY_WORDS).map(([v, l]) => (
                  <option key={v} value={v}>
                    {phrase(l)}
                  </option>
                ))}
              </select>
            </label>
            <label>Twin에게 물어보기
              <input
                id="pick-question"
                value={question}
                maxLength={500}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229)) e.preventDefault();
                }}
                placeholder="예: 아침에 쓸 30달러 이하 선크림 추천해 줘"
              />
            </label>
            <button type="submit" disabled={load.isPending}>
              {load.isPending ? phrase("고르는 중…") : phrase("추천 받기")} <span aria-hidden="true">→</span>
            </button>
            {needsCategory && <p id="pick-category-hint" role="status">추천받을 제품 종류를 선택해 주세요.</p>}
          </form>
        </section>
        {!rec && !load.isPending && !load.isError && (
          <section className="pick-examples" aria-labelledby="pick-examples-title">
            <h2 id="pick-examples-title">이렇게 물어보세요</h2>
            <div>
              {EXAMPLE_QUESTIONS.map((example) => (
                <button key={example} type="button" onClick={() => {
                  setQuestion(phrase(example));
                  setCategory("");
                  document.getElementById("pick-question")?.focus();
                }}>
                  {phrase(example)} <span aria-hidden="true">↗</span>
                </button>
              ))}
            </div>
          </section>
        )}
        {load.isPending && <p className="pick-status" role="status">내 Twin의 기준에 맞는 제품을 찾고 있어요.</p>}
        {load.isError && <p className="pick-status" role="alert">{errorText(load.error)} 제품 종류와 질문을 확인하고 다시 추천받아 주세요.</p>}
        {rec && (
          <section className="pick-results" aria-labelledby="pick-results-title">
            <h2 id="pick-results-title" aria-live="polite">추천 결과 <span>{t(`${rec.items.length}개`, `${rec.items.length} ${rec.items.length === 1 ? "item" : "items"}`)}</span></h2>
            <ContextLine rec={rec} category={asked} />
            {rec.contextQuestion && (
              <div className="pick-note">
                <p>{rec.contextQuestion.text}</p>
                {rec.contextQuestion.options.map((o) => (
                  <button
                    key={o.value}
                    type="button"
                    disabled={load.isPending}
                    onClick={() => answer(rec.contextQuestion!.slot, o.value)}
                  >
                    {o.label}
                  </button>
                ))}
              </div>
            )}
            {rec.holdSuggested && <p className="pick-note">{rec.holdReason ?? phrase("지금은 맞는 상품이 없어요. 사지 않는 것도 방법이에요.")}</p>}
            {rec.items.length === 0 && <p className="pick-status">맞는 제품을 찾지 못했어요. 제품 종류나 조건을 바꿔 다시 추천받아 보세요.</p>}
            <ol className="pick-list">
              {rec.items.map((item) => (
                <PickCard
                  key={`${rec.id}-${item.product.id}`}
                  rec={rec}
                  item={item}
                  previousRank={previous[item.product.id]}
                  onConfirmed={reloadAfterConfirm}
                />
              ))}
            </ol>
            {rec.conditional.skipped.length > 0 && (
              <div className="pick-note">
                <p>지금은 적용하지 않은 기준</p>
                <ul>
                  {rec.conditional.skipped.map((n) => (
                    <li key={n.criterionId}>
                      {n.label}: {n.reason}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {rec.conditional.unknown.length > 0 && (
              <div className="pick-note">
                <p>상황을 몰라 중립으로 둔 기준</p>
                <ul>
                  {rec.conditional.unknown.map((n) => (
                    <li key={n.criterionId}>
                      {n.label}: {n.reason}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {rec.excluded.length > 0 && (
              <div>
                <button type="button" aria-expanded={excludedOpen} onClick={() => setExcludedOpen(!excludedOpen)}>
                  {t(`제외한 상품과 이유 ${rec.excluded.length}개`, `Excluded products and reasons (${rec.excluded.length})`)}
                </button>
                {excludedOpen && (
                  <ul>
                    {rec.excluded.map((e) => (
                      <li key={e.productId}>
                        {e.productId}: {e.reason}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            <AiNote ai={rec.ai} />
          </section>
        )}
        <Link to="/settings" className="pick-settings">설정</Link>
      </main>
    </div>
  );
}
