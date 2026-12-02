# 05. API 명세서 — ADMIN

관리자 웹앱(`web/admin`)이 쓰는 API. 기준 경로는 `/api/v1/admin`. 공통 규칙, 오류 형식, `AiMeta`는 [04-API-명세서-USER](04-API-명세서-USER.md) 1절과 같다.

- 토큰의 `aud`가 `admin`이고 `role`이 `ADMIN`이어야 한다. 아니면 403.
- 응답에는 사용자의 이메일, 이름, ID를 넣지 않는다. 사람을 가리킬 때는 `userAlias`(`U-0001`)만 쓴다.
- 집계는 `consents.marketing=true`인 사용자의 기록만 쓴다.
- 관리자는 입점 브랜드 하나의 담당자다. 브랜드 이름은 `OWN_BRAND`에서 읽는다. 다른 브랜드 제품에 대한 기록은 합계로만 내보내고 브랜드별로 나누지 않는다.
- 화면에서는 `strategies`를 "출시 구성안", `competitors`를 "판매 채널"이라고 부른다. 경로와 필드 이름은 바꾸지 않는다.

## 1. 인증

### `POST /auth/login`
요청 `{ email, password }` → 200 `{ token, admin: { id, displayName } }`. USER 계정이면 403. 관리자 앱에는 가입과 구글 로그인이 없다.

### `POST /auth/demo-login`
본문 없음 → 200 `{ token, admin }`. `DEMO_LOGIN_ENABLED`가 꺼져 있으면 404.

### `GET /me`
200 `{ id, displayName, brand }`. `brand`는 이 관리자가 맡은 브랜드 이름이다.

## 2. Dashboard와 Consumer Insight

### `GET /dashboard`
```ts
{ consentedUsers: number; signalsLast4Weeks: number;
  topHoldCategories: { category: SignalCategory; count: number }[];
  activeExperiments: { id: string; title: string; status: ExperimentStatus; shown: number; chosen: number; held: number }[];
  recheckNotices: { experimentId: string; summary: string; detectedAt: string }[];
  missionsWaiting: { id: string; goalText: string; stepNo: number; stepKey: StepKey }[];
  launchTestsWaiting: { id: string; title: string; status: LaunchTestStatus }[];
  brandChoice: BrandChoice;            // 아래 `GET /insights/brand-choice`의 기본 조건 값
  dataLabels: { real: number; sample: number } }
```

### `GET /insights/summary`
쿼리: `country`, `category`, `firstTimeBuyer`(true/false), `ownsCategory`, `weeks`(기본 4). 모두 선택.
```ts
{ segment: SegmentFilter; denominator: number;                  // 조건에 맞는 동의 사용자 수
  byCategory: { category: SignalCategory; count: number; share: number; sampleQuotes: string[] }[];
  classifiedBy: { model: number; rule: number; admin: number };
  routine: { ownsMoisturizer: number; layersBeforeSunscreen: number };
  competitorMentions: { competitorId: string; name: string; count: number; topBasis?: string }[];
  weeklyDelta: { category: SignalCategory; thisWeek: number; lastWeek: number }[];
  insights: { text: string; supportingCounts: { label: string; value: number }[] }[];   // AI 가 쓴 문장과 근거 수치
  dataLabels: { real: number; sample: number }; ai: AiMeta }
```
- `denominator`는 대상 조건에 맞고, `marketing` 동의가 있고, 기간 안에 보류나 반려 신호(`HOLD`, `REJECT`)가 한 건 이상 있는 사용자 수다. 선택 기록(`ACCEPT`)만 있는 사용자와 신호가 없는 사용자는 세지 않는다. `GET /dashboard`의 `signalsLast4Weeks`도 보류와 반려만 센다.
- `byCategory`는 사용자마다 가장 최근의 보류·반려 신호 하나로 센다. 그래서 사유별 수의 합은 `denominator`를 넘지 않는다.
- `denominator`, `count`, `share`는 코드가 계산한다. 모델은 `insights[].text`만 쓰고, 그 안에 숫자를 직접 쓰지 않는다(`supportingCounts`로 보여 준다).
- 조건에 맞는 기록이 없으면 `denominator=0`이고 빈 목록을 돌려준다. 값을 만들어 채우지 않는다.
- 이 API는 모델을 부르지 않는다. `insights`는 빈 목록이고 `ai`는 오지 않는다. 화면을 열 때마다 모델을 부르지 않기 위해서다. AI가 쓴 인사이트 문장은 미션 2단계의 출력에서 본다.

