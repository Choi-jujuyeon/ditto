"""CMO HTTP endpoints and durable evaluation worker."""

import json
import logging
import threading
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Path as PathParam, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, field_validator

import cmo_auth
import cmo_evaluation
import cmo_inputs
import cmo_llm
from cmo_brief import Brief, InputModel, make_draft, missing_info
from cmo_store import StoreError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False, scheme_name="bearerAuth")


class Credentials(InputModel):
    email: str = Field(min_length=3, max_length=320)
    # Passwords are compared exactly, including surrounding whitespace.
    password: Annotated[str, Field(min_length=1, max_length=256)]
    model_config = {"str_strip_whitespace": False}


class Session(InputModel):
    accessToken: str
    tokenType: Literal["Bearer"]
    role: Literal["ADMIN"]
    expiresAt: str


class Idea(InputModel):
    ideaText: str = Field(min_length=1, max_length=4000)
    model_config = {"str_strip_whitespace": False}

    @field_validator("ideaText")
    @classmethod
    def meaningful(cls, value):
        if not value.strip():
            raise ValueError("아이디어를 입력해 주세요.")
        return value


class EditBrief(InputModel):
    expectedVersion: int = Field(ge=1)
    confirm: bool
    brief: Brief


class StartEvaluation(InputModel):
    proposalVersion: int = Field(ge=1)
    baselineEvaluationId: str | None = Field(default=None, min_length=1, max_length=96)


def current_brand(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    return cmo_auth.authenticate(credentials.credentials if credentials else None)


Brand = Annotated[cmo_auth.Brand, Depends(current_brand)]
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128, pattern=r"^\S+$")]
ResourceId = Annotated[str, PathParam(min_length=1, max_length=96)]


def _snapshot(brand_id, brief, timestamp, baseline_inputs):
    if baseline_inputs is not None:
        if not cmo_inputs.baseline_panel_allowed(brand_id, brief, baseline_inputs, timestamp):
            raise StoreError(409, "BASELINE_INCOMPATIBLE",
                             "기존 패널의 참여 범위가 달라졌습니다. 새 패널로 평가해 주세요.")
        inputs = baseline_inputs
    else:
        inputs = cmo_inputs.evaluation_inputs(brand_id, brief, timestamp)
        inputs["model"] = cmo_llm.configured_model()
    public = {"policyVersion": cmo_evaluation.POLICY_VERSION,
              "surveyTemplateVersion": cmo_evaluation.SURVEY_TEMPLATE_VERSION,
              "trendWindow": inputs["trend"]["window"], "asOf": inputs["asOf"],
              "trendSnapshotId": inputs["trendSnapshotId"], "panelSnapshotId": inputs["panelSnapshotId"],
              "sourceMode": inputs["sourceMode"], "agentMode": "model" if inputs.get("model") else "profile_rules"}
    return public, inputs


class EvaluationWorker:
    def __init__(self, store):
        self.store = store
        self.stopping = threading.Event()
        self.wake = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True, name="ditto-cmo-evaluations")

    def start(self):
        self.thread.start()

    def stop(self):
        self.stopping.set()
        self.wake.set()
        self.thread.join(timeout=3)

    def _loop(self):
        while not self.stopping.is_set():
            try:
                job = self.store.claim_job(lease_seconds=480)
                if job:
                    self._run(job)
                    continue
            except Exception:
                logger.exception("CMO 평가 작업 저장소를 확인하지 못했습니다.")
            self.wake.wait(2)
            self.wake.clear()

    def _run(self, job):
        report = job["report"]
        private = None
        try:
            snapshot = report["snapshots"]
            if snapshot.get("policyVersion") != cmo_evaluation.POLICY_VERSION:
                report.update(status="failed", failure={
                    "code": "SCORING_POLICY_CHANGED", "retryable": True,
                    "message": "접수 후 점수 산식이 변경됐습니다. 새 키로 평가를 다시 접수해 주세요."})
            else:
                result, private = cmo_evaluation.evaluate(snapshot["brief"], job["inputs"],
                    finished_at=datetime.now(timezone.utc).isoformat(), baseline=job["baseline"])
                report.update(result)
        except cmo_llm.InvalidProviderResponse:
            report.update(status="failed", failure={
                "code": "AGENT_RESPONSE_INVALID", "retryable": True,
                "message": "AI 응답을 받았지만 설문 형식을 확인할 수 없습니다. 평가를 다시 접수해 주세요."})
        except Exception as exc:
            provider_failure = isinstance(exc, cmo_llm.ProviderError)
            if not provider_failure:
                logger.exception("CMO 평가 집계 실패 (%s)", job["evaluationId"])
            report["status"] = "failed"
            report["failure"] = {
                "code": "AGENT_PROVIDER_TIMEOUT" if provider_failure else "EVALUATION_INTERNAL_ERROR",
                "message": "에이전트 응답을 받지 못했습니다." if provider_failure else "평가 처리 중 오류가 발생했습니다.",
                "retryable": True}
        report["finishedAt"] = datetime.now(timezone.utc).isoformat()
        self.store.finish_job(job["evaluationId"], job["leaseToken"], report, private)


