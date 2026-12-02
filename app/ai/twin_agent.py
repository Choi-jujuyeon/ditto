"""Twin 에이전트. 기준: docs/06 5절, docs/04 4절 `POST /twin/chat`.

모델이 도구를 골라 부르는 반복 구조다(Chat Completions 함수 호출, ai/client.call_with_tools).
- 도구 호출은 모두 합쳐 최대 6번(MAX_TOOL_CALLS). 넘으면 그때까지의 결과로 답한다.
- 마지막 답은 구조로 받는다: { reply, followUpQuestion?, evidenceReviewIds[] } (ai/tasks/twin_chat.py).
  도구 요청에 이 구조를 함께 넘기고(call_with_tools(final_schema=...)), 도구 없이 낸 글이 구조에 맞으면 그 글을 쓴다.
  맞지 않을 때만 call_structured 로 한 번 더 부른다. 어느 쪽이든 같은 검증 장치(guard_output)를 거친다.
- 부른 도구와 결과 요약은 agent_traces 에 남기고(원문 없이 건수와 열거형만) traceId 를 응답에 넣는다.
- LLM_MODE=mock 이거나 모델을 쓸 수 없으면 정해진 순서로 도구를 부르고 고정 문장 틀(규칙 `twin_chat`)로 답한다:
  get_twin → get_routine → (상품 맥락이 있으면) get_product → find_reviews → check_label
  → (사용자 말에서 기준을 고칠 내용이 낱말 규칙으로 나오면) propose_criterion.
  모델 경로가 도중에 실패해도 그때까지 부른 도구의 결과로 규칙 답을 만든다.
- 도구는 코드 값만 돌려준다. 금액은 calc_offer 값, 후기는 find_reviews 결과만. 모델이 쓴 문장은 ai.guards 로 거른다.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from openai import pydantic_function_tool
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.consents import allows_personalization

from ai import client as ai_client
from ai.client import ModelUnavailable, call_structured, call_with_tools, model_ready, record_agent_call, run_task
from ai.fallback import get_rule
from ai.guards import find_avoided_ingredients, quote_in_source, wrap_data
from ai.tasks import detect_lang, load_prompt
from ai.tasks.extract_criteria import ExtractCriteriaInput, ExtractCriteriaOutput
from ai.tasks.twin_chat import TwinChatInput, TwinChatOutput, guard_output
from ai.trace import Trace
from core.errors import ApiError
from core.language import copy_text, request_language
from core.ids import new_id
from db.models import Competitor, CompetitorOffer, Conversation, Message, Product, Promotion, User
from schemas.chat import ChatRequest, ChatResponse, ChatSignal
from schemas.common import AiMeta
from schemas.reco import Evidence, RecommendationOut, RecommendationRequest
from schemas.twin import Criterion, CriterionChange
from services import pricing
from services import products as products_service
from services import recommend as recommend_service
from services.products import catalog_product
from services.catalog_sources import possible_ingredients, unresolved_label
from services import twin as twin_service
from services import conditions
from services.fit import active_promotion, combo_result, owned_categories, routine_partners
from services.reviews import ReviewEvidence, find_evidence
from services.routine import routine_rows
from services.signals import record_signal

AGENT = "twin_agent"
TASK = "twin_chat"
MAX_TOOL_CALLS = 6
HISTORY_LIMIT = 6
MOCK_ORDER = ("get_twin", "get_routine", "get_product", "find_reviews", "check_label")


def ro(word: str) -> str:
    """받침에 맞춰 으로/로를 붙인다(ㄹ 받침은 로)."""
    last = word.rstrip(" )")[-1:]
    final = (ord(last) - 0xAC00) % 28 if "가" <= last <= "힣" else 0
    return f"{word}{'으로' if final not in (0, 8) else '로'}"


# ---------------------------------------------------------------- 도구 인자 (함수 호출 스키마)


class GetTwinArgs(BaseModel):
    """현재 Twin 기준 목록"""


class GetRoutineArgs(BaseModel):
    """지금 쓰는 제품(루틴)"""


class ProductArgs(BaseModel):
    """상품 정보와 진행 중인 프로모션"""

    product_id: str


class FindReviewsArgs(BaseModel):
    """상품과 사용 상황에 맞는 후기 찾기"""

    product_id: str
    situation: str | None


class CheckLabelArgs(BaseModel):
    """기피 성분이 라벨(전성분)에 있는지 대조"""

    product_id: str


class CalcOfferArgs(BaseModel):
    """가격, 할인, 무료 배송 최소 구매액까지 남은 금액"""

    product_id: str
    promotion_id: str | None


class CompareRetailersArgs(BaseModel):
    """경쟁 유통 조건표에서 같은 종류의 조건 읽기"""

    offer_type: Literal["NEW_CUSTOMER", "GIFT", "SHIPPING", "PRODUCT_PRICE"] | None


class ProposeCriterionArgs(BaseModel):
    """사용자 말에서 기준을 새로 제안하거나 고치는 제안(확인 전 상태로 저장). text 는 사용자 문장의 일부"""

    text: str


class RecordSignalArgs(BaseModel):
    """보류나 반려 사유 기록. text 는 사용자 문장의 일부"""

    kind: Literal["HOLD", "REJECT"]
    text: str


class FindProductsArgs(BaseModel):
    """상품 이름이나 브랜드로 카탈로그에서 찾기(5개까지). 사용자가 상품 이름을 말하면 먼저 부른다"""

    query: str


class RecommendArgs(BaseModel):
    """상품 종류를 말하며 골라 달라고 할 때 내 Twin 기준으로 코드가 순위를 낸다. question 은 사용자 문장 그대로"""

    category: Literal["SUNSCREEN", "MOISTURIZER", "TREATMENT", "EYE_CARE", "MASK", "SERUM", "TONER", "CLEANSER"]
    question: str


TOOL_ARGS: dict[str, type[BaseModel]] = {
    "get_twin": GetTwinArgs, "get_routine": GetRoutineArgs, "get_product": ProductArgs,
    "find_reviews": FindReviewsArgs, "check_label": CheckLabelArgs, "calc_offer": CalcOfferArgs,
    "compare_retailers": CompareRetailersArgs, "propose_criterion": ProposeCriterionArgs,
    "record_signal": RecordSignalArgs, "find_products": FindProductsArgs, "recommend": RecommendArgs,
}


def tool_specs() -> list[dict[str, Any]]:
    return [pydantic_function_tool(model, name=name) for name, model in TOOL_ARGS.items()]


# ---------------------------------------------------------------- 실행 상태


@dataclass
class AgentState:
    db: Session
    user: User
    message: str
    lang: str
    product_id: str | None
    promotion_id: str | None
    trace: Trace
    tool_names: list[str] = field(default_factory=list)
    criteria: list = field(default_factory=list)
    routine: list = field(default_factory=list)
    product: Product | None = None
    reviews: list[ReviewEvidence] = field(default_factory=list)
    partner_names: list[str] = field(default_factory=list)
    direct_partner_names: list[str] = field(default_factory=list)
    label_checked: bool = False
    avoided: list[str] = field(default_factory=list)
    offer_text: str | None = None
    proposed: list[Criterion] = field(default_factory=list)
    changed: list[CriterionChange] = field(default_factory=list)
    signal: ChatSignal | None = None
    metas: list[AiMeta] = field(default_factory=list)
    recommendation: RecommendationOut | None = None


def _product(state: AgentState, product_id: str | None) -> Product | None:
    pid = product_id or state.product_id
    product = catalog_product(state.db, pid) if pid else None
    if product is not None:
        state.product = product
    return product


def _in_message(state: AgentState, text: str) -> str:
    """도구 인자의 사용자 문장 조각. 원문에 없으면 사용자 문장 전체를 쓴다(인용문 대조)."""
    text = (text or "").strip()
    return text if text and quote_in_source(text, state.message) else state.message


# ---------------------------------------------------------------- 도구 (코드 값만 돌려준다)


def t_get_twin(state: AgentState, _: GetTwinArgs) -> tuple[dict, str]:
    twin = twin_service.get_twin_row(state.db, state.user)
    rows = twin_service.active_criteria(state.db, twin) if twin else []
    state.criteria = twin_service.criteria_in_use(rows)
    items = [{"id": c.id, "key": c.key, "label": twin_service.value_label(c.key, c.value), "condition": c.condition,
              "required": bool(c.required), "confirmed": bool(c.confirmed), "origin": c.origin} for c in rows]
    return {"status": twin.status if twin else None, "criteria": items}, f"기준 {len(items)}건"


def t_get_routine(state: AgentState, _: GetRoutineArgs) -> tuple[dict, str]:
    state.routine = routine_rows(state.db, state.user.id)
    items = []
    for r in state.routine:
        product = state.db.get(Product, r.product_id) if r.product_id else None
        items.append({"category": r.category, "name": (product.name if product else None) or r.custom_name,
                      "productId": r.product_id, "slot": r.slot, "status": r.status})
    return {"items": items}, f"루틴 {len(items)}건"


def t_get_product(state: AgentState, args: ProductArgs) -> tuple[dict, str]:
    p = _product(state, args.product_id)
    if p is None:
        return {"error": "NOT_FOUND"}, "상품 없음"
    promos = state.db.scalars(select(Promotion).where(Promotion.product_id == p.id, Promotion.active.is_(True),
                                                      Promotion.experiment_id.is_(None)).order_by(Promotion.id))
    return {
        "id": p.id, "name": p.name, "brand": p.brand, "category": p.category, "texture": p.texture,
        "finish": p.finish, "scent": p.scent, "keyIngredients": list(p.key_ingredients or []),
        "usageNote": p.usage_note, "dataLabel": p.data_label,
        "promotions": [{"id": x.id, "type": x.type, "label": x.label} for x in promos],
    }, "상품 1건"


def _ensure_twin_and_routine(state: AgentState) -> None:
    if not state.criteria:
        state.criteria = twin_service.criteria_for_user(state.db, state.user)
    if not state.routine:
        state.routine = routine_rows(state.db, state.user.id)


def t_find_reviews(state: AgentState, args: FindReviewsArgs) -> tuple[dict, str]:
    p = _product(state, args.product_id)
    if p is None:
        return {"error": "NOT_FOUND"}, "상품 없음"
    _ensure_twin_and_routine(state)
    partners = [x for x in routine_partners(state.db, state.routine) if x.category != p.category]
    situation = _in_message(state, args.situation) if args.situation else state.message
    state.reviews = find_evidence(state.db, p.id, criteria=state.criteria, partners=partners, limit=5,
                                  question=situation)
    state.partner_names = [x.name for x in partners]
    state.direct_partner_names = [x.partner.name for x in (combo_result(state.db, p, x) for x in partners)
                                  if x.level == "DIRECT_COMBO"]
    reviews = [{"reviewId": e.review.id, "level": e.level, "matched": [label for _, label in e.matched],
                "rating": e.review.rating, "quote": e.quote} for e in state.reviews]
    out = {"reviews": reviews, "partners": state.partner_names, "partnersWithDirectReview": state.direct_partner_names,
           "noDirectReviewWith": [n for n in state.partner_names if n not in state.direct_partner_names]}
    return out, f"후기 {len(reviews)}건, 직접 조합 {len(state.direct_partner_names)}건"


def t_check_label(state: AgentState, args: CheckLabelArgs) -> tuple[dict, str]:
    p = _product(state, args.product_id)
    if p is None:
        return {"error": "NOT_FOUND"}, "상품 없음"
    _ensure_twin_and_routine(state)
    # 조건이 붙은 기피 성분은 질문 글에서 읽은 상황과 맞을 때만 대조한다(docs/06 12절). 조건 없는 기준은 그대로
    use = conditions.build_context(p.category, question=state.message,
                                   first_time_categories=state.user.first_time_categories)
    owned = owned_categories(state.criteria, state.routine)
    avoid, skipped = [], []
    for c in state.criteria:
        if c.key != "avoid_ingredient":
            continue
        if c.condition and conditions.evaluate(c.condition, use, kinds={p.category}, owned=owned)[0] == conditions.SKIPPED:
            skipped.append(str(c.value))
            continue
        avoid.append(str(c.value))
    found = find_avoided_ingredients(avoid, p.full_ingredients or "")
    state.label_checked = True
    state.avoided = [twin_service.ingredient_word(a) for a in found]
    may_contain = find_avoided_ingredients(avoid, possible_ingredients(p.id))
    out = {"checked": [twin_service.ingredient_word(a) for a in avoid], "found": state.avoided,
           "mayContain": [twin_service.ingredient_word(a) for a in may_contain],
           "requiresLabelCheck": unresolved_label(p.id)}
    if skipped:
        out["skippedByCondition"] = [twin_service.ingredient_word(a) for a in skipped]
    return out, f"기피 성분 {len(found)}건"


def t_calc_offer(state: AgentState, args: CalcOfferArgs) -> tuple[dict, str]:
    p = _product(state, args.product_id)
    if p is None:
        return {"error": "NOT_FOUND"}, "상품 없음"
    if p.id.startswith("prod_kaggle_"):
        state.offer_text = copy_text("2023년 자료라서 현재 결제 가격과 혜택은 확인이 필요해요.", "This listing is from 2023. Check the retailer for the current price and offers.")
        return {"priceAsOf": "2023-03", "currentPriceKnown": False}, "과거 자료"
    promo = None
    pid = args.promotion_id or state.promotion_id
    if pid:
        promo = state.db.get(Promotion, pid)
        if promo is not None and (promo.product_id != p.id or promo.experiment_id is not None):
            promo = None
    if promo is None:
        promo = active_promotion(state.db, p.id)
    calc = pricing.calc_offer(p, promo)
    text = pricing.describe_offer(calc)
    own = state.db.scalar(select(CompetitorOffer).join(Competitor, Competitor.id == CompetitorOffer.competitor_id)
                          .where(Competitor.is_own.is_(True), CompetitorOffer.offer_type == "SHIPPING",
                                 CompetitorOffer.status == "ACTIVE"))
    remaining = None
    if own is not None and own.free_shipping_threshold_usd is not None:
        remaining = max(pricing.money(own.free_shipping_threshold_usd) - calc.final_price, pricing.money(0))
        text += copy_text(f" 무료 배송까지 {pricing.fmt(remaining)} 남아요.", f" Add {pricing.fmt(remaining)} to qualify for free shipping.") if remaining > 0 else copy_text(" 무료 배송 조건을 채워요.", " This order qualifies for free shipping.")
    state.offer_text = text
    return {"listPriceUsd": float(calc.list_price), "finalPriceUsd": float(calc.final_price), "units": calc.units,
            "savingUsd": float(calc.saving), "giftText": calc.gift_text, "promotionType": calc.promotion_type,
            "freeShippingRemainingUsd": float(remaining) if remaining is not None else None}, "계산 1건"


def t_compare_retailers(state: AgentState, args: CompareRetailersArgs) -> tuple[dict, str]:
    stmt = (select(CompetitorOffer, Competitor).join(Competitor, Competitor.id == CompetitorOffer.competitor_id)
            .where(CompetitorOffer.status == "ACTIVE").order_by(Competitor.id, CompetitorOffer.id))
    if args.offer_type:
        stmt = stmt.where(CompetitorOffer.offer_type == args.offer_type)
    items = []
    for offer, comp in state.db.execute(stmt).all():
        num = lambda v: float(v) if v is not None else None  # noqa: E731
        items.append({"retailer": comp.name, "isOwn": bool(comp.is_own), "offerType": offer.offer_type,
                      "benefitText": offer.benefit_text, "discountUsd": num(offer.discount_usd),
                      "minOrderUsd": num(offer.min_order_usd),
                      "freeShippingThresholdUsd": num(offer.free_shipping_threshold_usd),
                      "conditionText": offer.condition_text, "dataLabel": offer.data_label,
                      "needsCheck": offer.data_label != "REAL"})  # 확인하지 않은 값은 비어 있고 "확인 필요"
    return {"offers": items}, f"조건 {len(items)}건"


def t_propose_criterion(state: AgentState, args: ProposeCriterionArgs) -> tuple[dict, str]:
    twin = twin_service.get_twin_row(state.db, state.user)
    if twin is None:
        return {"error": "NO_TWIN"}, "Twin 없음"
    text = _in_message(state, args.text)
    out, meta = run_task(
        "extract_criteria",
        ExtractCriteriaInput(text=text, lang=detect_lang(text), context="CHAT",
                             existing=twin_service.existing_for_extraction(twin_service.active_criteria(state.db, twin)),
                             product_category=state.product.category if state.product else None),
        ExtractCriteriaOutput,
        trace=state.trace,
    )
    state.metas.append(meta)
    proposed, changed = twin_service.apply_extraction(state.db, twin, out, origin="AI_INFERRED", source_text=text)
    state.proposed += proposed
    state.changed += changed
    return {"proposed": [{"key": c.key, "label": twin_service.value_label(c.key, c.value)} for c in proposed],
            "changed": [{"key": c.before.key, "before": twin_service.value_label(c.before.key, c.before.value),
                         "after": twin_service.value_label(c.after.key, c.after.value)} for c in changed]}, \
        f"새 제안 {len(proposed)}건, 고침 {len(changed)}건"


def t_record_signal(state: AgentState, args: RecordSignalArgs) -> tuple[dict, str]:
    if state.signal is not None:
        return {"id": state.signal.id, "category": state.signal.category}, "이미 기록함"
    text = _in_message(state, args.text)
    row, meta = record_signal(state.db, state.user, kind=args.kind, text=text, source="CHAT",
                              product_id=state.product.id if state.product else state.product_id, trace=state.trace)
    state.metas.append(meta)
    state.signal = ChatSignal(id=row.id, kind=row.kind, category=row.category)
    return {"id": row.id, "kind": row.kind, "category": row.category}, f"category={row.category}"


def t_find_products(state: AgentState, args: FindProductsArgs) -> tuple[dict, str]:
    # GET /products?q= 와 같은 검색(이름, 브랜드, 전성분). 찾지 못하면 빈 목록이고, 모델은 ID 를 짐작하지 않는다
    query = (args.query or "").strip()[:100]
    found = products_service.list_products(state.db, None, query, limit=5).items if query else []
    items = [{"id": p.id, "name": p.name, "brand": p.brand, "category": p.category} for p in found]
    return {"items": items}, f"상품 {len(items)}건"


def t_recommend(state: AgentState, args: RecommendArgs) -> tuple[dict, str]:
    # 순위, 가격, 예산 비교는 services.recommend(코드)가 낸다. 결과 전체는 응답의 recommendation 으로 간다
    question = _in_message(state, args.question)[:500]
    out = recommend_service.recommend(state.db, state.user, RecommendationRequest(category=args.category,
                                                                                  question=question))
    state.recommendation = out
    state.metas.append(out.ai)
    ctx = out.context
    over_budget = sum(1 for e in out.excluded if e.reason.startswith(("이번 예산", "Over your $")))
    top = [{"productId": i.product.id, "name": i.product.name, "brand": i.product.brand, "rank": i.rank,
            "priceUsd": i.product.price_usd} for i in out.items[:3]]
    return {
        "items": top,
        "context": {"timeOfDay": ctx.time_of_day.value if ctx.time_of_day else None,
                    "budgetUsd": ctx.budget_usd.value if ctx.budget_usd else None,
                    "budgetFromQuestion": bool(ctx.budget_usd and ctx.budget_usd.source == "QUESTION")},
        "excludedByBudget": over_budget,
        "holdSuggested": out.hold_suggested,
        "note": "가격, 순위, 개수는 화면이 표로 보여 준다. 답 글에 숫자를 쓰지 않는다.",
    }, f"추천 {len(out.items)}건, 예산 제외 {over_budget}건"


TOOLS: dict[str, Callable[[AgentState, Any], tuple[dict, str]]] = {
    "get_twin": t_get_twin, "get_routine": t_get_routine, "get_product": t_get_product,
    "find_reviews": t_find_reviews, "check_label": t_check_label, "calc_offer": t_calc_offer,
    "compare_retailers": t_compare_retailers, "propose_criterion": t_propose_criterion,
    "record_signal": t_record_signal, "find_products": t_find_products, "recommend": t_recommend,
}


def run_tool(state: AgentState, name: str, arguments: str | dict) -> dict:
    """도구 하나를 실행하고 실행 기록에 남긴다. 6번을 넘기면 실행하지 않는다."""
    if len(state.tool_names) >= MAX_TOOL_CALLS:
        return {"error": "TOOL_LIMIT"}
    if name not in TOOLS:
        state.trace.add_step("tool", name[:40], output_summary="없는 도구", ok=False)
        return {"error": "UNKNOWN_TOOL"}
    try:
        args = TOOL_ARGS[name].model_validate_json(arguments) if isinstance(arguments, str) \
            else TOOL_ARGS[name].model_validate(arguments)
    except ValidationError:
        state.trace.add_step("tool", name, output_summary="인자 오류", ok=False)
        state.tool_names.append(name)
        return {"error": "BAD_ARGUMENTS"}
    state.tool_names.append(name)
    started = time.perf_counter()
    try:
        result, summary = TOOLS[name](state, args)
        ok = "error" not in result
    except ApiError:
        result, summary, ok = {"error": "NOT_FOUND"}, "대상 없음", False
    state.trace.add_step("tool", name, input_summary=", ".join(sorted(args.model_fields_set)) or "-",
                         output_summary=summary, ms=int((time.perf_counter() - started) * 1000), ok=ok)
    return result


# ---------------------------------------------------------------- 규칙 순서 (mock)


def _wants_criterion_change(state: AgentState) -> bool:
    twin = twin_service.get_twin_row(state.db, state.user)
    if twin is None:
        return False
    out = get_rule("extract_criteria")(ExtractCriteriaInput(
        text=state.message, lang=detect_lang(state.message), context="CHAT",
        existing=twin_service.existing_for_extraction(twin_service.active_criteria(state.db, twin))))
    return bool(out.proposals or out.updates)  # type: ignore[attr-defined]


# 규칙 대체의 추천: 상품 종류 낱말과 추천을 청하는 말이 함께 있으면 코드로 recommend 를 부른다(docs/06 5절)
_CATEGORY_WORDS: tuple[tuple[str, str], ...] = (
    ("아이크림", "EYE_CARE"), ("eye cream", "EYE_CARE"),
    ("선크림", "SUNSCREEN"), ("썬크림", "SUNSCREEN"), ("sunscreen", "SUNSCREEN"),
    ("수분크림", "MOISTURIZER"), ("moisturizer", "MOISTURIZER"),
    ("토너", "TONER"), ("toner", "TONER"), ("세럼", "SERUM"), ("serum", "SERUM"),
    ("클렌저", "CLEANSER"), ("cleanser", "CLEANSER"), ("마스크", "MASK"), ("mask", "MASK"),
    ("트리트먼트", "TREATMENT"), ("treatment", "TREATMENT"),
)
_ASK_RE = re.compile(r"추천|골라|찾(?:아|는|고|을|기|습)|잘\s*맞는(?!지)|뭐가\s*좋|어떤.{0,20}좋|recommend|suggest|pick|find|looking for",
                     re.IGNORECASE)  # "잘 맞는지"는 상품 하나를 묻는 말이라 뺀다


def wanted_category(message: str) -> str | None:
    """추천을 청하는 메시지면 상품 종류, 아니면 None."""
    text = message.lower()
    if not _ASK_RE.search(text):
        return None
    return next((cat for word, cat in _CATEGORY_WORDS if word in text), None)


def run_rule_tools(state: AgentState) -> None:
    """정해진 순서로 도구를 부른다. 이미 부른 도구(모델 경로가 도중에 실패한 경우)는 다시 부르지 않는다."""
    category = wanted_category(state.message)
    if category and "recommend" not in state.tool_names:
        run_tool(state, "recommend", {"category": category, "question": state.message[:500]})
    order = ["get_twin", "get_routine"]
    if state.product_id or state.product is not None:
        order += ["get_product", "find_reviews", "check_label"]
    pid = state.product.id if state.product is not None else state.product_id
    for name in order:
        if name not in state.tool_names:
            run_tool(state, name, {"product_id": pid, "situation": None} if name in ("get_product", "find_reviews",
                                                                                      "check_label") else {})
    if "propose_criterion" not in state.tool_names and _wants_criterion_change(state):
        run_tool(state, "propose_criterion", {"text": state.message})


def _chat_input(state: AgentState) -> TwinChatInput:
    def label(c: Criterion) -> str:
        return twin_service.value_label(c.key, c.value)

    return TwinChatInput(
        message=state.message[:2000], lang="ko" if state.lang == "ko" else "en",
        product_name=state.product.name if state.product else None, label_checked=state.label_checked,
        avoided=state.avoided, partner_names=state.partner_names, direct_partner_names=state.direct_partner_names,
        review_ids=[e.review.id for e in state.reviews], offer_text=state.offer_text,
        change_labels=[f"{label(c.before)} → {label(c.after)}" for c in state.changed],
        proposal_labels=[label(c) for c in state.proposed],
        recommended=state.recommendation is not None,
    )


# ---------------------------------------------------------------- 모델 경로


def _system_prompt(state: AgentState) -> str:
    context = f"\n\n## 지금 맥락\n답할 언어: {state.lang}\n보고 있는 상품 ID: {state.product_id or '없음'}"
    if state.promotion_id:
        context += f"\n보고 있는 프로모션 ID: {state.promotion_id}"
    return load_prompt(TASK) + context


def _history(db: Session, conversation: Conversation) -> list[dict[str, str]]:
    rows = list(db.scalars(select(Message).where(Message.conversation_id == conversation.id)
                           .order_by(Message.created_at.desc(), Message.id.desc()).limit(HISTORY_LIMIT)))
    out = []
    for m in reversed(rows):
        if m.role == "user":
            out.append({"role": "user", "content": wrap_data("이전 사용자 문장", m.text or "")})
        elif m.role == "assistant":
            out.append({"role": "assistant", "content": m.text or ""})
    return out


_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def final_from_text(content: str | None) -> TwinChatOutput | None:
    """도구 없이 낸 글을 마지막 답 구조로 읽는다(JSON + Pydantic). 맞지 않거나 reply 가 비면 None."""
    text = (content or "").strip()
    fenced = _FENCE_RE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    if not text.startswith("{"):
        return None
    try:
        out = TwinChatOutput.model_validate_json(text)
    except ValidationError:
        return None
    return out if out.reply.strip() else None


def run_model(state: AgentState, history: list[dict[str, str]]) -> TwinChatOutput:
    """도구 반복. 최종 답의 구조를 도구 요청에 함께 넘기고, 도구 없이 낸 글이 그 구조에 맞으면 그대로 쓴다.
    맞지 않거나 도구 6번을 다 쓰면 지금까지처럼 call_structured 로 한 번 더 받는다(검증 장치는 chat()에서 똑같이 건다)."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": _system_prompt(state)}, *history,
                                      {"role": "user", "content": wrap_data("사용자 문장", state.message)}]
    tools = tool_specs()
    while len(state.tool_names) < MAX_TOOL_CALLS:
        started = time.perf_counter()
        turn = call_with_tools(messages, tools, final_schema=TwinChatOutput)
        final = None if turn.tool_calls else final_from_text(turn.content)
        state.trace.add_step("model", "twin_chat_tools",
                             output_summary=f"도구 {len(turn.tool_calls)}건" + (", 답 1건" if final else ""),
                             ms=int((time.perf_counter() - started) * 1000))
        if final is not None:
            return final
        if not turn.tool_calls:
            break
        messages.append(turn.assistant_message())
        for call in turn.tool_calls:
            result = run_tool(state, call.name, call.arguments)
            content = json.dumps(result, ensure_ascii=False, default=str)
            if call.name == "find_reviews" and "reviews" in result:
                texts = "\n\n".join(f"reviewId={e.review.id}\n{e.review.text_original or ''}" for e in state.reviews)
                content += "\n" + wrap_data("후기 원문", texts)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
    messages.append({"role": "user", "content": "도구 결과를 바탕으로 마지막 답을 정해진 JSON 구조로 해 주세요."})
    started = time.perf_counter()
    out = call_structured(messages, TwinChatOutput)
    state.trace.add_step("model", "twin_chat", output_summary="답 1건", ms=int((time.perf_counter() - started) * 1000))
    return out


