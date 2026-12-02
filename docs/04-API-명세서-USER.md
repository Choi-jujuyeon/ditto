# 04. API 명세서 — USER

소비자 웹앱(`web/user`)이 쓰는 API. 기준 경로는 `/api/v1`. 관리자 API는 [05-API-명세서-ADMIN](05-API-명세서-ADMIN.md).

## 1. 공통 규칙

- 요청과 응답은 JSON, 필드는 `camelCase`. 타입 표기는 TypeScript 형식으로 적는다. 열거형 값은 [03-데이터-명세서](03-데이터-명세서.md) 2절.
- 인증: `Authorization: Bearer <토큰>`. 토큰의 `aud`가 `user`여야 한다.
- 모든 Pydantic 모델은 `app/schemas/`에 두고 `/openapi.json`에 나오게 한다. 프런트 타입은 거기서 만든다.

오류 형식:

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "사람이 읽을 문장", "details": {} } }
```

| 상태 | code | 언제 |
| --- | --- | --- |
| 401 | `UNAUTHENTICATED` | 토큰 없음, 만료 |
| 403 | `FORBIDDEN` | 권한이나 `aud`가 다름 |
| 403 | `CONSENT_REQUIRED` | 필요한 동의가 꺼져 있음 |
| 404 | `NOT_FOUND` | 대상 없음, 꺼진 기능 |
| 405 | `METHOD_NOT_ALLOWED` | 있는 경로를 다른 메서드로 부름 |
| 409 | `CONFLICT` | 상태가 맞지 않음(이미 답한 문항 등) |
| 422 | `VALIDATION_ERROR` | 입력 형식 오류 |
| 429 | `RATE_LIMITED` | 호출이 너무 잦음 |
| 500 | `INTERNAL` | 그 밖의 오류 |

모델을 쓰는 응답에는 아래 `ai` 필드가 붙는다. 모델이 실패해도 규칙 처리로 200을 돌려준다.

```ts
type AiMeta = { task: string; mode: "MODEL" | "FALLBACK_RULE"; model?: string; latencyMs: number; traceId?: string };
```

공통 타입:

```ts
type DataLabel = "REAL" | "SAMPLE" | "HYPOTHETICAL";
type Criterion = {
  id: string; key: CriterionKey; value: unknown; condition?: string; required: boolean;
  origin: CriterionOrigin; confirmed: boolean; sourceUtterance?: string; weight: number;
};
type Twin = { id: string; status: TwinStatus; summary: string; version: number; criteria: Criterion[];
              validation?: { calibration: Score; holdout: Score } };
type Score = { total: number; match: number };
type ProductBrief = { id: string; brand: string; name: string; category: ProductCategory;
                      priceUsd: number | null; volumeMl: number | null; texture?: string; dataLabel: DataLabel };   // 세트는 volumeMl 이 null
type Promotion = { id: string; productId: string; type: PromotionType; label: string; discountPct?: number;
                   priceAfterUsd?: number; minOrderUsd?: number; giftText?: string; sampleOptions?: ProductBrief[];
                   isExperiment: boolean };
type Evidence = { level: EvidenceLevel; reviewId?: string; quote?: string; quoteTranslated?: string;
                  quoteVerified: boolean; note?: string };
```

## 2. 인증과 내 정보

### `GET /auth/config`
로그인 화면이 무엇을 보여 줄지 정하는 공개 설정. 인증 없이 부른다.
```ts
{ googleClientId: string | null; signupEnabled: boolean; demoLoginEnabled: boolean }
```

### `POST /auth/signup`
요청 `{ email: string; password: string; displayName: string; consents?: Consents }` → 201 `{ token: string; user: Me }`.
- 비밀번호가 8자 미만이거나 이메일 형식이 아니면 422. 이미 있는 이메일이면 409. `SIGNUP_ENABLED`가 꺼져 있으면 404.
- `consents`를 생략하면 `personalization=true`, 나머지는 `false`.

### `POST /auth/google`
요청 `{ credential: string }`(구글이 브라우저에 준 ID 토큰) → 200 `{ token: string; user: Me; created: boolean }`.
- 토큰 검증에 실패하면 401. `GOOGLE_CLIENT_ID`가 없으면 404. 관리자 계정이면 403.
- 계정을 찾거나 만드는 규칙은 [02-기술-명세서](02-기술-명세서.md) 6절.
- 구글로 미확인 계정의 소유자를 확인하면 이전 로그인 토큰은 401이고, 구글 로그인에서 발급한 새 토큰부터 사용할 수 있다.

### `POST /auth/login`
요청 `{ email: string; password: string }` → 200 `{ token: string; user: Me }`. ADMIN 계정이면 403.

### `POST /auth/demo-login`
요청 `{ persona?: "consumer_a" | "consumer_b" }`(기본 `consumer_a`) → 200 `{ token, user }`. `DEMO_LOGIN_ENABLED`가 꺼져 있으면 404.
소비자와 관리자 데모 로그인은 전용 시드 스키마를 사용한다. 데모에서 한 작업과 초기화는 이 스키마에만 적용된다.

### `GET /me`
```ts
type Me = { id: string; email: string; displayName: string; hasPassword: boolean; hasGoogle: boolean;
            locale: "en" | "ko"; country: string;
            consents: Consents; twinStatus: TwinStatus | null; isDemo: boolean };
