"""Map confirmed profile choices and a product brief to comparable survey attributes."""

import hashlib
import math

from ai.guards import find_avoided_ingredients, ingredient_declarations, ingredient_terms, normalize_text
from services import conditions
from services.reviews import TEXTURE_CLASS


# Archive topics describe mentions. "fragrance" includes both scented and unscented reviews.
TOPICS = {"texture": "제형·사용감", "fragrance": "향", "hydration": "보습",
          "price": "가격", "size": "용량", "pilling": "밀림", "white_cast": "백탁"}
TEXTURES = {**TEXTURE_CLASS, "lightweight": "light", "가벼운": "light", "가벼운 제형": "light", "가벼움": "light", "젤": "light",
            "촉촉": "moist", "촉촉한": "moist", "꾸덕": "rich", "꾸덕한": "rich"}
FINISHES = {"dewy": "dewy", "촉촉": "dewy", "촉촉한": "dewy", "matte": "matte", "보송": "matte",
            "natural": "natural", "자연스러운": "natural"}
SCENTS = {"none": "unscented", "unscented": "unscented", "fragrance free": "unscented", "무향": "unscented",
          "scented": "scented", "유향": "scented", "floral": "floral", "꽃 향": "floral", "herbal": "herbal", "허브 향": "herbal"}
TRAITS = {"texture": TEXTURES, "finish": FINISHES, "scent": SCENTS}
TRAIT_NAMES = {"texture": "제형", "finish": "마무리감", "scent": "향"}
LABELS = {"texture:light": "가벼운 제형", "texture:moist": "촉촉한 제형", "texture:rich": "리치한 제형",
          "finish:dewy": "촉촉한 마무리", "finish:matte": "보송한 마무리", "finish:natural": "자연스러운 마무리",
          "scent:unscented": "무향", "scent:scented": "향이 있는 제품", "scent:floral": "꽃 향", "scent:herbal": "허브 향"}
INGREDIENT_NAMES = {"fragrance": "향료", "water": "정제수", "glycerin": "글리세린", "panthenol": "판테놀",
                    "niacinamide": "나이아신아마이드", "retinol": "레티놀", "hyaluronic acid": "히알루론산"}


def _code(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def _trait(key, value, labels):
    value = normalize_text(value)
    if not value:
        return None
    canonical = TRAITS[key].get(value, TRAITS[key].get(value.replace(" ", "_")))
    tag = f"{key}:{canonical or _code(value)}"
    # Unstructured user criteria can contain personal details. Only return fixed public labels.
    labels[tag] = LABELS.get(tag, f"입력한 {TRAIT_NAMES[key]} 조건")
    return tag


def _ingredient(name, labels):
    terms = ingredient_terms(name)
    if not terms:
        return None
    tag = "ingredient:" + _code(min(terms))
    labels[tag] = next((label for word, label in INGREDIENT_NAMES.items() if word in terms), "성분 조건")
    return tag


def concept_features(concept, labels):
    features, topics = set(), set()
    for key in TRAITS:
        value = getattr(concept, key)
        if not value:
            continue
        tag = _trait(key, value, labels)
        if tag:
            features.add(tag)
            topics.add("fragrance" if key == "scent" else "texture")
            if tag in {"texture:moist", "finish:dewy"}:
                topics.add("hydration")
    formula = ", ".join(filter(None, [concept.full_ingredients, *(concept.key_ingredients or [])]))
    # Reuse the declared-ingredient parser, including names with commas and parenthesized aliases.
    ingredients = {}
    for part in ingredient_declarations(formula):
        tag = _ingredient(part.strip(), labels)
        if tag:
            ingredients[part.strip()] = tag
            features.add(tag)
    if find_avoided_ingredients(["Fragrance"], formula):
        topics.add("fragrance")
    elif "scent:unscented" in features and (concept.full_ingredients or "").strip():
        features.add("formula:unscented")
        labels["formula:unscented"] = "무향 표기"
    if concept.has_price:
        topics.add("price")
    if concept.volume_ml is not None:
        topics.add("size")
    return features, topics, ingredients


def profile(person, private_key, category, features, ingredients, labels):
    preferred, required, avoided = set(), set(), set()
    private_ingredients = {}
    conditional = set()
    budget = None
    context = conditions.build_context(category)
    owned = {c.value for c in person.criteria if c.active and c.confirmed and not c.condition
             and c.key == "owned_category" and isinstance(c.value, str)}
    for criterion in person.criteria:
        if not criterion.active or not criterion.confirmed:
            continue
        key, value = criterion.key, criterion.value
        if criterion.condition:
            status, _, _ = conditions.evaluate(criterion.condition, context, kinds={category}, owned=owned)
            if status != conditions.APPLIED:
                # The free-text condition is private; unresolved conditions are reported as uncertain.
                label = {**TRAIT_NAMES, "prefer_ingredient": "성분", "avoid_ingredient": "성분", "budget_usd": "예산"}.get(key)
                if label and status == conditions.UNKNOWN:
                    conditional.add(label)
                continue
        if key == "budget_usd" and type(value) in (int, float) and math.isfinite(value) and value >= 0:
            budget = {"amount": value, "currency": "USD"}
        if not isinstance(value, str) or not value.strip():
            continue
        if key in TRAITS:
            tag = _trait(key, value, labels)
            if tag not in features and tag not in LABELS:
                tag = f"unlisted:{key}"
                labels[tag] = f"입력한 {TRAIT_NAMES[key]} 조건"
        elif key in ("prefer_ingredient", "avoid_ingredient"):
            # One profile choice is one signal even when it matches several declarations.
            tag = next((code for part, code in ingredients.items() if find_avoided_ingredients([value], part)), None)
            if not tag:
                terms = frozenset(ingredient_terms(value))
                if terms.intersection(INGREDIENT_NAMES):
                    tag = _ingredient(value, labels)
                else:
                    # Preserve distinct private criteria and their overlaps without exporting the names or hashes.
                    tag = private_ingredients.setdefault(terms, f"unlisted:ingredient:{len(private_ingredients) + 1}")
                    labels[tag] = "입력한 성분 조건"
        else:
            continue
        if key == "avoid_ingredient":
            avoided.add(tag)
        elif criterion.required:
            required.add(tag)
        else:
            preferred.add(tag)
    # Credit the documented match once, only for a confirmed, unambiguous avoidance preference.
    fragrance = _ingredient("Fragrance", labels)
    if ("formula:unscented" in features and fragrance in avoided - (preferred | required)
            and not {"scent:unscented"}.intersection(preferred | required)):
        preferred.add("formula:unscented")
    return {"agentId": private_key, "preferredTags": sorted(preferred), "requiredTags": sorted(required),
            "avoidedTags": sorted(avoided), "conditionalLabels": sorted(conditional), "budget": budget}
