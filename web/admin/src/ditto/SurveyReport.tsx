import { ui, t } from "@shared/i18n";
import { Fields, Stat } from "./PretestStates";
import { surveyCopy } from "./surveyCopy";
import type { Survey } from "./pretestApi";

const verdicts = { positive: "긍정", mixed: "조건부", negative: "부정", abstained: "판단 보류" };
const modes = { model: "AI 모델", profile_rules: "프로필 규칙", mixed: "AI 모델 + 프로필 규칙" };
const shortfalls: Record<string, string> = {
  INSUFFICIENT_VALID_AGENTS: "유효한 Twin 응답이 5개 미만이에요.",
  TREND_SOURCE_MISSING: "이 제품군의 후기 자료가 없어요.",
  TREND_WINDOW_INCOMPLETE: "집계 기간의 후기 자료가 충분하지 않아요.",
  TREND_TAGS_UNSUPPORTED: "제품 특징과 대조할 후기 주제가 없어요.",
  NO_TAGGED_REVIEWS: "집계 기간에 주제 태그가 붙은 후기가 없어요.",
};

export function scoreText(value: number | null) {
  return value == null ? ui("산출 보류") : t(`${value}점`, `${value}/100`);
}

function Findings({ items, survey }: { items: Survey["improvements"]; survey: Survey }) {
  return <ul className="pt-findings">{items.map((finding, index) =>
    <li key={index}><p>{surveyCopy(finding.text)}</p>{finding.evidenceIds.map((id) => {
      const e = survey.evidence.find((entry) => entry.evidenceId === id);
      return e && <p className="pt-evidence" key={id}>
        {e.source === "agent_survey" ? ui("Twin 설문") : ui("보관 후기")} · {surveyCopy(e.measure)} · {e.numerator.toLocaleString()} / {e.denominator.toLocaleString()}
      </p>;
    })}</li>)}</ul>;
}

