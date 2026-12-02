# Trend Twin (team22)

미국 온라인몰에서 K-뷰티를 사는 소비자에게는 나와 조건이 비슷한 사람의 후기와 제품 조합 평가를 보여 주고, CMO에게는 소비자가 남긴 구매 보류 이유와 현지 경쟁사 조건을 모아 먼저 실험할 전략을 정하게 하는 서비스다.

- 개발 문서: [docs/README.md](docs/README.md)
- 코딩 에이전트 규칙: [AGENTS.md](AGENTS.md)
- 배포 환경과 금지 사항: [TEAM_GUIDE.md](TEAM_GUIDE.md)

## 배포 (psh-22 해커톤 스타터)

`main` 브랜치에 push 하면 GitHub Actions 가 이미지를 빌드해 ECR(`psh-22`)에 올리고 `k8s/deployment.yaml` 의 이미지 태그를 커밋한다.
클러스터 안의 Argo CD 가 이 레포의 `k8s/` 를 네임스페이스 `psh-22` 에 1~2분 안에 반영한다. 서비스 주소: https://hack2026-team22.pre-skala.com (판교캠퍼스에서만)

AWS 키·kubeconfig·GitHub Secret 은 필요 없다 (ECR push 는 GitHub OIDC). 팀 안내문 참고.

## CMO 화면의 신제품 설문

소비자가 설정에서 해당 브랜드의 신제품 조사에 동의하고 Twin 프로필을 확정하면 CMO가 신제품 기획안을 평가할 수 있다. CMO 화면의 **AI 사전테스트 → 제품 정보 입력 → 설문 대상 확인 → Twin 설문 결과**에서 Twin별 구매·망설임 이유, 판단 보류와 보완점을 확인한다. 각 응답에는 AI 모델 또는 프로필 규칙 중 실제로 사용한 방식이 표시된다. 제품군의 보유 후기 통계와 패널 응답으로 종합 점수를 계산한다.