type Consents = { personalization: boolean; marketing: boolean; experiment: boolean };
```

### `PUT /me/consents`
요청 `Consents` → 200 `Consents`. `marketing`을 끄면 그 뒤로 이 사용자의 기록은 집계에서 빠지고, `experiment`를 끄면 실험 선택지가 보이지 않는다.

### `GET /me/brand-research-consent`

로그인한 소비자의 Twin이 어느 브랜드의 신제품 설문에 참여할 수 있는지 조회한다. 200 응답은 `{ brand: string, granted: boolean }`이다. `brand`는 현재 입점 브랜드의 이름이다. 해당 브랜드에 동의한 기록이 없으면 `granted`는 `false`다.

### `PUT /me/brand-research-consent`

앞서 조회한 `brand`와 소비자가 선택한 `granted`를 보낸다. `true`는 그 브랜드의 신제품 설문에 참여할 수 있도록 허용하고, `false`는 이후 설문에서 Twin을 제외한다. 200 응답은 저장한 두 값을 돌려준다. 같은 선택을 다시 보내도 한 건으로 유지한다. 브랜드가 달라졌다면 409가 반환되며 현재 브랜드를 다시 조회해야 한다. 개인 추천, 마케팅 집계, 실험 참여 동의는 별도로 관리한다.

소비자 화면의 설정에서 선택을 바꿀 수 있다. 프로필을 확정한 뒤 참여 조건을 만족하면 해당 브랜드 CMO는 익명 번호와 함께 Twin이 응답한 평가 이유와 보완점을 본다. 철회 전에 이미 완료한 설문에는 평가 당시의 익명 응답이 남는다.

### `GET /home`
```ts
{ twin: { status: TwinStatus | null; summary?: string; confirmedCount: number; inferredCount: number };
  offers: Offer[]; recentTests: { id: string; kind: TestKind; productName: string; suggestion: string; createdAt: string }[];
  suggestedProducts: ProductBrief[] }