### `GET /insights/signals`
쿼리: 위와 같은 대상 조건, `signalCategory`, `page`, `size`(기본 20).
```ts
{ items: { id: string; userAlias: string; kind: SignalKind; textOriginal: string; lang: string; textTranslated?: string;
           category: SignalCategory; classifiedBy: ClassifiedBy; productName?: string;
           competitorName?: string; createdAt: string; dataLabel: DataLabel }[];
  total: number }
```

### `PATCH /insights/signals/{signalId}`
요청 `{ category: SignalCategory }` → 200. `classified_by=ADMIN`으로 바꾸고 `audit_logs`에 남긴다.

### `GET /insights/brand-choice?category=&weeks=`
추천에서 우리 브랜드를 고른 비율. `weeks` 기본 4, `category`는 선택.
```ts
type BrandChoice = { brand: string; category?: ProductCategory; weeks: number;
  exposures: number;        // 목록에 우리 브랜드 상품이 한 개 이상 든 추천 건수
  pickedOwn: number;        // 그 추천에서 우리 브랜드 상품의 "상품 페이지로 이동"을 누른 건수
  pickedOther: number;      // 우리 상품은 누르지 않고 다른 브랜드 상품을 누른 건수. 브랜드별로 나누지 않는다
  noPick: number;           // 아무 상품도 누르지 않은 건수
  ownShare: number | null;  // pickedOwn / exposures. exposures 가 0 이면 null
  dataLabels: { real: number; sample: number } }
```
- `marketing` 동의가 있는 사용자의 추천만 센다. `exposures = pickedOwn + pickedOther + noPick`.
- 한 추천에서 우리 상품과 다른 브랜드 상품을 모두 눌렀으면 `pickedOwn`으로 센다.
- 모든 값은 코드가 계산한다. 개인을 가리키는 값은 없다.

### `GET /trends?category=`
트렌드 대시보드. 집계에 동의한 사용자의 Twin에서 `active`이고 확인된 기준만 센다.
```ts
{ category?: ProductCategory; twins: { real: number; sample: number };
  preferIngredients: { name: string; count: number }[];   // 많은 순 10개
  avoidIngredients: { name: string; count: number }[];
  texture: { value: string; count: number }[]; scent: { value: string; count: number }[];
  finish: { value: string; count: number }[]; skinType: { value: string; count: number }[];
  holdCategories: { category: SignalCategory; count: number }[];   // 최근 4주
  dataLabels: { real: number; sample: number } }
```
- `twins.sample`은 시드 사용자의 Twin, `real`은 가입한 사용자의 Twin 수다. 데모 계정(소비자 A, B)의 Twin은 세지 않는다. 출시 시뮬레이션의 대상도 같다.
- `category`가 있으면 그 카테고리를 `firstTimeCategories`나 루틴에 가진 사용자로 좁힌다. 조건에 맞는 Twin이 없으면 0과 빈 목록.

## 3. Market Radar

입점 브랜드의 관점에서 `competitors`의 행은 같은 종류를 파는 미국 판매 채널이다. `isOwn=true`는 우리 브랜드가 파는 올리브영 미국 온라인몰이다. 같은 종류의 경쟁 브랜드 제품과의 비교는 2절의 `brand-choice`로 본다.

### `GET /competitors`
200 `{ items: { id, name, siteUrl, isOwn, positioningNote?, positioningQuotes: { aspect, text, quote, sourceUrl, dataLabel }[], dataLabel? }[] }`. `text`는 한 문장 요약이고 `quote`가 근거 인용이다.

### `GET /competitor-offers?competitorId=&status=ACTIVE`
```ts
{ items: CompetitorOffer[]; own: CompetitorOffer[] }     // own: 자사(올리브영 미국 온라인몰) 조건
type CompetitorOffer = {
  id: string; competitorId: string; competitorName: string; offerType: string; productRef?: string;
  priceUsd?: number; volumeMl?: number; pricePer10mlUsd?: number;       // 코드가 계산
  benefitText?: string; discountUsd?: number; discountPct?: number;
  minOrderUsd?: number; freeShippingThresholdUsd?: number; conditionText?: string;
  sourceUrl: string; sourceQuotes: Record<string, string>; quotesVerified: Record<string, boolean>;
  checkedAt: string; status: "ACTIVE" | "SUPERSEDED"; dataLabel: DataLabel | null;   // null 이면 "확인 필요"
  singleItemGap?: { itemPriceUsd: number; shortOfMinOrderUsd: number } };  // 선크림 한 개만 살 때 조건에 못 미치는 금액
```

