// 실제 모델이 붙은 서버에서 모델을 쓰는 경로를 한 번씩 부르고, 작업별로 모델이 답했는지 규칙으로 내려갔는지 본다.
// 사용: node tools/verify-model.mjs <주소> [--reset]
//   예: node tools/verify-model.mjs https://hack2026-team22.pre-skala.com --reset
// - 키를 다루지 않는다. 서버에 등록된 키로 서버가 모델을 부른다. 이 도구는 HTTP 호출만 한다.
// - 데모 로그인이 켜져 있어야 한다(DEMO_LOGIN_ENABLED=true).
// - 호출하면 가입자 한 명, 보류 기록, 미션, 출시 시뮬레이션이 생긴다. --reset 을 주면 끝에 시드 상태로 되돌린다.
// - 외부 패키지를 쓰지 않는다.

const args = process.argv.slice(2);
const base = (args.find(a => !a.startsWith('--')) || '').replace(/\/$/, '');
const doReset = args.includes('--reset');
if (!base) {
  console.error('사용: node tools/verify-model.mjs <주소> [--reset]');
  process.exit(2);
}
const API = base + '/api/v1';
const rows = [];   // { name, status, mode, model, ms, note }

async function call(method, path, token, body, timeoutMs = 180000) {
  const t0 = performance.now();
  try {
    const r = await fetch(API + path, {
      method,
      headers: { 'content-type': 'application/json', ...(token ? { authorization: 'Bearer ' + token } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeoutMs),
    });
    const text = await r.text();
    let data = null;
    try { data = JSON.parse(text); } catch { /* JSON 이 아님 */ }
    return { status: r.status, data, ms: Math.round(performance.now() - t0) };
  } catch (e) {
    return { status: 0, data: null, ms: Math.round(performance.now() - t0), error: e.name || String(e) };
  }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

function record(name, res, note = '') {
  const ai = res.data?.ai;
  rows.push({
    name, status: res.status || res.error, mode: ai?.mode || '-', model: ai?.model || '-',
    ms: ai?.latencyMs ?? res.ms, note,
  });
  const mark = ai?.mode === 'MODEL' ? '모델' : ai?.mode === 'FALLBACK_RULE' ? '규칙' : '확인 불가';
  console.log(`${String(res.status || res.error).padEnd(4)} ${mark.padEnd(6)} ${String(ai?.latencyMs ?? res.ms).padStart(6)}ms  ${name}${note ? '  · ' + note : ''}`);
}

async function step(name, fn) {
  try { await fn(); } catch (e) { console.log(`오류  ${name}: ${e.message}`); rows.push({ name, status: '오류', mode: '-', model: '-', ms: 0, note: e.message }); }
}

function statsByTask(quality) {
  const m = new Map();
  for (const s of quality?.llmCalls || []) m.set(s.task, s);
  return m;
}

// ---------------------------------------------------------------- 시작
console.log(`대상: ${base}`);
let r = await call('GET', '/demo/ping');
console.log(`ping ${r.status}`);
r = await call('POST', '/admin/auth/demo-login', null);
const admin = r.data?.token;
if (!admin) { console.error(`관리자 데모 로그인 실패(${r.status || r.error}). 주소와 DEMO_LOGIN_ENABLED 를 확인한다.`); process.exit(2); }
const before = (await call('GET', '/admin/quality', admin)).data;
console.log(`서버가 쓰는 모델 이름: ${before?.modelName ?? '없음'}\n`);
console.log('HTTP 처리     시간      경로');

// ---------------------------------------------------------------- 소비자
const email = `verify${Date.now()}@example.test`;
r = await call('POST', '/auth/signup', null, {
  displayName: '모델 검증', name: '모델 검증', email, password: 'verify-pass-1',
  consents: { personalization: true, marketing: false, experiment: false },
});
const user = r.data?.token;
if (!user) console.log(`가입 실패(${r.status}). 소비자 쪽은 데모 계정 B로 한다.`);
const consumer = user || (await call('POST', '/auth/demo-login', null, { persona: 'consumer_b' })).data?.token;

if (user) {
  await step('Twin 만들기 (extract_criteria, write_twin_report, next_question)', async () => {
    const res = await call('POST', '/twin/bootstrap', user, {
      likedProductIds: ['prd_sun_a', 'prd_moist_b'],
      likedNote: '가볍고 끈적이지 않아서 좋았어요. 알코올이 든 건 피해요.',
    });
    const inferred = (res.data?.twin?.criteria || []).filter(c => c.origin === 'AI_INFERRED').map(c => `${c.key}=${c.value}`);
    record('Twin 만들기 (extract_criteria, write_twin_report, next_question)', res, `짐작 ${inferred.join(', ') || '없음'}`);
    if (res.data?.report?.summary) console.log(`       리포트: ${res.data.report.summary}`);
  });
}

await step('대화와 도구 호출 (twin_chat)', async () => {
  const res = await call('POST', '/twin/chat', consumer, { message: 'A 선크림을 내 수분크림 위에 덧발라도 될까? 같이 쓴 후기가 있어?' });
  let tools = '';
  if (res.data?.ai?.traceId) {
    const t = await call('GET', `/traces/${res.data.ai.traceId}`, consumer);
    tools = (t.data?.steps || []).filter(s => s.type === 'tool').map(s => s.name).join(' → ');
  }
  record('대화와 도구 호출 (twin_chat)', res, tools ? `도구 ${tools}` : '도구 기록 없음');
  const answer = res.data?.reply || res.data?.answer || res.data?.message;
  if (typeof answer === 'string') console.log(`       답: ${answer.slice(0, 160)}`);
});

await step('맞춤 후기와 번역 (match_reviews, translate)', async () => {
  const res = await call('GET', '/products/prd_sun_a/reviews/matched?limit=3', consumer);
  const items = res.data?.items || [];
  const translated = items.filter(i => i.translatedText).length;
  const langs = items.map(i => i.lang).join(',');
  const quotes = items.filter(i => i.keyQuote?.verified).length;
  record('맞춤 후기와 번역 (match_reviews, translate)', res, `후기 ${items.length}건(언어 ${langs}), 번역 ${translated}건, 대조된 핵심 문장 ${quotes}건, insufficient=${res.data?.insufficient}`);
});

let rec = null;
await step('추천 이유 (write_pick_reasons)', async () => {
  const res = await call('POST', '/recommendations', consumer, { category: 'SUNSCREEN', question: '아침에 수분크림 위에 바를 선크림 추천해 줘' });
  rec = res.data;
  record('추천 이유 (write_pick_reasons)', res, `상위 ${(rec?.items || []).map(i => i.product.id).join(', ')}`);
  const reason = rec?.items?.[0]?.reasons?.[0];
  if (reason) console.log(`       이유 예: ${reason}`);
});

await step('보류 이유 분류와 기준 고치기 (classify_signal, extract_criteria)', async () => {
  const target = (rec?.items || []).find(i => i.product.id === 'prd_set_sun_moist') || rec?.items?.[0];
  if (!rec?.id || !target) throw new Error('추천 결과가 없어 건너뜀');
  const res = await call('POST', `/recommendations/${rec.id}/feedback`, consumer, {
    productId: target.product.id, action: 'HOLD', reasonText: '가격은 괜찮은데 안 맞을까 봐 걱정돼요. 크림은 집에 남았고요.',
  });
  record('보류 이유 분류와 기준 고치기 (classify_signal, extract_criteria)', res,
    `분류 ${res.data?.signal?.category} (${res.data?.signal?.classifiedBy}), 제안 ${(res.data?.proposedCriteria || []).length + (res.data?.changedCriteria || []).length}건`);
});

await step('조합 평가 (twin_test)', async () => {
  const res = await call('POST', '/twin/tests', consumer, { kind: 'COMBINATION', productId: 'prd_sun_a', withProductIds: ['prd_treatment_a'] });
  record('조합 평가 (twin_test)', res, res.data?.result?.suggestion ? `제안 ${String(res.data.result.suggestion).slice(0, 60)}` : '');
});

await step('검증 문항의 예상 (predict_choice)', async () => {
  const res = await call('POST', '/twin/validation/sessions', consumer, { kind: 'CALIBRATION', count: 2 });
  record('검증 문항의 예상 (predict_choice)', res, `문항 ${(res.data?.items || []).length}개`);
});

// ---------------------------------------------------------------- 관리자
await step('보류 사유 인사이트 (write_insights)', async () => {
  const res = await call('GET', '/admin/insights/summary?category=SUNSCREEN&firstTimeBuyer=true', admin);
  record('보류 사유 인사이트 (write_insights)', res, `분모 ${res.data?.denominator}, 문장 ${(res.data?.insights || []).length}개${res.data?.ai ? '' : ' (이 API는 아직 모델을 부르지 않는다: insights 빈 목록, ai 없음)'}`);
});

await step('경쟁 조건 뽑기 (extract_competitor_offer)', async () => {
  const res = await call('POST', '/admin/competitor-offers/extract', admin, {
    competitorId: 'cmp_sokoglam', isHypothetical: true,
    rawText: 'Welcome offer update: new customers now get 15% off their first order with code HELLOSOKO. No minimum order is required, so the discount applies to any order size.',
  });
  const drafts = res.data?.drafts || [];
  const verified = drafts.flatMap(d => Object.values(d.quotesVerified || {}));
  record('경쟁 조건 뽑기 (extract_competitor_offer)', res, `조건 ${drafts.length}건(${drafts.map(d => d.offerType).join(',')}), 인용 대조 ${verified.filter(Boolean).length}/${verified.length}, 확인 필요 열 ${(res.data?.unverifiedFields || []).length}개`);
});

await step('출시 시뮬레이션', async () => {
  const concept = {
    name: '데일리 라이트 선 젤', category: 'SUNSCREEN', texture: 'light', finish: 'natural', scent: 'floral',
    fullIngredients: 'Water, Homosalate, Ethylhexyl Salicylate, Butylene Glycol, Glycerin, Niacinamide, Dimethicone, Fragrance, Phenoxyethanol',
    keyIngredients: ['Niacinamide', 'Glycerin'], priceUsd: 19, volumeMl: 50,
  };
  let res = await call('POST', '/admin/launch-tests', admin, { concept, goalText: '미국에 낼 선크림이 현지 소비자에게 맞을지 보고 싶어' });
  record('출시 시뮬레이션: 계획 (plan_launch_test)', res, `고른 트렌드 항목 ${(res.data?.plan?.trendItems || []).filter(i => i.selected).length}개`);
  const id = res.data?.id;
  if (!id) return;
  res = await call('POST', `/admin/launch-tests/${id}/decision`, admin, { expectedVersion: res.data.decisions.length, stage: 'PLAN', action: 'APPROVE' });
  const low = (res.data?.result?.verdicts || []).find(v => v.level === 'LOW')?.count;
  record('출시 시뮬레이션: 근거와 대안 (explain_launch_result)', res,
    `평가 ${res.data?.result?.evaluated}명, 별로 ${low}명, 대안 ${(res.data?.proposal?.changes || []).map(c => `${c.op} ${c.value}`).join(', ') || '없음'}`);
  if (res.data?.proposal?.explanation) console.log(`       설명: ${res.data.proposal.explanation.slice(0, 200)}`);
  res = await call('POST', `/admin/launch-tests/${id}/decision`, admin, { expectedVersion: res.data.decisions.length, stage: 'PROPOSAL', action: 'REJECT', note: '향은 브랜드의 특징이라 뺄 수 없다.' });
  record('출시 시뮬레이션: 반려 뒤 다른 대안 (explain_launch_result)', res,
    `대안 ${(res.data?.proposal?.changes || []).map(c => `${c.op} ${c.value}`).join(', ') || '없음'}`);
  res = await call('POST', `/admin/launch-tests/${id}/decision`, admin, { expectedVersion: res.data.decisions.length, stage: 'PROPOSAL', action: 'APPROVE' });
  const cmp = res.data?.comparison;
  const top = list => (list || []).slice(0, 3).map(r => `${r.key}:${r.value} ${r.count}명`).join(', ') || '없음';
  // 비교 설명의 출처는 comparison.explanationMode 에 있다(LaunchTest.ai 는 대안 설명의 값)
  record('출시 시뮬레이션: 대안 승인 뒤 전후 비교 (explain_launch_change)',
    { ...res, data: cmp ? { ai: { mode: cmp.explanationMode } } : res.data },
    cmp ? `비교 ${cmp.compared}명, 나아짐 ${cmp.improved}명, 그대로 ${cmp.unchanged}명, 나빠짐 ${cmp.worsened}명, 풀린 이유 ${top(cmp.resolved)}, 남은 이유 ${top(cmp.remaining)}` : '비교 없음');
  if (cmp?.explanation) console.log(`       설명: ${cmp.explanation.slice(0, 200)}`);
});

await step('출시 구성 실험 9단계', async () => {
  const goal = '미국 온라인몰에서 우리 선크림을 처음 구매하는 소비자의 구매 불안을 줄이고, 경쟁 제품과 차별화된 출시 구성과 프로모션을 정해 줘.';
  let res = await call('POST', '/admin/missions', admin, { goalText: goal });
  const mid = res.data?.id;
  if (!mid) { record('미션 만들기', res); return; }
  const names = ['계획 (plan_mission)', '소비자 분석 (write_insights)', '경쟁 조건 (analyze_market)', '패널과 구성안 (generate_strategies)',
    '가상 실험 (predict_choice)', '비용과 추천 (recommend_strategy)', '수정안 (revise_strategy)', '최종 실험안', '반영'];
  const decisions = [
    { action: 'APPROVE' }, { action: 'ACK' }, { action: 'ACK' }, { action: 'APPROVE' }, { action: 'ACK' },
    { action: 'REJECT', reason: '샘플 재고가 부족해 전체 고객에게 줄 수 없다', constraints: { stockLimit: 2000 } },
    { action: 'APPROVE' },
  ];
  for (let n = 1; n <= 8; n++) {
    const t0 = Date.now();
    let s = null;
    for (;;) {
      const m = (await call('GET', `/admin/missions/${mid}`, admin)).data;
      s = m?.steps?.[n - 1];
      if (s && ['WAITING_DECISION', 'FAILED', 'DONE'].includes(s.status)) break;
      if (Date.now() - t0 > 240000) break;
      await sleep(1500);
    }
    record(`미션 ${n}단계 ${names[n - 1]}`, { status: s?.status || '시간 초과', data: { ai: s?.ai }, ms: Date.now() - t0 }, `기다린 시간 ${Math.round((Date.now() - t0) / 1000)}초`);
    if (!s || s.status !== 'WAITING_DECISION' || n > decisions.length) break;
    const d = await call('POST', `/admin/missions/${mid}/steps/${n}/decision`, admin, decisions[n - 1]);
    if (d.status !== 200) { console.log(`       ${n}단계 결정 실패 ${d.status}`); break; }
  }
});

// ---------------------------------------------------------------- 작업별 요약
const after = (await call('GET', '/admin/quality', admin)).data;
const b = statsByTask(before), a = statsByTask(after);
console.log('\n작업별 호출 (이 검증으로 늘어난 것)');
console.log('작업'.padEnd(28) + '호출'.padStart(5) + '모델'.padStart(6) + '규칙'.padStart(6) + '평균 시간'.padStart(10));
let modelTasks = 0, ruleTasks = 0;
for (const [task, s] of [...a.entries()].sort()) {
  const p = b.get(task) || { calls: 0, fallbackCount: 0 };
  const calls = s.calls - p.calls, fb = s.fallbackCount - p.fallbackCount;
  if (calls <= 0) continue;
  if (fb === 0) modelTasks++; else ruleTasks++;
  console.log(task.padEnd(30) + String(calls).padStart(5) + String(calls - fb).padStart(8) + String(fb).padStart(8) + `${s.avgLatencyMs}ms`.padStart(12));
}
console.log(`\n모두 모델이 답한 작업 ${modelTasks}개, 규칙으로 내려간 적이 있는 작업 ${ruleTasks}개`);
const failed = rows.filter(x => x.mode === 'FALLBACK_RULE' || (typeof x.status === 'number' && x.status >= 400) || x.status === '오류');
if (failed.length) {
  console.log('규칙으로 내려갔거나 실패한 경로:');
  for (const f of failed) console.log(`- ${f.name} (${f.status}, ${f.mode})`);
}

if (doReset) {
  const res = await call('POST', '/admin/demo/reset', admin, undefined, 300000);
  console.log(`\n시드 상태로 되돌림: ${res.status}`);
} else {
  console.log('\n만든 기록을 지우려면 --reset 을 붙여 다시 돌리거나 POST /api/v1/admin/demo/reset 을 부른다.');
}
process.exit(ruleTasks || failed.length ? 1 : 0);