```

## 3. 상품

### `GET /products?category=&q=&brand=&limit=50&offset=0`
200 `{ items: ProductBrief[]; total: number; limit: number; offset: number }`. 검색어는 상품명·브랜드·전성분 표기에 적용한다. `brand`는 대소문자를 무시하고 브랜드가 정확히 같은 상품만 남긴다. `total`은 검색, 카테고리, 브랜드를 적용한 전체 수다. `limit`은 1~100이고 가격 미확인은 `null`이다. 정렬은 카테고리 순서, 상품명, 상품 ID 순이라 `offset`으로 쪽을 넘겨도 순서가 바뀌지 않는다.

### `GET /products/brands?category=&q=`
200 `{ items: { name: string; count: number }[]; total: number }`. `q`와 `category`를 `GET /products`와 같게 적용한 상품의 브랜드와 상품 수를, 상품 수가 많은 순(같으면 이름 순)으로 돌려준다. 대소문자만 다른 브랜드는 하나로 센다. `items`는 최대 60개이고 `total`은 조건에 맞는 브랜드 수다. 브랜드가 빈 상품은 세지 않는다. 인증은 `GET /products`와 같다. 맞는 것이 없으면 빈 목록으로 200 이다.

### `POST /products/identify`
사진으로 찾기(FR-U-26). 요청 `{ imageBase64: string; mimeType: "image/jpeg" | "image/png" | "image/webp" }`. `imageBase64`는 data URL 머리말 없이 base64 만 보낸다. 디코딩한 크기는 3MB 이하다. base64 가 아니거나 비었거나 3MB 를 넘으면 422 `VALIDATION_ERROR`. multipart 는 받지 않는다.

200 `{ read: { brand: string | null; name: string | null }; candidates: ProductBrief[]; ai: AiMeta }`. 모델(`read_product_photo`)이 포장에 보이는 브랜드와 이름을 읽고, 서버가 그 글자로 `GET /products?q=`와 같은 검색을 한다. 질의 순서는 `브랜드 이름` → `이름` → `브랜드` → 읽은 낱말을 이은 것이고, 앞 질의의 결과부터 중복 없이 5개까지 채운다. `candidates`의 상품 ID 는 검색 결과에서만 나온다. 자동으로 추가하지 않는다. 규칙 대체(`LLM_MODE=mock`이거나 모델 실패)면 `read`는 둘 다 `null`, `candidates`는 빈 목록, `ai.mode`는 `FALLBACK_RULE`이고 200 이다. 사진과 base64 는 DB, 로그, `llm_calls`, `agent_traces`에 남기지 않는다.

### `GET /products/{productId}`
200 `ProductBrief & { keyIngredients: string[]; fullIngredients: string; usageNote?: string; setItems?: ProductBrief[]; promotions: Promotion[]; reviewCount: { total: number; ko: number; en: number; und: number } }`

### 상품의 출처와 과거 후기 조회

`GET /products/{productId}/sources?skinType=combination`은 선택한 상품의 출처와 해당 ID에 직접 연결된 Kaggle 후기를 페이지로 나눠 돌려준다. `limit`은 기본 50·최대 100, `offset`은 0부터이며 `total`은 같은 피부 타입 조건에 해당하는 전체 건수다. 소비자 인증은 상품 상세와 같다. `productEvidence`에는 자료 시점, 옵션 및 출처가 있다. 2023년 기록 상품이면 `dataset`에 자료 이름, 올린 사람, 주소, 올린 사람이 표기한 라이선스(`licenseAsListed`, `licenseUrl`)가 있다. 그 밖의 상품은 `null`이다. 현재 상품과 과거 상품은 별도 ID로 조회한다. `items`의 `originalText`는 실제 원문이 로컬 DB에 적재된 경우만 채운다. 공개 자료만 있는 환경에서는 별점, 자가 기재 피부 타입, 작성일과 원본 CSV의 레코드 번호로 근거를 확인한다. 알려진 상품에 자료가 없으면 빈 목록, 없는 상품은 404다.

## 4. My Twin

### `GET /twin`
200 `Twin`. 아직 없으면 404.

### `POST /twin/bootstrap`
잘 맞았던 제품으로 Twin을 만든다. 화면은 `likedProductIds`와 `likedNote`를 보낸다. 나머지 항목은 예전 방식(직접 고르기)이며 그대로 받는다. 모든 항목은 선택이고 하나만 있어도 된다.
```ts
// 요청
{ likedProductIds?: string[];          // 잘 맞았던 제품. 최대 3
  likedNote?: string;                  // 왜 좋았는지 한 줄
  skinType?: string; concerns?: string[]; texture?: string; avoidIngredients?: string[];
  budgetUsd?: number; layeringFrequency?: string; firstTimeCategories?: ProductCategory[]; freeText?: string }
// 응답 201
{ twin: Twin; report?: TwinReport; followUpQuestion?: string; ai: AiMeta }
type TwinReport = { summary: string;
  findings: { criterionId: string; text: string;      // "가벼운 제형을 고르시는 편 같아요"
              basis: { productId: string; productName: string; field: "texture" | "scent" | "finish" | "ingredient"; value: string }[] }[] }