export function SurveyReport({ survey, round }: { survey: Survey; round: "원안" | "수정안" }) {
  const { panel, sources, responses = [] } = survey;
  const metric = panel.metric === "purchase_intent" ? ui("구매 고려 의향") : ui("콘셉트 선호도");
  const modelCount = responses.filter((r) => r.mode === "model").length;
  const ruleCount = responses.filter((r) => r.mode === "profile_rules").length;
  return <>
    <section className="pt-card">
      <div className="pt-inline"><h2>{t(`${round} 설문 요약`, `${ui(round)} survey summary`)}</h2>
        {panel.invitedCount > 0 && <span className="pt-chip">{ui(modes[survey.agentMode])}</span>}
      </div>
      <dl className="pt-stats">
        <Stat label="종합 점수">{scoreText(survey.totalScore)}</Stat>
        <Stat label={metric}>{scoreText(panel.score)}</Stat>
        <Stat label="후기 주제 일치도">{scoreText(survey.trend.score)}</Stat>
      </dl>
      <p className="pt-muted">종합 점수는 Twin 패널 점수 70%와 후기 주제 일치도 30%를 합산해요. 점수는 100점 만점이에요.</p>
      <p>{t(
        `초대 ${panel.invitedCount}명 · 유효 응답 ${panel.validCount}명 · 판단 보류 ${panel.refusedCount}명 · 무효·미응답 ${panel.invalidOrMissingCount}명`,
        `Invited: ${panel.invitedCount} · Valid responses: ${panel.validCount} · Undecided: ${panel.refusedCount} · Invalid or missing: ${panel.invalidOrMissingCount}`,
      )}</p>
      {responses.length > 0 && <p className="pt-muted">{t(`응답 생성 방식 · AI 모델 ${modelCount}건 · 프로필 규칙 ${ruleCount}건`, `Response method: ${modelCount} model-generated · ${ruleCount} rule-based`)}</p>}
      {survey.fallbackReason && <p className="pt-note" role="status">{survey.fallbackReason === "invalid_model_response"
        ? ui("응답 형식이나 인용 근거를 검증하지 못한 Twin은 프로필 규칙으로 평가했어요.")
        : ui("모델을 호출하지 못한 응답은 해당 Twin의 프로필 규칙으로 평가했어요.")}</p>}
      {!survey.fallbackReason && modelCount === 0 && ruleCount > 0 && <p className="pt-note">이번 실행에서는 개별 AI 모델 호출이 꺼져 있어 프로필 규칙으로 평가했어요.</p>}
      {survey.insufficiencyReasons.length > 0 && <ul>{survey.insufficiencyReasons.map((r) => <li key={r}>{ui(shortfalls[r] ?? r)}</li>)}</ul>}
      {panel.questions.length > 0 && <details className="pt-detail"><summary>설문 질문 보기</summary>
        <ol>{panel.questions.map((q) => <li key={q.questionId}>{surveyCopy(q.prompt)}</li>)}</ol></details>}
    </section>
    <section className="pt-card">
      <h2>Twin별 응답</h2>
      {responses.length ? <>
        <p className="pt-muted">번호는 이번 설문 안에서만 쓰는 익명 번호예요. 각 Twin이 제품 설명을 읽고 내린 가상 평가예요.</p>
        {t("", "Responses are shown in their original Korean.") && <p className="pt-muted">{t("", "Responses are shown in their original Korean.")}</p>}
        <div className="pt-grid">{responses.map((r) => <article className="pt-twin" key={r.ordinal}>
          <div className="pt-inline"><h3>Twin {r.ordinal}</h3>
            <span className="pt-chip" data-tone={r.verdict}>{ui(verdicts[r.verdict])}{r.rating != null && t(` · ${r.rating}/5점`, ` · ${r.rating}/5`)}</span>
          </div>
          <p className="pt-evidence">{ui(modes[r.mode])} 응답</p>
          <Fields items={[
            [panel.metric === "purchase_intent" ? ui("구매 이유") : ui("선호 이유"), r.buyReason, r.evidence?.buyReason],
            ["망설인 이유", r.hesitationReason, r.evidence?.hesitationReason],
            ["판단 보류 이유", r.abstainReason, r.evidence?.abstainReason],
            ["바라는 보완점", r.suggestedChange, r.evidence?.suggestedChange],
          ]}/>
        </article>)}</div>
      </> : <p className="pt-muted">{panel.invitedCount ? ui("이 설문 기록에는 개별 응답이 저장되어 있지 않아요.")
        : ui("초대된 Twin이 없어 표시할 응답이 없어요.")}</p>}
    </section>
    <div className="pt-grid">
      <section className="pt-card"><h2>점수가 나온 이유</h2>
        {survey.explanations.length ? <Findings items={survey.explanations} survey={survey}/> : <p>저장된 점수 근거가 없어요.</p>}
      </section>
      <section className="pt-card"><h2>Twin 응답에서 나온 보완점</h2>
        {survey.improvements.length ? <Findings items={survey.improvements} survey={survey}/> : <p>이번 응답에서 도출된 보완점이 없어요.</p>}
      </section>
    </div>
    <section className="pt-card">
      <h2>참고한 후기</h2>
      <p>{sources.reviewDataset} · {t(`같은 제품군의 보관 후기 ${sources.reviewCount.toLocaleString()}건`, `${sources.reviewCount.toLocaleString()} archived reviews in this category`)}
        {sources.dateFrom && sources.dateTo && ` · ${sources.dateFrom} ~ ${sources.dateTo}`}</p>
      {survey.trend.matchedUniqueReviews != null && survey.trend.eligibleTaggedReviews != null && <p>
        {t(
          `주제를 분류한 후기 ${survey.trend.eligibleTaggedReviews.toLocaleString()}건 중 ${survey.trend.matchedUniqueReviews.toLocaleString()}건에 제품 관련 주제가 등장했어요.`,
          `${survey.trend.matchedUniqueReviews.toLocaleString()} of ${survey.trend.eligibleTaggedReviews.toLocaleString()} tagged reviews mentioned a topic relevant to this product.`,
        )}
      </p>}
      {sources.reviewExamples.length > 0 && <details className="pt-detail"><summary>{t(`근거 후기 출처 ${sources.reviewExamples.length}건`, `Review sources (${sources.reviewExamples.length})`)}</summary>
        <ul>{sources.reviewExamples.map((r) => <li key={r.reviewId}>{r.submittedOn} · {r.topics.map((tag) => ui(sources.reviewTopicLabels[tag] ?? tag)).join(", ")}
          <div className="pt-evidence">{r.sourceFile} · {t(`${r.recordNumber.toLocaleString()}행`, `row ${r.recordNumber.toLocaleString()}`)}</div></li>)}</ul>
      </details>}
    </section>
  </>;
}