### `POST /competitor-offers/extract`
붙여 넣은 안내문에서 조건을 뽑는다. 저장하지 않는다.
```ts
// 요청
{ competitorId: string; sourceUrl?: string; rawText: string; isHypothetical?: boolean }
// 응답 200
{ drafts: (Omit<CompetitorOffer, "id" | "status" | "checkedAt">)[]; unverifiedFields: string[]; ai: AiMeta }
```
`sourceQuotes`의 각 문장이 `rawText`에 그대로 있는지 코드로 확인해 `quotesVerified`에 넣는다. 확인되지 않은 필드는 화면에서 사람이 고쳐야 저장할 수 있다.
숫자 칸은 단위까지 맞아야 확인된 것이다. 할인율은 수 바로 뒤에 `%`·`percent`·`퍼센트`, 금액(`discountUsd`, `minOrderUsd`, `freeShippingThresholdUsd`, `priceUsd`)은 수 앞의 `$`·`USD`나 뒤의 `USD`·`달러`·`dollars`가 있어야 한다.
쓰임도 본다. 최소 주문액은 인용에 `orders of`·`orders over`·`minimum`·`or more`·`spend`·`이상`·`최소`가, 무료 배송 기준은 `ship`으로 시작하는 말이나 `배송`이 있어야 한다.

### `POST /competitor-offers`
확인한 초안을 저장한다. 요청은 초안 하나와 `checkedAt`.
- 같은 `competitorId`와 `offerType`의 `ACTIVE` 조건이 있으면 그것을 `SUPERSEDED`로 바꾸고 `competitor_changes`를 만든다.
- 변경이 생기면 `ACTIVE` 실험 가운데 영향이 있는 것을 `NEEDS_RECHECK`로 바꾼다. 영향 판단: 실험의 대상 조건이나 근거에 이 경쟁사 또는 `MIN_ORDER_SHIPPING`·`PRICE` 사유가 들어 있으면 영향 있음.
- 응답 201 `{ offer: CompetitorOffer; change?: CompetitorChange; recheckedExperimentIds: string[] }`

### `POST /competitors/{competitorId}/positioning/extract`
붙여 넣은 소개 글에서 포지셔닝을 뽑는다. 저장하지 않는다.
```ts
// 요청
{ sourceUrl?: string; rawText: string; isHypothetical?: boolean }
// 응답 200
{ items: PositioningItem[]; unverified: string[]; ai: AiMeta }
type PositioningItem = { aspect: "TARGET" | "PRICE_RANGE" | "CURATION" | "MESSAGE"; text: string;   // 한 문장 요약
                         quote: string; quoteVerified: boolean; sourceUrl?: string };
```
- 측면마다 근거 인용이 있어야 한다. 인용이 붙여 넣은 글에 그대로 있는지 코드로 확인한다. 근거가 없는 측면은 내보내지 않는다. 지어내지 않는다.
- 규칙 대체는 확신이 없으면 빈 목록을 돌려준다.

### `PUT /competitors/{competitorId}/positioning`
요청 `{ items: PositioningItem[]; rawText: string; isHypothetical?: boolean }` → 200 경쟁사 한 건. 서버가 인용을 다시 대조하고, 확인되지 않은 항목이 있으면 422. `competitors.positioning_quotes`에 `{aspect, text, quote, sourceUrl}` 목록으로, `positioning_note`에 요약 문장을 이어 붙여 저장한다. 가상 자료면 그렇게 표시한다.

### `GET /competitor-changes`
```ts
{ items: CompetitorChange[] }
type CompetitorChange = { id: string; competitorName: string; before: CompetitorOffer; after: CompetitorOffer;
  summary: string; impact?: { affectedSignalCount: number; note: string }; detectedAt: string; dataLabel: DataLabel };
```

## 4. AI Consumer Panel

### `GET /panels`, `GET /panels/{panelId}`
```ts
type Panel = { id: string; name: string; filters: SegmentFilter & { types?: string[] };
  size: number; realValidated: number; demoPersona: number;
  members: { id: string; kind: PanelMemberKind; label: string; type: string;
             holdout?: Score; keyCriteria: string[] }[] };
```