```
- 직접 고른 값은 `origin=USER_STATED, confirmed=true`. `freeText`와 `likedNote`에서 뽑은 값은 `AI_INFERRED, confirmed=false`.
- 잘 맞았던 제품에서 나온 짐작은 코드가 찾는다. 고른 제품들의 `texture`, `scent`, `finish`가 모두 같으면 그 값을 기준으로 제안한다. 고른 제품 모두의 전성분 표기에 향료가 없으면 `avoid_ingredient` "Fragrance"를 제안한다. 고른 제품이 둘 이상이고 모두의 주요 성분에 같은 성분이 있으면 `prefer_ingredient`로 제안한다(두 개까지). 제품이 하나면 그 제품의 표기를 쓰되 `prefer_ingredient`는 만들지 않는다. 실제 카탈로그 상품은 제형과 향 표기가 비어 있을 수 있고, 그때는 성분에서 나온 짐작만 낸다. 모두 `AI_INFERRED, confirmed=false`이고 `source_utterance`에 근거가 된 제품 이름과 표기를 적는다.
- `skin_type`은 제품에서 만들지 않는다. `followUpQuestion`으로 묻는다.
- `report.findings[].text`와 `summary`는 `write_twin_report` 작업이 쓴다. 숫자와 단정하는 말을 쓰지 않는다.
- 고른 제품은 `routine_items`에 `status=IN_USE`, `slot=BOTH`로 넣는다. 사용자가 루틴 화면에서 고칠 수 있다.
- 화면의 "맞아요"는 `PATCH /twin/criteria/{id}`에 `{ confirmed: true }`, "아니에요"는 값을 고치는 `PATCH`나 `DELETE`다. 확인하지 않은 짐작은 추천 순위에 쓰이지 않는다.
- 없는 상품 ID는 422.

### `POST /twin/chat`
개인 추천 동의가 꺼져 있으면 403 `CONSENT_REQUIRED`를 반환한다.
Twin 에이전트와의 대화. 상품을 보고 있으면 `context.productId`를 넣는다.
```ts
// 요청
{ message: string; conversationId?: string; context?: { productId?: string; promotionId?: string } }
// 응답 200
{ conversationId: string; reply: string;
  proposedCriteria: Criterion[];        // confirmed=false 로 저장된 새 기준
  changedCriteria: { before: Criterion; after: Criterion }[];   // 기존 기준을 고친 제안
  evidence: Evidence[]; followUpQuestion?: string;
  signal?: { id: string; kind: SignalKind; category: SignalCategory };   // 보류 이유를 말했으면
  recommendation?: RecommendationOut | null;   // 이번 대화에서 recommend 도구가 돌았으면 그 결과(`POST /recommendations`와 같은 모양)
  ai: AiMeta }
```
- 답은 사용자가 쓴 언어로 한다.
- `recommendation`은 코드가 낸 순위 그대로다. 상품, 가격, 순위는 화면이 이 칸에서 그린다. `reply`에는 그 숫자를 쓰지 않는다. 추천을 청하지 않은 대화에서는 `null`.
- 고친 제안은 사용자가 확인하기 전까지 추천에 쓰지 않는다. 단, `required` 기준(기피 성분)은 바로 적용한다.

### `PATCH /twin/criteria/{criterionId}`
요청 `{ value?: unknown; condition?: string | null; required?: boolean; confirmed?: boolean }` → 200 `Criterion`. 값이 바뀌면 `twins.version`이 오른다.

### `DELETE /twin/criteria/{criterionId}`
204. 실제로는 `active=false`.

### `POST /twin/confirm`
최종 페르소나 승인. 확인하지 않은 추론 기준이 남아 있으면 409와 그 목록. 성공하면 200 `Twin`(`status=CONFIRMED`).

### `GET /traces/{traceId}`
200 `{ id: string; agent: string; steps: { seq: number; type: "tool" | "model" | "guard"; name: string; inputSummary: string; outputSummary: string; ms: number; ok: boolean }[] }`. 자기 것만 볼 수 있다.

## 5. Twin Validation

### `POST /twin/validation/sessions`
요청 `{ kind: "CALIBRATION" | "HOLDOUT"; count?: number }`(기본 4).
서버는 문항마다 Twin의 예상을 먼저 만들어 저장하고, 응답에는 예상을 넣지 않는다.
```ts
// 응답 201
{ session: { id: string; kind: string; total: number; twinVersion: number };
  items: { id: string; prompt: string; options: { key: string; label: string }[] }[] }
```
`HOLDOUT`은 이 Twin이 보정용으로 본 적 없는 문항에서만 뽑는다. 남은 문항이 없으면 409.

### `POST /twin/validation/items/{itemId}/answer`
요청 `{ optionKey: string }` →
```ts
{ predictedOptionKey: string; predictedReason: string; predictedAt: string; answeredAt: string; match: boolean;
  session: { total: number; answered: number; matchCount: number } }
