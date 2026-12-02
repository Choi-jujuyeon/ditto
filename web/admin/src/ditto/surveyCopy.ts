import { getLocale, ui } from "@shared/i18n";

// Archived survey reports store these deterministic templates as prose. Translate
// the known report templates at display time, preserving past reports and quotes.
const issueTemplates: [RegExp, (label: string) => string][] = [
  [/^제안한 특성 ‘(.+)’에 대한 비선호$/, label => `dislike of the proposed attribute “${label}”`],
  [/^선호하는 ‘(.+)’과 제안한 특성이 다름$/, label => `a mismatch with the preferred attribute “${label}”`],
  [/^‘(.+)’ 조건의 적용 상황 미확인$/, label => `uncertainty about when “${label}” applies`],
  [/^‘(.+)’ 관련 정보 부족$/, label => `missing information about “${label}”`],
  [/^‘(.+)’의 강도나 제품 적용 여부를 바꾼 시안을 만들고 같은 대상에게 다시 물어보세요\.$/, label => `Change the intensity of “${label}” or try omitting it, then ask the same panel again.`],
  [/^‘(.+)’을 적용한 시안을 비교해 보세요\.$/, label => `Compare a version that includes “${label}”.`],
  [/^‘(.+)’이 적용되는 상황을 확인해 보세요\.$/, label => `Ask when the preference for “${label}” applies.`],
  [/^‘(.+)’을 원하는 에이전트가 판단할 수 있도록 목표나 사용 조건을 기획에 명시한 뒤 다시 물어보세요\.$/, label => `Clarify the goal or intended use, then ask Twins who prefer “${label}” again.`],
];

function issue(text: string): string {
  for (const [template, render] of issueTemplates) {
    const match = template.exec(text);
    if (match) return render(ui(match[1]));
  }
  return ui(text);
}

/** Platform-authored survey prompts, aggregate measures and findings only. */
export function surveyCopy(text: string): string {
  if (getLocale() === "ko") return text;
  const templates: [RegExp, (...fields: string[]) => string][] = [
    [/^가상 에이전트의 유효 응답 (\d+)개 중 (\d+)개가 (.+)을 4~5점으로 평가했습니다\.$/, (total, count, metric) => `${count} of ${total} valid Twin responses rated ${ui(metric).toLowerCase()} 4 or 5 out of 5.`],
    [/^(\d+)개의 응답에서 ‘(.+)’이 선호와 맞는 특성으로 꼽혔습니다\.$/, (count, label) => `${count} responses identified “${ui(label)}” as a match for their preferences.`],
    [/^가상 에이전트 (\d+)명 중 (\d+)명의 응답에서 ‘(.+)’ 문제가 나타났습니다\. (.+)$/, (total, count, label, action) => `${count} of ${total} Twins flagged ${issue(label)}. ${issue(action)}`],
    [/^다음 시안에서도 ‘(.+)’은 유지하고, 다른 한 가지 조건만 바꿔 선호가 유지되는지 비교해보세요\.$/, label => `Keep “${ui(label)}” in the next version and change one other feature to see whether the preference holds.`],
    [/^시장·제품군의 태깅 후기 (\d+)건 중 (\d+)건이 제안한 특징을 하나 이상 언급했습니다\.$/, (total, count) => `${count} of ${total} tagged reviews in this market and category mentioned at least one proposed attribute.`],
    [/^같은 제품군의 과거 태깅 후기 (\d+)건 중 (\d+)건에서 기획 관련 주제를 언급했습니다\. 후기 작성 국가와 선호 방향은 집계하지 않았습니다\.$/, (total, count) => `${count} of ${total} historical tagged reviews in this category mentioned a topic relevant to the concept. The analysis did not measure sentiment or the reviewer's country.`],
    [/^가상 (.+) 4~5점 \/ 1~5점 유효 응답$/, metric => `Twins rating ${ui(metric).toLowerCase()} 4–5 / valid responses on a 1–5 scale`],
    [/^‘(.+)’을 자신의 선호와 맞는 특성으로 꼽은 에이전트 \/ 유효 응답$/, label => `Twins whose preferences match “${ui(label)}” / valid responses`],
    [/^(.+) \/ 초대한 가상 에이전트$/, label => `${issue(label)} / invited Twins`],
    [/^중립 보충 질문의 주제 ‘(.+)’ 언급 \/ 유효 태깅 후기$/, label => `Mentions of “${ui(label)}” in the follow-up question / eligible tagged reviews`],
    [/^기획에서 무엇을 바꾸거나 더 확인하면 판단하는 데 도움이 될까요\? (.+) 관련 사항을 포함해 자유롭게 답해주세요\. 없다면 없다고 답해주세요\.$/, label => `What would you change or clarify to help you decide? You can mention ${ui(label).toLowerCase()}. If nothing comes to mind, say so.`],
  ];
  for (const [template, render] of templates) {
    const match = template.exec(text);
    if (match) return render(...match.slice(1));
  }
  return ui(text);
}