### `POST /panels`
요청 `{ name: string; filters: SegmentFilter & { types?: string[] }; size?: number }`(기본 12) → 201 `Panel`.
- 먼저 조건에 맞고 `marketing` 동의가 있으며 재검증(`HOLDOUT`)을 끝낸 실제 Twin을 넣는다. 모자라면 시연용 페르소나로 채운다.
- 응답과 화면에 두 수를 따로 보여 준다. 실제 Twin이 0이면 "모두 시연용 페르소나"라고 표시한다.

## 5. AI Beauty Lab (미션)

단계 정의, 상태 전이, 재실행 규칙은 [06-AI-에이전트-명세서](06-AI-에이전트-명세서.md) 4절.

### `POST /missions`
요청 `{ goalText: string; panelId?: string }` → 201 `Mission`. 만들자마자 1단계가 실행을 시작한다.

### `GET /missions`
200 `{ items: { id, goalText, status, currentStep, updatedAt }[] }`

### `GET /missions/{missionId}`
화면이 2초마다 읽는다.
```ts
type Mission = { id: string; goalText: string; status: MissionStatus; currentStep: number; plan?: MissionPlan;
  panel?: Panel; steps: MissionStep[]; strategies: Strategy[]; experimentId?: string; updatedAt: string };
type MissionStep = { stepNo: number; key: StepKey; title: string; status: StepStatus; runCount: number;
  allowedActions: DecisionAction[];              // WAITING_DECISION 일 때만 채워진다
  output?: unknown;                              // 단계별 형식은 06 문서 4-3절
  decision?: { action: DecisionAction; reason?: string; patch?: unknown; decidedAt: string };
  staleReason?: string; error?: string; ai?: AiMeta; startedAt?: string; finishedAt?: string };
type Strategy = { id: string; round: number; label: string; composition: string; promotionType: PromotionType;
  benefitText: string; priceUsd: number; promoCostUsd: number; targetRule?: SegmentFilter; quantityCap?: number;
  estimatedMonthlyUnits?: number; rationale: string;
  evidence: { kind: "SIGNALS" | "COMPETITOR" | "PANEL"; text: string; refId?: string }[];
  panelChoice?: { count: number; share: number } };
```

### `POST /missions/{missionId}/steps/{stepNo}/decision`
```ts
// 요청
{ action: DecisionAction; reason?: string;
  patch?: unknown;                               // REVISE 일 때. 단계별 형식은 아래
  constraints?: { stockLimit?: number; budgetUsd?: number } }   // REJECT 일 때 선택. 없으면 reason 에서 뽑는다
// 응답 200
Mission
```

| 단계 | 받는 action | `patch` 형식 | 결과 |
| --- | --- | --- | --- |
| 1 | `APPROVE`, `REVISE` | `Partial<MissionPlan>` (예: `{ segment: { firstTimeBuyer: true } }`) | `REVISE`면 계획을 고치고 영향 받는 단계를 `STALE`로 만든 뒤 다시 실행 |
| 2, 3, 5, 9 | `ACK` | 없음 | 다음 단계로 |
| 4 | `APPROVE`, `REVISE` | `{ panelId?: string; strategies?: Partial<Strategy>[] }` | `REVISE`면 5, 6을 다시 실행 |
| 6 | `APPROVE`, `REJECT` | 없음 | `APPROVE`면 7을 `SKIPPED`로 두고 8로. `REJECT`면 `reason`이 필수이고 7을 실행 |
| 7 | `APPROVE`, `REJECT` | 없음 | `REJECT`면 새 `reason`으로 7을 다시 실행(최대 3번) |
| 8 | `APPROVE`, `REVISE`, `REJECT` | `{ quantityCap?: number; targetRule?: SegmentFilter }` | `APPROVE`면 실험을 만들고 9를 실행. `REJECT`면 7로 |

- 허용되지 않은 action, 대기 상태가 아닌 단계에 대한 요청은 409. 결정은 번호가 가장 앞선 대기 단계에만 받는다.
- 예외: 1단계의 `REVISE`는 1단계가 끝난 뒤에도 받는다. 조건은 미션이 결정을 기다리는 중이고, 도는 단계가 없고, 실험을 만들기 전일 때다. 화면은 이때 "계획 다시 고치기"를 따로 보여 준다.
- `REJECT`는 6, 7, 8단계 모두 `reason`이 필수다(없으면 422). 7단계의 `REJECT`는 세 번까지 받는다.
- 실험은 8단계 `APPROVE` 요청 안에서 만든다. 승인한 사람을 기록에 남기기 위해서다.
- `REJECT`와 `REVISE`의 `reason`은 그대로 저장하고 다음 실행의 입력으로 넘긴다.