```
이미 답했으면 409.

### `POST /twin/validation/items/{itemId}/mismatch-reason`
불일치한 문항에서만 받는다. 요청 `{ text: string }` → 200 `{ proposedCriteria: Criterion[]; changedCriteria: {...}[]; ai: AiMeta }`.
제안은 `origin=VALIDATION, confirmed=false`로 저장된다. 사용자가 4절의 `PATCH`로 확인한다.

### `GET /twin/validation/summary`
```ts
{ calibration: Score; holdout: Score;
  byVersion: { twinVersion: number; kind: string; total: number; match: number }[];   // 처음과 보정 뒤 비교
  sessions: { id: string; kind: string; total: number; matchCount: number; completedAt?: string }[] }
```

## 6. My Routine

### `GET /routine`
200 `{ items: RoutineItem[] }`
```ts
type RoutineItem = { id: string; product?: ProductBrief; customName?: string; category: ProductCategory;
                     slot: RoutineSlot; stepOrder: number; status: RoutineStatus; note?: string };
```

### `POST /routine/items`
요청 `{ productId?: string; customName?: string; category: ProductCategory; slot: RoutineSlot; stepOrder?: number; status?: RoutineStatus }` → 201 `RoutineItem`. `productId`와 `customName` 중 하나는 있어야 한다. 등록하면 Twin에 `owned_category` 기준이 `USER_STATED`로 들어간다.

### `PATCH /routine/items/{id}`, `DELETE /routine/items/{id}`
부분 수정 200, 삭제 204.

## 7. Twin Review

### `GET /products/{productId}/reviews/matched?limit=5`
개인 추천 동의가 꺼져 있으면 Twin, 루틴, 이전 도움 표시를 사용하지 않고 후기를 정렬한다.
Twin과 조건이 비슷한 후기를 먼저 돌려준다.
```ts
{ items: MatchedReview[]; insufficient: boolean; totalCandidates: number; ai: AiMeta }
type MatchedReview = {
  reviewId: string; lang: "ko" | "en"; originalText: string; translatedText?: string;
  rating?: number; matched: { key: CriterionKey | "routine"; label: string }[];
  unmatched: { key: string; label: string }[];
  keyQuote: { text: string; verified: boolean };        // originalText 안에 그대로 있는 문장
  usedWith: { category: ProductCategory; text: string; isInMyRoutine: boolean }[];
  source: string; dataLabel: DataLabel };
```
- 후기에 적히지 않은 작성자 특성은 추측하지 않는다. `matched`와 `unmatched`는 `reviewer_attrs`와 본문에 있는 것만으로 만든다.
- 일치 조건이 2개 이상인 후기가 3건 미만이면 `insufficient=true`.
- 번역은 사용자 `locale`로 하고 `reviews.text_translated`에 저장해 다시 쓴다.

### `POST /products/{productId}/reviews/{reviewId}/helpful`
요청 `{ helpful: boolean }` → 204. 다음 매칭의 가중치에 쓴다.

## 8. Twin Test

소비자 앱에는 테스트 메뉴가 없다. 이 API는 대화(`POST /twin/chat`)의 Twin 에이전트가 도구로 쓰고, 대화의 답에서 "자세히 보기"를 누르면 결과 화면이 `GET /twin/tests/{id}`를 부른다.

### `POST /twin/tests`
```ts
// 요청
{ kind: TestKind; productId: string; withProductIds?: string[];   // 비우면 COMBINATION·ROUTINE 은 내 루틴을 쓴다
  promotionId?: string; question?: string }
// 응답 201
{ id: string; kind: TestKind; product: ProductBrief; result: TwinTestResult; ai: AiMeta }
```
`TwinTestResult`는 [03-데이터-명세서](03-데이터-명세서.md) 4-3절. 규칙:
- `avoid_ingredient`는 `fullIngredients`와 문자열로 대조한다. 걸리면 `PRODUCT_FIT`은 `LOW`, `suggestion`은 `LOOK_FOR_OTHERS`.
- `COMBO_FIT`의 근거는 `DIRECT_COMBO`(같은 두 상품), `SIMILAR_COMBO`(같은 카테고리와 제형), `OFFICIAL_INFO`, `AI_INFERENCE` 순서로 찾는다. 직접 후기가 없으면 `noDirectReview=true`이고 `level`은 `CHECK`를 넘지 못한다.
- `OVERLAP`은 세트 구성품과 루틴의 카테고리를 코드로 비교한다.
- `BENEFIT`의 금액은 코드가 계산한다.

### `GET /twin/tests?limit=10`, `GET /twin/tests/{id}`

## 9. Twin Pick

### `POST /recommendations`
개인 추천 동의가 꺼져 있으면 상품 정보와 이번 요청의 조건으로 순위를 계산한다. 저장된 Twin, 루틴, 첫 구매 이력을 읽지 않는다.
```ts
// 요청
{ category: ProductCategory; question?: string; limit?: number;
  context?: { timeOfDay?: "AM" | "PM"; season?: "summer" | "winter"; budgetUsd?: number } }   // limit 기본 5, 최대 5