# ---------------------------------------------------------------- 대화 한 번


def _conversation(db: Session, user: User, body: ChatRequest) -> Conversation:
    context = body.context.model_dump(by_alias=True, exclude_none=True) if body.context else {}
    if body.conversation_id:
        conv = db.get(Conversation, body.conversation_id)
        if conv is None or conv.user_id != user.id:
            raise ApiError(404, "NOT_FOUND", "대화를 찾을 수 없어요.")
        if context:
            conv.context = {**(conv.context or {}), **context}
        return conv
    conv = Conversation(id=new_id("cnv"), user_id=user.id, context=context)
    db.add(conv)
    db.flush()
    return conv


def chat(db: Session, user: User, body: ChatRequest) -> ChatResponse:
    if not allows_personalization(db, user.id):
        raise ApiError(403, "CONSENT_REQUIRED", "Twin 대화를 사용하려면 개인 추천에 동의해 주세요.")
    message = body.message.strip()
    if not message:
        raise ApiError(422, "VALIDATION_ERROR", "메시지를 적어 주세요.")
    conv = _conversation(db, user, body)
    ctx = conv.context or {}
    product_id = ctx.get("productId")
    if product_id and catalog_product(db, product_id) is None:
        raise ApiError(404, "NOT_FOUND", "상품을 찾을 수 없어요.")
    history = _history(db, conv)
    source_lang = detect_lang(message)
    lang = request_language.get() or source_lang
    trace = Trace(agent=AGENT, owner_id=user.id)
    state = AgentState(db=db, user=user, message=message, lang=lang, product_id=product_id,
                       promotion_id=ctx.get("promotionId"), trace=trace)

    started = time.perf_counter()
    model_name, error_code = model_ready()
    out: TwinChatOutput | None = None
    mode: Literal["MODEL", "FALLBACK_RULE"] = "FALLBACK_RULE"
    if error_code is None:
        try:
            raw = run_model(state, history)
            texts = {e.review.id: e.review.text_original or "" for e in state.reviews}
            guarded, _ = guard_output(raw, review_texts=texts, trace=trace)
            if guarded.reply:
                out, mode = guarded, "MODEL"
            else:
                error_code = ai_client.INVALID_OUTPUT
        except ModelUnavailable as exc:
            error_code = exc.code
    if out is None:
        run_rule_tools(state)
        out = get_rule(TASK)(_chat_input(state))  # type: ignore[assignment]
    else:
        # 금액과 고친 기준은 코드 문장으로 붙인다(모델 문장의 숫자는 버렸다)
        extra = [state.offer_text] if state.offer_text else []
        inp = _chat_input(state)
        for label in inp.change_labels + inp.proposal_labels:
            if label.split(" → ")[-1] not in out.reply:
                extra.append(f"{ro(label)} 기준을 고치자고 제안해 뒀어요." if lang == "ko"
                             else f"I suggested updating your criteria: {label}.")
        if extra:
            out = out.model_copy(update={"reply": " ".join([out.reply, *extra])})
    latency_ms = int((time.perf_counter() - started) * 1000)
    record_agent_call(TASK, mode=mode, latency_ms=latency_ms, error_code=error_code, model=model_name)
    trace.finish()

    by_id = {e.review.id: e for e in state.reviews}
    evidence = [Evidence(level=by_id[rid].level, review_id=rid, quote=by_id[rid].quote or None,
                         quote_verified=by_id[rid].quote_verified)
                for rid in out.evidence_review_ids if rid in by_id]

    db.add(Message(id=new_id("msg"), conversation_id=conv.id, role="user", text=message, lang=source_lang, trace_id=None))
    db.add(Message(id=new_id("msg"), conversation_id=conv.id, role="assistant", text=out.reply, lang=lang,
                   trace_id=trace.id))
    db.flush()
    ai = AiMeta(task=TASK, mode=mode, model=model_name if mode == "MODEL" else None, latency_ms=latency_ms,
                trace_id=trace.id)
    return ChatResponse(conversation_id=conv.id, reply=out.reply, proposed_criteria=state.proposed,
                        changed_criteria=state.changed, evidence=evidence, follow_up_question=out.follow_up_question,
                        signal=state.signal, recommendation=state.recommendation, ai=ai)