### `POST /missions/{missionId}/steps/{stepNo}/retry`
`FAILED` 단계를 다시 실행한다. 200 `Mission`.

### `GET /missions/{missionId}/trace`
200 `{ traces: { stepNo: number; runCount: number; steps: TraceStep[] }[] }`. `TraceStep`은 USER 문서의 `/traces` 응답과 같다.

### `GET /missions/{missionId}/report` (P1)
200 `{ target, product, price, promotion, positioning, validation, sources: {...}[], ai }`

## 6. 실험

실험 결과의 건수와 보류 사유는 조회 시점에 마케팅 집계에 동의한 참여자만 포함한다. 실험 수량 한도에는 모든 유효 노출이 포함된다.

### `GET /experiments`, `GET /experiments/{experimentId}`
```ts
type Experiment = { id: string; missionId: string; title: string; status: ExperimentStatus;
  strategy: Strategy; targetRule: SegmentFilter; quantityCap?: number;
  counts: { eligible: number; shown: number; chosen: number; held: number; dismissed: number; suppressed: number };
  heldReasons: { category: SignalCategory; count: number; sampleQuotes: string[] }[];
  recheck?: { reason: string; change: CompetitorChange };
  startedAt: string };
```
`suppressed`는 Twin이 그 고객에게 권하지 않아 보이지 않은 수다. 실험이 열린 뒤에 대상 조건에 들어온 사용자의 노출은 그 사용자가 `/offers`를 부를 때 만든다.

### `POST /experiments/{experimentId}/status`
요청 `{ status: "ACTIVE" | "PAUSED" | "ENDED" }` → 200 `Experiment`.

### `POST /experiments/{experimentId}/recheck`
`NEEDS_RECHECK`에서만. 요청 `{ action: "KEEP" | "REOPEN"; note?: string }`.
- `KEEP`: 그대로 `ACTIVE`로 되돌린다.
- `REOPEN`: 실험을 `PAUSED`로 두고 원래 미션의 3단계를 `STALE`로 만들어 3, 6, 7, 8을 다시 실행한다.

## 7. Product Discovery (P1)

### `GET /discovery/opportunities`
200 `{ items: { need: string; direction: string; supportingSignals: number; sampleQuotes: string[] }[]; ai }`

## 8. 품질

### `GET /quality`
```ts
{ evals: { task: string; label: string; total: number; modelCorrect: number | null; ruleCorrect: number; ranAt: string }[];
  twinValidation: { participants: number; calibration: Score; holdout: Score };
  quoteChecks: { total: number; verified: number };
  llmCalls: { task: string; calls: number; fallbackCount: number; avgLatencyMs: number }[];
  modelName?: string }
```
`modelCorrect`가 `null`이면 화면에 "아직 재지 않음"으로 보여 준다.

## 9. 데모 관리

### `POST /demo/reset`
`DEMO_LOGIN_ENABLED`가 켜져 있고 데모 관리자 권한과 전용 DB 스키마가 모두 확인되면 데모 데이터를 초기화한다. 일반 계정과 조사 자료는 별도 스키마에 보관한다. 200 `{ ok: true }`.

## 10. 출시 시뮬레이션 (Launch Test)

사용자가 확정한 Twin으로 해당 브랜드의 신제품을 평가한다. 소비자는 `/me/brand-research-consent`에서 브랜드별 조사에 참여하거나 철회한다. 디자인 화면에서 생성한 신제품 사전테스트는 계획의 트렌드 항목, 제품 적합도, 변경안과 설문에 동일한 초대 기준을 적용한다. 설문 점수에는 해당 브랜드에 조사 참여를 허용한 실제 계정의 Twin만 들어간다.