// 응답 201
{ id: string; items: PickItem[]; holdSuggested: boolean; holdReason?: string; excluded: { productId: string; reason: string }[];
  context: { timeOfDay?: { value: "AM" | "PM"; source: "REQUEST" | "QUESTION" | "CATEGORY" }; season?: { value: string; source: "REQUEST" | "QUESTION" };
             budgetUsd?: { value: number; source: "REQUEST" | "QUESTION" } };
  conditional: { applied: ConditionalNote[]; skipped: ConditionalNote[]; unknown: ConditionalNote[] };   // 조건이 붙은 기준을 어떻게 다뤘는지
  contextQuestion?: { slot: "time_of_day" | "season"; text: string; options: { value: string; label: string }[] };
  ai: AiMeta }
type ConditionalNote = { criterionId: string; label: string; reason: string };
type PickItem = {
  rank: number; product: ProductBrief;
  fit: { product: FitLevel; routine: FitLevel; benefit: FitLevel };
  counts: { matched: number; conflicts: number; total: number };
  evidenceLevel: EvidenceLevel; reasons: string[]; expectedDownsides: string[];
  topReviews: MatchedReview[]; promotion?: Promotion };
```
- 추천 후보는 지금 살 수 있는 상품을 먼저 쓴다: 시연용 샘플 상품과 확인일이 있는 미국 공식 판매 옵션(`prod_us_`). 이 후보에서 다섯 개가 차면 2023년 기록 상품(`prod_kaggle_`)은 넣지 않는다. 모자랄 때만 남는 자리를 2023년 기록 상품으로 채우고, 그 상품에는 "2023년 기록"과 지금의 가격·판매 여부를 확인해야 한다는 말을 붙인다. 2023년 기록 상품은 검색, 성분 확인, 잘 맞았던 제품 고르기, 출처와 후기 통계에 쓴다.
- 조건이 붙은 기준("아침에는 가벼운 제형")은 지금의 상황과 맞을 때만 점수에 넣는다. 상황은 요청의 `context`, 질문 글의 낱말, 상품 종류의 기본값(선크림은 아침) 순서로 정한다. 상황과 다르면 넣지 않고(`skipped`), 상황을 모르면 중립으로 두고(`unknown`) `contextQuestion`으로 한 번 묻는다. 규칙은 [06](06-AI-에이전트-명세서.md) 12절.
- 질문에 적은 이번 한 번의 예산("오늘은 20달러 이하로")은 이번 추천에만 쓴다. 통화 표시가 붙은 수만 예산으로 읽는다. 가격이 확인된 상품 가운데 예산을 넘는 것은 `excluded`로 보내고, 가격을 모르는 상품은 빼지 않되 예산에 맞는다고 말하지 않는다. Twin의 기준은 바꾸지 않는다. 추천 카드의 후기는 질문 글을 검색의 질의로 써서 고른다.
- 순위는 코드가 낸다. 기준별 일치 여부에 `weight`를 곱해 더하고, 영역 가중치를 적용한다. 모델은 이유 문장만 쓴다.
- `FitLevel` 기준: 일치 비율 0.75 이상이고 충돌이 없으면 `HIGH`, 0.4 이상이면 `MEDIUM`, 그 아래는 `LOW`, 근거가 없으면 `CHECK`.
- `required` 기준에 걸린 상품은 `excluded`로 간다.
- `product`와 `routine`이 모두 `MEDIUM` 이상인 상품이 없으면 `holdSuggested=true`. 루틴 정보가 없어 `routine`이 `CHECK`인 경우에는 `product`만 본다. 루틴을 등록하지 않은 사용자에게 늘 보류를 권하지 않기 위해서다.

### `POST /recommendations/{id}/feedback`
개인 추천 동의가 꺼져 있으면 피드백에서 Twin 변경을 제안하지 않는다.
```ts
// 요청
{ productId: string; action: "APPROVE" | "REJECT" | "HOLD"; reasonText?: string }
// 응답 200
{ signal: { id: string; kind: SignalKind; category: SignalCategory; classifiedBy: ClassifiedBy };
  proposedCriteria: Criterion[]; changedCriteria: {...}[]; followUpQuestion?: string; ai: AiMeta }
