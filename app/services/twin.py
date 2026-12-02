"""My Twin. 기준: docs/04 4절, docs/03 3-3절.

- 기준(twin_criteria)이 바뀌면 twins.version 을 올린다. 확인 전 제안(confirmed=false)을 더하는 것만으로는
  올리지 않는다. 단 required 기준(기피 성분)은 바로 적용하므로 제안이어도 올린다.
- 판단에 쓰는 기준은 active 이고 확인한 것(confirmed=true), 그리고 확인 전이라도 required 인 것이다.
- 같은 키의 값 하나짜리 기준(texture, benefit_pref 등)을 확인하면, 같은 키·같은 조건의 다른 기준을
  (확인 전 짐작까지) active=false, superseded_by=<새 기준>으로 바꾼다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.client import run_task
from ai.guards import find_avoided_ingredients, normalize_text
from ai.tasks import detect_lang
from ai.tasks.extract_criteria import ExistingCriterion, ExtractCriteriaInput, ExtractCriteriaOutput
from ai.tasks.next_question import NextQuestionInput, NextQuestionOutput
from ai.tasks.write_twin_report import ReportBasis as ReportBasisIn
from ai.tasks.write_twin_report import ReportFindingInput, WriteTwinReportInput, WriteTwinReportOutput
from ai.trace import Trace
from core.errors import ApiError
from core.language import copy_text, request_language
from core.ids import new_id
from db.models import AgentTrace, Product, RoutineItem, Twin, TwinCriterion, User
from schemas.common import AiMeta
from schemas.twin import (
    CRITERION_KEYS,
    BootstrapRequest,
    BootstrapResponse,
    Criterion,
    CriterionChange,
    CriterionPatch,
    ReportBasis,
    ReportFinding,
    TraceOut,
    TraceStep,
    TwinReport,
    TwinValidation,
)
from schemas.twin import Twin as TwinOut
from services.catalog_sources import possible_ingredients, unresolved_label
from services.products import catalog_product

# 값이 하나뿐인 기준. 새 값을 확인하면 이전 값을 대신한다
SINGLE_VALUE_KEYS = frozenset({
    "skin_type", "sensitivity", "texture", "scent", "finish", "budget_usd", "price_sensitivity",
    "size_pref", "benefit_pref", "routine_style", "layering_frequency",
})

_VALUE_WORDS = {
    ("skin_type", "dry"): "건성 피부", ("skin_type", "oily"): "지성 피부",
    ("skin_type", "combination"): "복합성 피부", ("skin_type", "normal"): "중성 피부",
    ("texture", "light"): "가벼운 제형", ("texture", "moist"): "촉촉한 제형", ("texture", "rich"): "진한 제형",
    ("layering_frequency", "daily"): "매일 겹쳐 바름", ("layering_frequency", "sometimes"): "가끔 겹쳐 바름",
    ("layering_frequency", "rarely"): "겹쳐 바르지 않음",
    ("benefit_pref", "DISCOUNT"): "할인 선호", ("benefit_pref", "BUNDLE_DISCOUNT"): "세트 선호",
    ("benefit_pref", "ONE_PLUS_ONE"): "1+1 선호", ("benefit_pref", "GIFT"): "증정품 선호",
    ("benefit_pref", "COLLAB_GIFT"): "특정 굿즈 선호", ("benefit_pref", "SAMPLE_CHOICE"): "샘플 선호",
    # 상품 표기에서 온 값(잘 맞았던 제품의 짐작, docs/04 4절)
    ("texture", "gel"): "젤 제형", ("texture", "gel_cream"): "젤 크림 제형", ("texture", "light_cream"): "가벼운 크림 제형",
    ("texture", "milky"): "로션 같은 제형", ("texture", "watery"): "묽은 제형",
    ("scent", "none"): "향 없는 제품", ("scent", "floral"): "꽃 향", ("scent", "herbal"): "허브 향",
    ("finish", "natural"): "자연스러운 마무리", ("finish", "dewy"): "촉촉한 마무리", ("finish", "matte"): "보송한 마무리",
}
_FIELD_WORDS = {"texture": "제형", "scent": "향", "finish": "마무리"}
_CATEGORY_WORDS = {
    "SUNSCREEN": "선크림", "MOISTURIZER": "수분크림", "TREATMENT": "트리트먼트", "EYE_CARE": "아이크림", "MASK": "마스크팩",
    "SERUM": "세럼", "TONER": "토너", "CLEANSER": "클렌저", "SET": "세트",
}
_INGREDIENT_WORDS = {"fragrance": "향료", "alcohol": "알코올"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def josa(word: str, with_final: str, without_final: str) -> str:
    """앞 낱말의 받침에 맞는 조사를 붙인다. josa("향료", "이", "가") → "향료가"."""
    last = (word or "").rstrip(" )")[-1:]
    if "가" <= last <= "힣":
        has_final = (ord(last) - 0xAC00) % 28 != 0
    else:
        has_final = last.isdigit() and last in "013678"
    return f"{word}{with_final if has_final else without_final}"


def category_word(category: str | None) -> str:
    if request_language.get() == "en":
        return (category or "").replace("_", " ").lower()
    return _CATEGORY_WORDS.get(category or "", category or "")


def ingredient_word(name: str) -> str:
    return copy_text(_INGREDIENT_WORDS.get(str(name).casefold(), str(name)), str(name))


def value_label(key: str, value: Any) -> str:
    """기준 값을 화면에 쓰는 짧은 말로."""
    if request_language.get() == "en":
        if isinstance(value, list):
            return ", ".join(value_label(key, v) for v in value)
        word = str(value).replace("_", " ").lower()
        if key == "owned_category":
            return f"already use {category_word(value)}"
        if key == "skin_concern":
            return f"concern: {value}"
        if key == "skin_type":
            return f"{word} skin"
        if key == "budget_usd":
            return f"budget of ${value}"
        if key == "avoid_ingredient":
            return f"avoid {value}"
        if key == "prefer_ingredient":
            return f"prefer {value}"
        if key == "layering_frequency":
            return {"daily": "daily layering", "sometimes": "occasional layering", "rarely": "rarely layers products"}.get(word, word)
        if key == "scent":
            return "unscented" if word == "none" else f"{word} scent"
        if key in _FIELD_WORDS:
            return f"{word} {key}"
        if key == "benefit_pref":
            return {"DISCOUNT": "discounts", "BUNDLE_DISCOUNT": "bundle discounts", "ONE_PLUS_ONE": "buy-one-get-one offers",
                    "GIFT": "gifts with purchase", "COLLAB_GIFT": "collectible gifts", "SAMPLE_CHOICE": "free samples"}.get(value, word)
        return f"{key.replace('_', ' ')}: {value}"
    if key == "owned_category":
        values = value if isinstance(value, list) else [value]
        return "가진 제품: " + ", ".join(category_word(v) for v in values)
    if key == "skin_concern":   # 고민은 여러 개를 목록으로 받는다 (POST /twin/bootstrap 의 concerns)
        values = value if isinstance(value, list) else [value]
        return "고민: " + ", ".join(str(v) for v in values)
    if isinstance(value, list):  # 목록 값은 사전의 열쇠가 될 수 없다
        return ", ".join(value_label(key, v) for v in value)
    if key == "avoid_ingredient":
        return f"{ingredient_word(value)} 피함"
    if key == "budget_usd":
        return f"예산 {value}달러"
    if key == "prefer_ingredient":
        return f"{value} 선호"
    if key in _FIELD_WORDS and (key, value) not in _VALUE_WORDS:
        return f"{_FIELD_WORDS[key]} 표기 {value}"
    return _VALUE_WORDS.get((key, value), f"{key}: {value}")


# ---------------------------------------------------------------- 읽기


def get_twin_row(db: Session, user: User) -> Twin | None:
    return db.scalar(select(Twin).where(Twin.user_id == user.id))


def require_twin(db: Session, user: User) -> Twin:
    twin = get_twin_row(db, user)
    if twin is None:
        raise ApiError(404, "NOT_FOUND", "아직 Twin이 없어요.")
    return twin


def active_criteria(db: Session, twin: Twin) -> list[TwinCriterion]:
    rows = db.scalars(
        select(TwinCriterion)
        .where(TwinCriterion.twin_id == twin.id, TwinCriterion.active.is_(True))
        .order_by(TwinCriterion.created_at, TwinCriterion.id)
    )
    return list(rows)


def criteria_in_use(rows: Iterable[TwinCriterion]) -> list[TwinCriterion]:
    """판단에 쓰는 기준: 확인한 것과, 확인 전이라도 required 인 것(docs/04 4절)."""
    return [c for c in rows if c.active and (c.confirmed or c.required)]


def criteria_for_user(db: Session, user: User) -> list[TwinCriterion]:
    twin = get_twin_row(db, user)
    return criteria_in_use(active_criteria(db, twin)) if twin else []


def criterion_out(c: TwinCriterion) -> Criterion:
    return Criterion(
        id=c.id,
        key=c.key if c.key in CRITERION_KEYS else "other",
        value=c.value,
        condition=c.condition,
        required=bool(c.required),
        origin=c.origin or "USER_STATED",
        confirmed=bool(c.confirmed),
        source_utterance=c.source_utterance,
        weight=float(c.weight) if c.weight is not None else 1.0,
    )


def twin_out(db: Session, twin: Twin) -> TwinOut:
    from services.validation import scores  # 순환 import 를 피한다

    calibration, holdout, versions, _ = scores(db, twin)
    return TwinOut(
        id=twin.id,
        status=twin.status or "DRAFT",
        summary=twin.summary or "",
        version=twin.version or 1,
        criteria=[criterion_out(c) for c in active_criteria(db, twin)],
        validation=TwinValidation(calibration=calibration, holdout=holdout) if versions else None,
    )


def get_twin(db: Session, user: User) -> TwinOut:
    return twin_out(db, require_twin(db, user))


def bump_version(twin: Twin) -> None:
    twin.version = (twin.version or 1) + 1
    twin.updated_at = _now()


# ---------------------------------------------------------------- 만들기


def _new_criterion(twin: Twin, key: str, value: Any, *, origin: str, confirmed: bool, required: bool = False,
                   condition: str | None = None, source: str | None = None) -> TwinCriterion:
    return TwinCriterion(
        id=new_id("crt"), twin_id=twin.id, key=key, value=value, condition=condition, required=required,
        weight=Decimal("1.0"), origin=origin, confirmed=confirmed, source_utterance=source, active=True,
        superseded_by=None,
    )


def _summary(rows: Iterable[TwinCriterion]) -> str:
    parts = [value_label(c.key, c.value) for c in rows if c.key != "owned_category"]
    return ", ".join(parts) + "." if parts else "아직 아는 기준이 적어요."


def merge_meta(metas: list[AiMeta], trace: Trace | None) -> AiMeta:
    """여러 작업을 부른 응답의 ai 필드 하나. 하나라도 규칙으로 내려갔으면 FALLBACK_RULE."""
    model_ok = all(m.mode == "MODEL" for m in metas) and metas
    return AiMeta(
        task="+".join(m.task for m in metas),
        mode="MODEL" if model_ok else "FALLBACK_RULE",
        model=metas[0].model if model_ok else None,
        latency_ms=sum(m.latency_ms for m in metas),
        trace_id=trace.id if trace is not None else None,
    )


# ---------------------------------------------------------------- 잘 맞았던 제품의 짐작 (docs/04 4절)


@dataclass
class _Guess:
    key: str
    value: Any
    label: str                                   # write_twin_report 에 넘기는 값의 말
    basis: list[tuple[Product, str, str]]        # (제품, 표기 이름, 표기 값)
    source: str                                  # source_utterance
    required: bool = False


def _liked_products(db: Session, ids: list[str] | None) -> list[Product]:
    """없는 상품 ID가 하나라도 있으면 422. 같은 ID는 한 번만 본다."""
    wanted = list(dict.fromkeys(i.strip() for i in ids or [] if i and i.strip()))
    found = [(pid, catalog_product(db, pid)) for pid in wanted]
    missing = [pid for pid, p in found if p is None]
    if missing:
        raise ApiError(422, "VALIDATION_ERROR", "찾을 수 없는 상품이 있어요.", details={"productIds": missing})
    return [p for _, p in found if p is not None]


def _product_name(p: Product) -> str:
    return p.name or p.id


def _field_word(key: str, value: str) -> str:
    if request_language.get() == "en":
        return value_label(key, value)
    return _VALUE_WORDS.get((key, value), f"{_FIELD_WORDS.get(key, key)} 표기 {value}")


def _fragrance_free(p: Product) -> bool:
    """전성분 표기가 있고, 추천이 쓰는 동의어 대조(find_avoided_ingredients)로 향료가 없을 때만 True."""
    label = p.full_ingredients or ""
    if not label.strip() or unresolved_label(p.id):
        return False
    return not (find_avoided_ingredients(["Fragrance"], label)
                or find_avoided_ingredients(["Fragrance"], possible_ingredients(p.id)))


def guess_from_products(products: list[Product]) -> list[_Guess]:
    """고른 제품들의 공통 표기에서 짐작을 찾는다. 제품이 하나면 그 제품의 표기를 쓰고 선호 성분은 만들지 않는다."""
    guesses: list[_Guess] = []
    if not products:
        return guesses
    for field in ("texture", "scent", "finish"):
        values = [getattr(p, field) for p in products]
        if all(values) and len(set(values)) == 1:
            value = values[0]
            word = _FIELD_WORDS[field]
            source = f"잘 맞았던 제품의 {word} 표기: " + ", ".join(f"{_product_name(p)}({value})" for p in products)
            guesses.append(_Guess(field, value, _field_word(field, value),
                                  [(p, field, value) for p in products], source))
    if all(_fragrance_free(p) for p in products):
        source = "잘 맞았던 제품의 전성분 표기에 향료 없음: " + ", ".join(_product_name(p) for p in products)
        guesses.append(_Guess("avoid_ingredient", "Fragrance", ingredient_word("Fragrance"),
                              [(p, "ingredient", "향료 표기 없음") for p in products], source))
    if len(products) >= 2:
        common: list[list[tuple[Product, str, str]]] = []
        for name in products[0].key_ingredients or []:
            key = normalize_text(str(name))
            if not key or find_avoided_ingredients(["Fragrance"], str(name)):
                continue
            basis = [(products[0], "ingredient", str(name))]
            for p in products[1:]:
                same = next((str(n) for n in p.key_ingredients or [] if normalize_text(str(n)) == key), None)
                if same is None:
                    break
                basis.append((p, "ingredient", same))
            if len(basis) == len(products):
                common.append(basis)
            if len(common) == 2:
                break
        for basis in common:
            name = basis[0][2]
            source = "잘 맞았던 제품의 주요 성분 표기: " + ", ".join(f"{_product_name(p)}({v})" for p, _, v in basis)
            guesses.append(_Guess("prefer_ingredient", name, name, basis, source))
    return guesses


def _add_liked_to_routine(db: Session, user: User, products: list[Product]) -> None:
    """고른 제품을 루틴에 쓰는 중(IN_USE), 아침·저녁(BOTH)으로 넣는다. 이미 루틴에 있으면 넣지 않는다."""
    have = set(db.scalars(select(RoutineItem.product_id).where(RoutineItem.user_id == user.id,
                                                              RoutineItem.product_id.is_not(None))))
    last = db.scalar(select(func.max(RoutineItem.step_order)).where(
        RoutineItem.user_id == user.id, RoutineItem.slot == "BOTH")) or 0
    for p in products:
        if p.id in have:
            continue
        last += 1
        db.add(RoutineItem(id=new_id("rtn"), user_id=user.id, product_id=p.id, custom_name=None, category=p.category,
                           slot="BOTH", step_order=last, status="IN_USE", note=None))
        have.add(p.id)
    db.flush()


def bootstrap(db: Session, user: User, body: BootstrapRequest) -> BootstrapResponse:
    if get_twin_row(db, user) is not None:
        raise ApiError(409, "CONFLICT", "이미 Twin이 있어요. 내 Twin에서 기준을 고쳐 주세요.")
    liked = _liked_products(db, body.liked_product_ids)
    trace = Trace(agent="twin_bootstrap", owner_id=user.id)
    now = _now()
    twin = Twin(id=new_id("twn"), user_id=user.id, status="DRAFT", summary="", version=1, updated_at=now)
    db.add(twin)
    db.flush()
    if liked:
        _add_liked_to_routine(db, user, liked)

    stated: list[TwinCriterion] = []

    def state(key: str, value: Any, *, required: bool = False) -> None:
        stated.append(_new_criterion(twin, key, value, origin="USER_STATED", confirmed=True, required=required))

    if body.skin_type:
        state("skin_type", body.skin_type.strip().lower())
    if body.concerns:
        state("skin_concern", [c.strip() for c in body.concerns if c.strip()])
    if body.texture:
        state("texture", body.texture.strip().lower())
    for name in body.avoid_ingredients or []:
        if name.strip():
            state("avoid_ingredient", name.strip(), required=True)
    if body.budget_usd is not None:
        state("budget_usd", body.budget_usd)
    if body.layering_frequency:
        state("layering_frequency", body.layering_frequency.strip().lower())
    routine_categories = sorted({
        r.category for r in db.scalars(select(RoutineItem).where(RoutineItem.user_id == user.id))
        if r.category and r.status != "STOPPED"
    })
    if routine_categories:
        state("owned_category", routine_categories)

    metas: list[AiMeta] = []
    inferred: list[TwinCriterion] = []
    stated_keys = {c.key for c in stated}
    stated_avoid = {str(c.value).casefold() for c in stated if c.key == "avoid_ingredient"}

    # 잘 맞았던 제품에서 코드가 찾은 짐작. 직접 고른 값이 앞선다
    guesses = [g for g in guess_from_products(liked)
               if not (g.key in SINGLE_VALUE_KEYS and g.key in stated_keys)
               and not (g.key == "avoid_ingredient" and str(g.value).casefold() in stated_avoid)]

    free = (body.free_text or "").strip()
    note = (body.liked_note or "").strip()
    text = "\n".join(t for t in (free, note) if t)
    # 글이 없으면 리포트와 질문은 화면 글이라 한국어로 쓴다(docs/07 1절). 예전 방식은 그대로 locale 을 따른다
    lang = request_language.get() or (detect_lang(text) if text else ("ko" if liked or user.locale == "ko" else "en"))
    if text:
        out, meta = run_task(
            "extract_criteria",
            ExtractCriteriaInput(text=text, lang=detect_lang(text), context="BOOTSTRAP",
                                 existing=[_existing(c) for c in stated]),
            ExtractCriteriaOutput,
            trace=trace,
        )
        metas.append(meta)
        for p in out.proposals:
            if p.key in stated_keys and p.key in SINGLE_VALUE_KEYS:
                continue  # 직접 고른 값이 앞선다
            same = next((g for g in guesses if g.key == p.key and str(g.value).casefold() == str(p.value).casefold()),
                        None)
            if same is not None:
                same.required = same.required or p.required  # 제품의 근거가 있는 짐작 하나로 합친다
                continue
            inferred.append(_new_criterion(twin, p.key, p.value, origin="AI_INFERRED", confirmed=False,
                                           required=p.required, condition=p.condition, source=p.source_span))
    guess_rows = [_new_criterion(twin, g.key, g.value, origin="AI_INFERRED", confirmed=False, required=g.required,
                                 source=g.source) for g in guesses]
    inferred = guess_rows + inferred
    for c in stated + inferred:
        db.add(c)
    if body.first_time_categories is not None:
        user_row = db.get(User, user.id)
        if user_row is not None:
            user_row.first_time_categories = list(dict.fromkeys(body.first_time_categories))
    twin.summary = _summary(stated + inferred)
    db.flush()

    report = None
    if liked:
        report, r_meta = _write_report(liked, guesses, guess_rows, lang, trace)
        metas.append(r_meta)

    known = sorted({c.key for c in stated + inferred} | ({"owned_category"} if routine_categories else set()))
    q, q_meta = run_task("next_question", NextQuestionInput(known_keys=known, lang=lang, last_text=text or None),
                         NextQuestionOutput, trace=trace)
    metas.append(q_meta)
    trace.finish()
    return BootstrapResponse(twin=twin_out(db, twin), report=report, follow_up_question=q.question,
                             ai=merge_meta(metas, trace))


def _write_report(liked: list[Product], guesses: list[_Guess], rows: list[TwinCriterion], lang: str,
                  trace: Trace) -> tuple[TwinReport, AiMeta]:
    """basis 는 코드가 채우고, summary 와 text 는 write_twin_report 가 쓴다."""
    keys = [f"f{i}" for i in range(1, len(guesses) + 1)]
    inp = WriteTwinReportInput(
        lang="ko" if lang == "ko" else "en",
        product_names=[_product_name(p) for p in liked],
        findings=[ReportFindingInput(key=k, criterion_key=g.key, label=g.label,
                                     basis=[ReportBasisIn(product_name=_product_name(p), field=f, value=v)
                                            for p, f, v in g.basis])
                  for k, g in zip(keys, guesses)],
    )
    out, meta = run_task("write_twin_report", inp, WriteTwinReportOutput, trace=trace)
    texts = {t.key: t.text for t in out.texts}
    findings = [
        ReportFinding(
            criterion_id=row.id,
            text=texts.get(k, ""),
            basis=[ReportBasis(product_id=p.id, product_name=_product_name(p), field=f, value=v)  # type: ignore[arg-type]
                   for p, f, v in g.basis],
        )
        for k, g, row in zip(keys, guesses, rows)
    ]
    return TwinReport(summary=out.summary, findings=findings), meta


def _existing(c: TwinCriterion) -> ExistingCriterion:
    value = c.value
    if not isinstance(value, (str, int, float, bool, list)):
        value = None
    return ExistingCriterion(id=c.id, key=c.key if c.key in CRITERION_KEYS else "other", value=value,
                             condition=c.condition)


# ---------------------------------------------------------------- 고치기


def _get_criterion(db: Session, user: User, criterion_id: str) -> tuple[Twin, TwinCriterion]:
    twin = require_twin(db, user)
    row = db.get(TwinCriterion, criterion_id)
    if row is None or row.twin_id != twin.id or not row.active:
        raise ApiError(404, "NOT_FOUND", "기준을 찾을 수 없어요.")
    return twin, row


def _supersede_same_key(db: Session, twin: Twin, row: TwinCriterion) -> None:
    """값 하나짜리 기준을 확인하면 같은 키·같은 조건의 다른 기준을 대신한다.

    확인 전 짐작(AI_INFERRED)을 고치는 제안(changedCriteria)을 확인하면 그 짐작도 대신해야
    확인 대기 목록에 옛 값이 남지 않는다. 그래서 확인 여부와 관계없이 대신한다.
    """
    if row.key not in SINGLE_VALUE_KEYS:
        return
    for other in active_criteria(db, twin):
        if other.id != row.id and other.key == row.key and other.condition == row.condition:
            other.active = False
            other.superseded_by = row.id


def patch_criterion(db: Session, user: User, criterion_id: str, body: CriterionPatch) -> Criterion:
    twin, row = _get_criterion(db, user, criterion_id)
    sent = body.model_fields_set
    changed = False
    if "value" in sent and body.value is not None and body.value != row.value:
        row.value = body.value
        changed = True
    if "condition" in sent and body.condition != row.condition:
        row.condition = body.condition
        changed = True
    if "required" in sent and body.required is not None and body.required != bool(row.required):
        row.required = body.required
        changed = True
    if "confirmed" in sent and body.confirmed is not None and body.confirmed != bool(row.confirmed):
        row.confirmed = body.confirmed
        changed = True
    if row.confirmed:
        _supersede_same_key(db, twin, row)
    if changed:
        bump_version(twin)
    db.flush()
    return criterion_out(row)


def delete_criterion(db: Session, user: User, criterion_id: str) -> None:
    twin, row = _get_criterion(db, user, criterion_id)
    row.active = False
    bump_version(twin)
    db.flush()


def confirm(db: Session, user: User) -> TwinOut:
    twin = require_twin(db, user)
    pending = [c for c in active_criteria(db, twin) if not c.confirmed]
    if pending:
        raise ApiError(
            409, "CONFLICT", "확인하지 않은 기준이 남아 있어요.",
            details={"criteria": [criterion_out(c).model_dump(by_alias=True, mode="json") for c in pending]},
        )
    twin.status = "CONFIRMED"
    twin.updated_at = _now()
    db.flush()
    return twin_out(db, twin)


# ---------------------------------------------------------------- 피드백·대화에서 뽑은 제안 저장


def apply_extraction(
    db: Session, twin: Twin, out: ExtractCriteriaOutput, *, origin: str, source_text: str
) -> tuple[list[Criterion], list[CriterionChange]]:
    """extract_criteria 결과를 확인 전 기준으로 저장한다. required 기준은 바로 적용된다(버전이 오른다).

    - proposals: 새 기준(confirmed=false). 같은 키·같은 값이 이미 있으면 넣지 않는다.
    - updates: 기존 기준을 고치는 새 기준(confirmed=false). 확인하면 이전 기준을 대신한다.
    """
    current = active_criteria(db, twin)
    by_id = {c.id: c for c in current}
    proposed: list[Criterion] = []
    changed: list[CriterionChange] = []
    applied_required = False

    def exists(key: str, value: Any, condition: str | None) -> bool:
        return any(c.key == key and c.value == value and c.condition == condition for c in current)

    for p in out.proposals:
        if exists(p.key, p.value, p.condition):
            continue
        row = _new_criterion(twin, p.key, p.value, origin=origin, confirmed=False, required=p.required,
                             condition=p.condition, source=source_text)
        db.add(row)
        current.append(row)
        proposed.append(criterion_out(row))
        applied_required = applied_required or p.required
    for u in out.updates:
        before = by_id.get(u.criterion_id)
        if before is None or exists(before.key, u.new_value, before.condition):
            continue
        row = _new_criterion(twin, before.key, u.new_value, origin=origin, confirmed=False,
                             required=bool(before.required), condition=before.condition, source=source_text)
        db.add(row)
        current.append(row)
        changed.append(CriterionChange(before=criterion_out(before), after=criterion_out(row)))
    if applied_required:
        bump_version(twin)
    db.flush()
    return proposed, changed


def existing_for_extraction(rows: Iterable[TwinCriterion]) -> list[ExistingCriterion]:
    return [_existing(c) for c in rows]


# ---------------------------------------------------------------- 실행 기록


def get_trace(db: Session, user: User, trace_id: str) -> TraceOut:
    row = db.get(AgentTrace, trace_id)
    if row is None or row.owner_id != user.id:
        raise ApiError(404, "NOT_FOUND", "실행 기록을 찾을 수 없어요.")
    steps = [TraceStep.model_validate(s) for s in (row.steps or [])]
    return TraceOut(id=row.id, agent=row.agent or "", steps=steps)