```ts
type LaunchTest = { id: string; title: string; concept: ProductConcept; plan: LaunchPlan; status: LaunchTestStatus;
  result?: LaunchResult; proposal?: LaunchProposal;
  revisedConcept?: ProductConcept; revisedResult?: LaunchResult;
  survey: LaunchSurvey | null; revisedSurvey: LaunchSurvey | null;
  comparison?: LaunchComparison | null;   // 수정안 평가 시 같은 Twin의 원안·수정안 적합도를 비교한다.
  decisions: { stage: "PLAN" | "PROPOSAL" | "CONFIRM"; action: DecisionAction; note?: string; at: string }[];
  allowedActions: DecisionAction[]; ai: AiMeta; dataLabel: DataLabel; createdAt: string }
```

`ProductConcept.priceUsd`가 0보다 크면 그 정가를 각 Twin의 예산 기준(`budget_usd`)과 대조한다. 가격이 예산 이하면 일치, 넘으면 충돌이고, 다른 제품 항목과 같은 무게로 단계에 들어간다(`required`가 아니라 넘는다고 바로 `LOW`가 되지는 않는다). 가격이 없거나 0이면 대조하지 않는다. 예산을 넘은 이유는 예산 값이 사람마다 달라도 `reasons`에 `key="budget_usd"`, `value="over"` 한 줄로 묶고 `ingredient=false`다. 가격을 바꾸는 변경 후보는 만들지 않는다. 전후 비교의 `resolved`·`remaining`·`introduced`에도 같은 `budget_usd`·`over`로 들어간다.

`LaunchResult.labelStatus`는 전성분 표기가 있으면 `FULL`, 주요 성분만 있으면 `KEY_ONLY`다. `KEY_ONLY`여도 단계(`verdicts`)와 이유는 적은 성분만으로 판정한 것이다. `ingredientUnknown`은 전성분에 기피 성분이 들어가면 결과가 달라지는 사람 수다(`FULL`이면 0).

### `POST /launch-tests`
요청 `{ concept: ProductConcept; goalText?: string; surveyPanelOnly?: boolean }` → 201 `LaunchTest`. 계획을 세운 상태(`WAITING_PLAN`)로 돌려준다. `concept.name`과 `category`는 필수. 전성분 표기와 주요 성분이 모두 없으면 422.

디자인 화면은 `surveyPanelOnly: true`로 생성한다. 회차별 초대 대상 최대 50명의 제품 적합도에서 `proposal.changes[].because.count`를 계산한다. 이 변경안의 근거는 제품 설계와 확인된 취향을 비교한 결과다. Twin이 제시한 보완점은 `survey.responses[].suggestedChange`에서 읽는다. 기존 호출 방식은 기본값 `false`이고, 그 모드로 만든 테스트의 적합도와 변경안에는 시연용 Twin이 포함될 수 있다. 생성 시 정한 모드는 계획 수정 후에도 유지된다.

`surveyPanelOnly: true`로 만들어도 대상 조건에 맞는 동의한 실제 Twin 이 5명(`MIN_VALID`, 점수를 내는 최소 유효 응답 수) 미만이면 샘플 포함 방식으로 내려간다. 그때 계획은 `surveyPanelOnly: false`, `sampleFallback: true`이고 적합도 평가(`result`), 변경안(`proposal`), 전후 비교(`comparison`)는 샘플 Twin 을 포함한 전체 대상으로 한다. 개인별 설문(`survey`)은 그래도 동의한 실제 사용자만 받는다. 5명 이상이면 지금과 같다(`sampleFallback: false`).
`plan`에 두 칸이 있다. `sampleFallback: boolean`(위 이유로 샘플을 포함했는지, 기본 `false`), `fitTwins: { real: number; sample: number } | null`(적합도 평가 대상의 실제·샘플 수, 계획 승인·수정 때 다시 센다). 옛 기록에는 두 칸이 없어 기본값(`false`, `null`)으로 읽힌다. 계획 수정(PLAN REVISE)도 두 칸을 유지한다. `eligibleSurveyTwins`의 뜻(설문에 초대할 실제 Twin 수)은 그대로다.

### `GET /launch-tests`, `GET /launch-tests/{id}`
목록은 `{ items: { id, title, status, createdAt, evaluated?, lowCount?, revisedLowCount? }[] }`.

### `POST /launch-tests/{id}/decision`
```ts
{ expectedVersion: number;         // 검토한 LaunchTest.decisions.length (초기값 0)
  stage: "PLAN" | "PROPOSAL" | "CONFIRM"; action: DecisionAction;   // ACK 는 쓰지 않는다
  plan?: LaunchPlan;              // PLAN 을 REVISE 할 때
  changes?: ConceptChange[];      // PROPOSAL 을 REVISE 할 때. 대안을 사람이 고친 값
  note?: string }                 // REJECT 는 필수
```
→ 200 `LaunchTest`