화면은 통합 앱(`main:app`, 기본 8080)의 `/api/v1/admin/launch-tests`를 사용한다. 원안의 `survey`와 수정안의 `revisedSurvey`는 평가 당시의 결과로 저장된다. 예전 기록은 저장된 항목만 표시하며 새 설문을 실행하면 Twin별 응답을 볼 수 있다. [화면 API 명세](docs/05-API-명세서-ADMIN.md#신제품-설문-응답)

## 독립 CMO 신제품 제안 API 로컬 실행

통합 앱(`main:app`, 기본 8080)과 CMO 신제품 제안 API(`cmo_main:app`, 로컬 8081)는 각각 실행한다. 아래 로그인·대시보드·평가 경로는 8081 서버 기준이다.

Python 3.12에서 아래 명령을 `team22` 디렉터리 기준으로 실행한다. 계정 발급 명령이 비밀번호를 대화형으로 받는다. 기본 계정 파일은 사용자 홈의 `.ditto-cmo/accounts.json`이다. 개발 서버의 Swagger UI는 [localhost:8081/docs](http://localhost:8081/docs)에서 연다.

로컬에서 OpenAI를 쓰려면 `team22` 폴더와 나란히 둔 `.ditto-cmo/.env` 파일의 `OPENAI_API_KEY=` 뒤에 키를 입력한다. 서버는 시작할 때 이 파일을 읽으며, 이미 설정된 프로세스 환경변수가 우선한다. 파일을 고친 후 서버를 재시작한다.

```powershell
python -m pip install -r requirements-dev.txt
python app/cmo_auth.py --email cmo@example.test --brand brand-demo --market KR
$env:CMO_DEMO_DATA = '1'
$env:CMO_FRONTEND_ORIGINS = 'http://localhost:5173'
python -m uvicorn cmo_main:app --app-dir app --host 127.0.0.1 --port 8081
```

**프론트 연동 순서**

1. `POST /api/v1/auth/login`에 발급받은 `email`과 `password`를 보낸다. 응답 최상위 `accessToken`을 이후 요청의 `Authorization: Bearer <token>`에 넣는다. 관리자의 소속 브랜드가 조회 범위를 결정한다.
2. `GET /api/v1/admin/dashboard?from=YYYY-MM-DD&to=YYYY-MM-DD`로 대시보드를 연다. 시연 데이터는 어제까지의 한국 시장 선케어 판매·후기 60일을 제공한다. 실제 원천의 미연동과 실측 0은 각각 상태와 수치로 구분한다.
3. `POST /api/v1/admin/proposals`에 `{"ideaText":"한국 직장인을 위한 2만 원의 가벼운 워터 젤 선크림"}`을 보낸다. 응답의 `data.brief`와 `clarifyingQuestions`를 편집 화면에 표시한 뒤 `PUT /api/v1/admin/proposals/{proposalId}/brief`로 `expectedVersion`, `confirm: true`, 편집한 `brief` 전체를 보낸다. 가격은 `{"amount":20000,"currency":"KRW"}`, 가격대는 `{"minAmount":15000,"maxAmount":22000,"currency":"KRW"}`, 미정이면 `null`이다.
4. `POST /api/v1/admin/proposals/{proposalId}/evaluations`에 확정한 `proposalVersion`을 보낸다. 두 POST(제안 생성·평가 접수)에 각각 새 `Idempotency-Key`를 붙이며 HTTP 재시도는 같은 키를 사용한다. 202 응답의 `data.pollUrl`을 조회해 `completed`, `insufficient_data`, `failed` 중 하나가 되면 폴링을 끝낸다.
5. 보고서의 `panel.metric`은 가격이 정해지면 구매 의향(`purchase_intent`), 가격이 미정이면 콘셉트 선호도(`concept_preference`)다. `explanations`와 `improvements`의 `evidenceIds`는 같은 응답의 `evidence`에 연결된다. 총점이 `null`이면 `insufficiencyReasons`를 표시한다.
6. 수정안을 저장·확정한 뒤 새 키로 평가를 접수하면서 `baselineEvaluationId`에 이전 평가 ID를 넣으면 `comparison`에 같은 응답자들의 점수와 우려 건수 변화가 담긴다. 점수 정책 버전, 시장·제품군·타깃·가격이 달라졌거나 패널의 참여 동의가 철회되면 409를 반환한다. 이때 기준 평가 ID를 생략하면 현재 조건으로 새 평가를 시작한다.

**데이터와 실행 모드**

| 설정 | 용도 |
| --- | --- |
| `CMO_DATA_FILE` | 원천 시스템이 제공하는 UTF-8 JSON 스냅샷 경로. 최상위 `sales`는 브랜드별 주문·조정, `trends`는 시장별 고유 후기와 특징 태그, `panel`은 동의·소속 범위와 취향이 확인된 에이전트다. 공급자는 파일을 완성한 뒤 원자적으로 교체한다. [입력 모델](app/cmo_inputs.py) |
| `CMO_DEMO_DATA=1` | `CMO_DATA_FILE`이 없을 때 `brand-demo`에 한해 합성 데이터를 사용한다. 둘 다 없으면 데이터 부족을 반환한다. |
| `CMO_LLM_MODEL` · `OPENAI_API_KEY` | 키만 입력하면 신제품 초안과 에이전트별 설문에 `gpt-4.1-mini`를 사용한다. 팀에서 지정한 모델이 있으면 `CMO_LLM_MODEL`에 적는다. 둘 다 미설정이거나 `CMO_LLM_MODEL=`을 명시하면 로컬 규칙을 사용한다. 점수 계산과 근거 집계는 두 모드 모두 서버에서 수행한다. |
| `DATABASE_URL` · `CMO_DB_PATH` | 운영 PostgreSQL 접속 또는 로컬 SQLite 파일 지정. 파일 경로가 우선이며 둘 다 없으면 사용자 홈의 `.ditto/cmo.sqlite3`를 쓴다. 서버는 제안, 버전, 접수 영수증, 평가 작업을 보관하며 재시작 후 미완료 작업을 인계한다. |
| `CMO_ACCOUNTS_FILE` · `CMO_SESSION_SECRET` | 관리자 계정 파일과 선택적 서명 키. 여러 인스턴스는 같은 보호된 계정 파일·키를 사용한다. 계정 파일에는 비밀번호 해시와 서명 키가 있으므로 배포 시 Secret으로 마운트한다. |
| `CMO_FRONTEND_ORIGINS` | 브라우저에서 API에 접속할 프론트 주소를 쉼표로 구분해 지정한다. |

설문은 고정 의향 문항, 판단 이유, 바꾸거나 확인할 조건의 세 문항을 사용한다. 유효 응답 5개 이상과 계산 가능한 트렌드가 있으면 `패널 점수 × 0.7 + 트렌드 언급 비중 × 0.3`으로 평가한다. [프론트 연동용 OpenAPI](docs/CMO%20백엔드%20API%20명세서.json) · [기능 및 점수 산식](docs/CMO%20백엔드%20기능명세서.md)

테스트는 `python -m pytest -q tests`로 실행한다.