```
- 화면의 "구매하러 가기"는 `APPROVE`를 보낸다. 사유가 없어도 `kind=ACCEPT` 신호를 한 행 남긴다. 응답의 `signal.category`는 `OTHER`, `classifiedBy`는 `RULE`이다. 화면은 응답을 받은 뒤 올리브영 미국 공식몰 홈을 연다.
- `reasonText`가 있으면 사유를 분류해 `signals`에 저장한다. `marketing` 동의가 꺼져 있어도 저장은 하되 집계에서 뺀다.
- 사유에서 Twin을 고칠 내용이 나오면 제안한다. 예: "크림은 집에 남았어요, 파우치가 마음에 든 거예요" → `benefit_pref`를 "세트 선호"에서 "특정 굿즈 선호"로 고치는 제안과 `owned_category=MOISTURIZER`.

## 10. 실험 선택지

### `GET /offers`
`experiment` 동의가 켜져 있고 대상 조건에 맞는 실험만 나온다.
```ts
{ items: Offer[] }
type Offer = { exposureId: string; experimentId: string; title: string; description: string;
               product: ProductBrief; promotion: Promotion; outcome: ExposureOutcome;
               twinCheck: { ok: boolean; conflicts: { criterionId: string; label: string }[] };
               sampleOptions?: (ProductBrief & { twinOk: boolean; twinNote?: string })[] };
```
목록을 열 때 현재 Twin의 필수 기피 성분을 다시 확인한다. 해당 성분을 포함하는 샘플은 `twinOk=false`로 표시한다. 본상품이 필수 기준에 걸리거나 모든 샘플이 걸리면 노출을 `SUPPRESSED`로 기록하고 목록에서 뺀다.

### `POST /offers/{exposureId}/respond`
요청 `{ outcome: "CHOSEN" | "HELD" | "DISMISSED"; sampleProductId?: string; reasonText?: string }` → 200 `{ exposure: Offer; signal?: {...} }`.
`HELD`에 `reasonText`가 있으면 사유를 분류해 `signals`에 `source=OFFER_RESPONSE`로 저장한다.
응답 직전에도 본상품과 선택한 샘플의 필수 기준을 확인한다. 이전에 열어 둔 화면에서 현재 기준에 맞지 않는 상품을 선택하면 409를 반환한다.

## 11. 점검용 공개 API

`DEMO_PUBLIC_ENABLED=true`일 때만 열린다. 인증이 없고, 데모 사용자(소비자 A)의 자료로 같은 서비스 함수를 부른다. `hackathon/scenarios.yaml`에 적는 용도다.
공개 소비자 API는 소비자 A의 초기 설정을 담은 점검 전용 프로필을 사용한다. 공개 관리자 인사이트와 트렌드는 시드 집단만 센다. 공개 인사이트의 인용문과 공개 경쟁사 조건표는 배포한 시드 파일에서 가져온다.

| 메서드와 경로 | 하는 일 | 응답의 주요 키 |
| --- | --- | --- |
| `GET /demo/products` | 상품 목록 | `items` |
| `GET /demo/twin` | 소비자 A의 Twin | `criteria`, `status` |
| `GET /demo/reviews/matched?productId=` | 맞춤 후기 | `items`, `insufficient` |
| `POST /demo/twin-tests` | 조합 평가. 본문 `{ productId, withProductIds? }` | `result`, `ai` |
| `POST /demo/recommendations` | 추천. 본문 `{ category }` | `items`, `holdSuggested` |
| `POST /demo/signals/classify` | 사유 분류만(저장하지 않음). 본문 `{ text }` | `category`, `confidence`, `competitorName`, `compareBasis`, `ai` |
| `GET /demo/admin/insights` | 선크림 첫 구매자 집계 | `denominator`, `byCategory` |
| `GET /demo/admin/competitor-offers` | 경쟁사 조건표 | `items` |
| `POST /demo/admin/missions/plan` | 목표에서 계획만 생성(저장하지 않음). 본문 `{ goalText }` | `plan`, `ai` |