| 상태 | 받는 결정 | 결과 |
| --- | --- | --- |
| `WAITING_PLAN` | `PLAN` 의 `APPROVE`, `REVISE` | 승인한(또는 고친) 계획의 대상과 트렌드 항목으로 시뮬레이션하고 근거와 대안을 만든다. `WAITING_PROPOSAL` |
| `WAITING_PROPOSAL` | `PROPOSAL` 의 `APPROVE`, `REVISE` | 대안(또는 고친 변경)을 적용한 콘셉트로 다시 시뮬레이션한다. `WAITING_CONFIRM` |
| `WAITING_PROPOSAL` | `PROPOSAL` 의 `REJECT` | 사유를 읽어 앞에서 낸 변경을 뺀 다른 대안을 낸다. `proposal.round`가 1 오른다. 상태는 그대로. 남은 후보가 없으면 `changes`가 빈 대안과 그 사실을 적은 설명 |
| `WAITING_CONFIRM` | `CONFIRM` 의 `APPROVE` | `CONFIRMED` |
| `WAITING_CONFIRM` | `CONFIRM` 의 `REJECT` | 사유를 읽어 다른 대안을 낸다. `WAITING_PROPOSAL` |

- 다른 결정이 먼저 저장되어 버전이 바뀌면 409와 최신 상태·버전을 돌려준다. 화면은 상세를 다시 읽고 재검토를 요청한다. 같은 관리자가 같은 버전의 동일 요청을 재전송하면 결정을 한 번만 기록하고 현재 상세를 200으로 반환한다.
- 성분 제거를 승인하면 전성분과 주요 성분에 중복된 해당 성분 표기를 함께 제거한다.
- 상태에 맞지 않는 결정은 409. `REJECT`에 `note`가 없으면 422.
- 대상 Twin이 0명이면 시뮬레이션하지 않고 `WAITING_PLAN`에 머문다. 응답은 200이고 `plan.note`에 대상을 고치라는 안내를 넣는다.
- 모든 결정은 `decisions`와 `audit_logs`에 남는다.
- 적합도와 집계는 코드로 계산한다. 계획(`plan_launch_test`)과 대안 설명(`explain_launch_result`)에는 `ai.mode`, 전후 비교 설명(`explain_launch_change`)에는 `comparison.explanationMode`, 설문 응답에는 `survey.agentMode`로 각 단계의 실행 방식을 표시한다. 모델 호출 실패 시 규칙을 적용한다.

### 신제품 설문 응답

계획 생성 시 `plan.eligibleSurveyTwins`는 해당 브랜드에 동의한 확정 Twin 중 대상 조건에 맞아 초대할 예정인 인원이다(최대 50명). 예전 계획에서 값이 없으면 `null`이다. 계획 승인 또는 수정 시 대상과 동의를 다시 확인하고 `survey`에 원안 결과를 기록한다. 대안 승인 또는 수정 시에도 참여 동의를 다시 조회하고 `revisedSurvey`에 수정안 결과를 저장한다. 상세 GET은 각 평가 시점의 저장 결과를 반환한다.

원안과 수정안의 개별 평가 응답은 상세 GET의 `survey.responses`와 `revisedSurvey.responses`에서 조회한다. 최초 생성 시점과 설문 도입 전에 완료한 기록은 `survey: null`이다. 설문 집계만 저장하던 시기의 기록은 `responses: []`이며 새 설문부터 개별 응답이 남는다.

현재 관리자 서버는 `OWN_BRAND`로 한 브랜드를 운영한다. 기존 DB를 업그레이드할 때는 기존 브랜드 설정을 유지한다. 동의 테이블을 처음 추가하면서 이전 출시 테스트를 그 브랜드에 귀속하고, 이후 조회와 결정은 저장된 브랜드 범위에서 처리한다.