@router.post("/auth/login", tags=["인증"], response_model=Session)
def login(body: Credentials):
    return cmo_auth.login(body.email, body.password)


@router.get("/admin/dashboard")
def dashboard(request: Request, brand: Brand, start: Annotated[date, Query(alias="from")],
              end: Annotated[date, Query(alias="to")], market: Annotated[str | None, Query(pattern=r"^[A-Z]{2}$")] = None,
              category: Annotated[str | None, Query(min_length=1, max_length=80)] = None):
    if start > end:
        raise StoreError(422, "INVALID_INPUT", "시작일은 종료일보다 늦을 수 없습니다.")
    recent = request.app.state.store.list_proposals(brand.id, limit=5)["items"]
    return {"data": cmo_inputs.dashboard(brand.id, start, end, market or brand.market, category, recent)}


@router.post("/admin/proposals", status_code=201)
def create_proposal(request: Request, response: Response, brand: Brand, key: Key, body: Idea):
    data = request.app.state.store.create_proposal(brand.id, key, body.model_dump(), make_draft)
    response.headers["Location"] = "/api/v1/admin/proposals/" + data["proposalId"]
    return {"data": data}


@router.get("/admin/proposals")
def list_proposals(request: Request, brand: Brand, status: Literal["draft", "confirmed"] | None = None,
                   limit: Annotated[int, Query(ge=1, le=100)] = 20,
                   cursor: Annotated[str | None, Query(min_length=1, max_length=500)] = None):
    return {"data": request.app.state.store.list_proposals(brand.id, status, limit, cursor)}


@router.get("/admin/proposals/{proposalId}")
def get_proposal(request: Request, brand: Brand, proposalId: ResourceId):
    return {"data": request.app.state.store.get_proposal(brand.id, proposalId)}


@router.put("/admin/proposals/{proposalId}/brief")
def update_brief(request: Request, brand: Brand, proposalId: ResourceId, body: EditBrief):
    brief = body.brief.model_dump()
    missing, questions = missing_info(brief)
    if body.confirm and missing:
        raise StoreError(422, "INVALID_INPUT", "확정에 필요한 항목: " + ", ".join(missing))
    data = request.app.state.store.update_brief(brand.id, proposalId, body.expectedVersion,
                                                body.confirm, brief, missing, questions)
    return {"data": data}


@router.post("/admin/proposals/{proposalId}/evaluations", status_code=202)
def start_evaluation(request: Request, response: Response, brand: Brand, proposalId: ResourceId,
                     key: Key, body: StartEvaluation):
    def capture(brief, at, previous):
        return _snapshot(brand.id, brief, at, previous)

    data = request.app.state.store.start_evaluation(brand.id, proposalId, key,
                                                    body.model_dump(exclude_unset=True), capture)
    response.headers["Location"] = data["pollUrl"]
    request.app.state.worker.wake.set()
    return {"data": data}


@router.get("/admin/proposals/{proposalId}/evaluations/{evaluationId}")
def get_evaluation(request: Request, brand: Brand, proposalId: ResourceId, evaluationId: ResourceId):
    return {"data": request.app.state.store.get_evaluation(brand.id, proposalId, evaluationId)}


def configure(app):
    app.include_router(router)

    def error(status, code, message, retryable=False):
        return JSONResponse({"error": {"code": code, "message": message, "retryable": retryable}},
                            status_code=status, headers={"WWW-Authenticate": "Bearer"} if status == 401 else None)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        fields = ", ".join(dict.fromkeys(".".join(str(p) for p in e["loc"]) for e in exc.errors()))
        return error(422, "INVALID_INPUT", "입력 항목을 확인해 주세요. " + fields[:450])

    @app.exception_handler(StoreError)
    async def store_error(request, exc):
        return error(exc.status, exc.code, exc.message, exc.retryable)

    @app.exception_handler(cmo_auth.AuthError)
    async def auth_error(request, exc):
        return error(exc.status, exc.code, exc.message, exc.status == 503)

    @app.exception_handler(cmo_llm.ProviderError)
    @app.exception_handler(cmo_inputs.SourceError)
    async def dependency_error(request, exc):
        return error(503, "DEPENDENCY_UNAVAILABLE", "평가 원천 또는 AI 공급자에 연결할 수 없습니다.", True)

    # Serve the reviewed response schemas, examples and error contracts in Swagger UI.
    generated = app.openapi
    def openapi():
        if app.openapi_schema:
            return app.openapi_schema
        base = generated()
        directory = Path(__file__).resolve().parent
        contract_path = directory / "cmo.openapi.json"
        if not contract_path.exists():
            contract_path = directory.parent / "docs" / "CMO 백엔드 API 명세서.json"
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        for group, components in contract["components"].items():
            base["components"].setdefault(group, {}).update(components)
        for path, methods in contract["paths"].items():
            for operation in methods.values():
                operation["security"] = contract["security"]
            base["paths"]["/api/v1" + path] = methods
        base["tags"] = contract["tags"]
        return base
    app.openapi = openapi