| 필드 | 프런트에서 읽을 값 |
| --- | --- |
| `status`, `totalScore`, `insufficiencyReasons` | `completed` 또는 `insufficient_data`. 종합 점수는 100점 만점이며, 산출을 보류하면 `null`과 사유가 온다. |
| `panel` | 질문, 초대한 Twin 수, 유효·보류 응답 수, 1~5점 응답 분포, 환산 점수. 동의하고 대상 조건에 맞는 Twin을 최대 50명까지 초대한다. 유효 응답이 5개 이상이면 평균 별점을 `(평균 − 1) × 25`로 환산한다. |
| `responses[]` | 이번 설문에서만 사용하는 익명 번호 `ordinal`, 생성 방식 `mode`, 종합 판단 `verdict`(긍정 `positive`, 복합 `mixed`, 부정 `negative`, 보류 `abstained`), 1~5점 `rating`(보류 시 `null`). 구매·선호 이유는 `buyReason`, 망설인 이유는 `hesitationReason`, 보류 근거는 `abstainReason`, 제안은 `suggestedChange`로 표시한다. 해당 근거가 없는 항목은 `null`이다. |
| `responses[].evidence` | 각 근거 문장의 필드명을 키로 사용한다. 예컨대 `evidence.hesitationReason`을 같은 행의 `hesitationReason`과 함께 읽으면 어떤 제품 조건과 선호를 비교했는지 확인할 수 있다. |
| `trend`, `sources` | 보유 후기 아카이브에서 해당 제품군의 마지막 제출일까지 30일을 조회한다. 태그가 있는 고유 후기 중 제품과 관련된 주제를 언급한 비율을 계산한다. 출처, 기간, 전체 후기 수와 예시 후기의 파일·레코드 번호를 제공한다. 작성자 국가가 없어 `reviewMarket`은 `null`이다. |
| `explanations`, `improvements`, `evidence` | 설명과 보완점의 `evidenceIds`를 `evidence[].evidenceId`에 연결한다. 각 근거에 집계 항목, 분자·분모, 출처와 스냅샷 식별자가 들어간다. |

종합 점수는 반올림 전 패널 점수 70%와 후기 주제 언급률 30%를 합쳐 소수 첫째 자리로 표시한다. 어느 한쪽 점수를 구할 수 없으면 확인 가능한 부분 점수와 보류 사유를 함께 반환한다. 후기 주제 언급률은 과거 후기에서 그 주제가 나온 빈도다. 설문에는 구매 의향 또는 콘셉트 선호도 중 적용한 지표가 명시된다. 두 시점 사이에 동의 또는 적격 조건이 바뀌면 원안과 수정안의 응답 수가 달라질 수 있다.

통합 앱은 `CMO_LLM_MODEL`이 지정되면 해당 모델을 사용하고, 미지정이면 `OPENAI_MODEL`을 사용한다. 게이트웨이를 쓰는 환경은 앱의 `OPENAI_BASE_URL`과 `OPENAI_KEY_HEADER`를 따른다. 모델 또는 키가 없거나 `CMO_LLM_MODEL`을 빈 문자열로 지정하거나 `LLM_MODE=mock`이면 프로필 규칙으로 평가한다.

각 Twin의 모델 호출에는 제품 속성과 해당 Twin의 익명화된 비교 근거를 전달한다. 응답에는 이름·이메일·계정 ID·원본 프로필을 포함하지 않는다. `responses[].mode=model`은 근거 검증을 통과한 모델 응답, `profile_rules`는 제품과 확인된 선호를 비교한 규칙 응답이다. 개별 호출 실패나 검증 실패 시 해당 응답만 규칙으로 평가한다. `fallbackReason`은 각각 `provider_unavailable` 또는 `invalid_model_response`이고 성공한 모델 응답은 보존한다. 두 방식이 섞이면 `agentMode=mixed`다.

### `GET /launch-tests/{id}/trace`
200 `{ traces: { stage: string; steps: TraceStep[] }[] }`. 화면의 "에이전트가 한 일"이 쓴다. 계획, 시뮬레이션, 변경 후보, 고른 변경, 거른 항목이 단계로 남는다.

`LaunchTest.ai`는 테이블에 남긴 값만 돌려준다. `mode`와 `traceId`는 실제 값이고 `model`은 `null`, `latencyMs`는 0이다.

점검용 공개 경로: `GET /api/v1/demo/admin/trends`, `POST /api/v1/demo/admin/launch-tests/preview`(저장하지 않고 시드 Twin에 돌린 `LaunchResult`만 돌려준다).

## 디자인(Ditto) 화면의 집계

`GET /admin/ditto/overview?category=` 는 디자인의 트렌드 화면과 아이디어 화면이 쓰는 집계다. 필드와 기준은 `14-디자인-화면-연결.md` 3절에 적었다.
