"""Select each attributable facial skincare formula in the pinned Sephora snapshot."""

import ast
import csv
import hashlib
import io
import re
import warnings
from pathlib import Path

SOURCE = "https://www.kaggle.com/datasets/nadyinky/sephora-products-and-skincare-reviews"
ZIP_SHA256 = "da149ba6114abbe9c197fe7e0b072bd0e234f64fe956a423c5a2b12cd6a829e6"
REVIEW_FILES = ["reviews_0-250.csv", "reviews_250-500.csv", "reviews_500-750.csv",
                "reviews_750-1250.csv", "reviews_1250-end.csv"]
LEAVES = {
    "Moisturizers": "MOISTURIZER", "Night Creams": "MOISTURIZER", "Face Oils": "MOISTURIZER",
    "Face Serums": "SERUM", "Mists & Essences": "TONER", "Toners": "TONER",
    "Face Wash & Cleansers": "CLEANSER", "Face Wash": "CLEANSER", "Makeup Removers": "CLEANSER",
    "Face Wipes": "CLEANSER", "Facial Peels": "TREATMENT", "Exfoliators": "TREATMENT",
    "Blemish & Acne Treatments": "TREATMENT", "Face Masks": "MASK", "Sheet Masks": "MASK",
    "Eye Cream": "EYE_CARE", "Eye Creams & Treatments": "EYE_CARE", "Eye Masks": "EYE_CARE",
    "Face Sunscreen": "SUNSCREEN", "Sunscreen": "SUNSCREEN",
}
# For broad categories (mini sizes, men's combined moisturizers/treatments etc.)
# the product name is the only field used to resolve a category.
NAME_TYPES = [
    ("CLEANSER", r"cleans|face wash|micellar|face wipes|bear naked wipes|makeup (?:remov|dissolv)"),
    ("EYE_CARE", r"\beye\b|under[ -]?eye"), ("SUNSCREEN", r"sunscreen|\bspf\s*\d|sun protect"),
    ("MASK", r"\bmask\b"), ("TONER", r"toner|facial fuel energizing tonic|essence|\bmist\b|facial spray"),
    ("TREATMENT", r"peel|exfolia|exfolikate|microfoliant|retinol reform|acne solutions clinical clearing gel|scrub|treatment"),
    ("SERUM", r"serum|concentrate|multi-recovery complex|liquid collagen|glow drops"),
    ("MOISTURIZER", r"moisturi[sz]|hydrat(?:or|ing gel)|cr[eè]me|cream|\boil\b|face lotion|glow lotion|miracle butter"),
]
NAME_TYPES = [(key, re.compile(value, re.I)) for key, value in NAME_TYPES]
OUTSIDE_NAME = re.compile(
    r"\b(?:body|scalp|hands?|feet|foot|neck|chest|boob|bum|teeth|tooth|eyelash|lashes|brow|beard|shampoo|"
    r"conditioner|lips?|gloss|lipstick|makeup setting|highlighter|illuminator|blush|bronzer|bronzing|"
    r"concealer|foundation|bb[ -]cream|cc[ -]cream|skin tint|tint(?:ed|e)?|tanning|self[ -]tan\w*|"
    r"prim(?:er|ing)|color[ -]correcting|colou?r corrector|device|roller|globes|tool|supplement|"
    r"set|kit|duo|trio|collection|powder sunscreen|setting|matte?s[c]reen|glowscreen|sunpowder)\b", re.I)
# Individual formulae identified as tinted/body-only or multicomponent despite their catalog placement.
OUTSIDE_IDS = {"P500245", "P446909", "P469524", "P454388", "P415773", "P417980", "P482540",
               "P455217", "P419221", "P482323", "P467976", "P505211", "P481060", "P173726"}
CONDITIONAL = re.compile(r"(?:may\s+(?:also\s+)?contain|peut\s+contenir|\+\s*/\s*[-−])", re.I)
EMPTY = re.compile(r"^(?:n/?a|none|null|nan|not available|not applicable|pending|[-. ]+)$", re.I)
NO_DECLARATION = re.compile(r"^(?:(?:please )?(?:see|refer to|check) (?:the |on |outer |product )?(?:packag|box|label|individual)|"
                            r"ingredients? (?:vary|not available)|see below|key ingredients?:|highlighted ingredients?:)", re.I)
NOT_SECTIONS = re.compile(r"^(?:(?:in)?active ingredients?|other ingredients?|ingredients?|may contain|"
                          r"peut contenir|sunscreen actives?)\b", re.I)
# The first paragraphs on these catalog rows are marketing descriptions or
# duplicates, followed by the actual declaration. Ambiguous formulations are excluded.
LABEL_INDICES = {"P468813":1,"P449601":1,"P481086":1,"P460516":1,"P469806":1,"P450934":1,
                 "P450935":1,"P460514":1,"P430337":1,"P504421":1,"P481739":1,"P502758":1,
                 "P449410":1,"P232907":1, "P450290":0,"P504887":3,"P474377":0,"P479348":0}


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(archive, name):
    with archive.open(name) as stream, io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
        yield from csv.DictReader(text)


def classify(row):
    primary, mid, leaf = (row[k] for k in ("primary_category", "secondary_category", "tertiary_category"))
    if not (primary == "Skincare" or (primary in ("Mini Size", "Men") and mid == "Skincare")):
        return None, "outside_skincare_taxonomy"
    name = row["product_name"]
    if OUTSIDE_NAME.search(name) or row["product_id"] in OUTSIDE_IDS or row["variation_type"] == "Color":
        return None, "outside_facial_uncolored_single_product"
    category = LEAVES.get(leaf)
    if not category and (mid in ("Mini Size", "Skincare", "Shop by Concern") or
                         (not leaf and mid in ("Moisturizers", "Cleansers", "Sunscreen"))):
        category = next((c for c, pattern in NAME_TYPES if pattern.search(name)), None)
    if row["product_id"] == "P384821":
        category = "CLEANSER"  # catalogued under Face Oils, expressly a cleansing oil
    if not category:
        return None, "outside_supported_facial_categories"
    return category, None


def ingredient_items(label):
    """Keep parenthetical aliases/locants (1,2-Hexanediol) together."""
    if "(and)" in label and "," not in label:
        return [s.strip() for s in label.split("(and)") if s.strip()]
    parts, start, depth = [], 0, 0
    for i, ch in enumerate(label):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch in ",;" and not depth:
            if ch == "," and i and i + 1 < len(label) and label[i-1].isdigit() and label[i+1].isdigit():
                continue
            parts.append(label[start:i].strip())
            start = i + 1
    parts.append(label[start:].strip())
    return [part for part in parts if part]


def ingredient_label(row):
    raw = row["ingredients"].strip()
    if not raw or EMPTY.fullmatch(raw):
        return None, "missing_ingredient_label"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            blocks = ast.literal_eval(raw)
        except (SyntaxError, ValueError):
            return None, "invalid_ingredient_label"
    if not isinstance(blocks, list) or not blocks or not all(isinstance(s,str) and s.strip() for s in blocks):
        return None, "invalid_ingredient_label"
    if row["product_id"] in {"P444226","P454095"}:
        return None, "incomplete_or_marketing_only"
    blocks = [s.strip() for s in blocks]
    if row["product_id"] in LABEL_INDICES:
        blocks = [blocks[LABEL_INDICES[row["product_id"]]]]
    # A named step, variant or item heading means the archive doesn't have
    # a single attributable formula. In contrast a PDF's wrapped lines are one label.
    if any(s.endswith(":") and not (NOT_SECTIONS.match(s) or CONDITIONAL.search(s)) for s in blocks):
        return None, "multiple_or_unattributable_formulas"
    label = " ".join(blocks)
    if (not re.search(r"[A-Za-z]{2}", label) or EMPTY.fullmatch(label) or NO_DECLARATION.match(label)):
        return None, "invalid_ingredient_label"
    return label, None


def product(row):
    category, reason = classify(row)
    if reason:
        return None, reason
    label, reason = ingredient_label(row)
    if reason:
        return None, reason
    if not row["price_usd"].strip():
        raise ValueError("Unexpected missing historical price; use nullable prices in the loader")
    amount = re.search(r"(\d*\.?\d+)\s*(mL|g)\b", row["size"], re.I)
    pid = row["product_id"]
    overlay, match_scope = {"P482693":("wb50","same_product_id_historical"),
                           "P482694":("wb20","historical_family_and_size_only")}.get(pid, (None,"historical_catalog_only"))
    marker = CONDITIONAL.search(label)
    confirmed = label[:marker.start()].rstrip(" .,[(+/-") if marker else label
    conditional = label[marker.start():] if marker else ""
    return {
        "product_id": pid, "brand": row["brand_name"], "name": row["product_name"], "category": category,
        "source_categories": [row["primary_category"], row["secondary_category"], row["tertiary_category"]],
        "size_label": row["size"] or None, "quantity": float(amount[1]) if amount else None,
        "unit": ("mL" if amount[2].lower()=="ml" else "g") if amount else None,
        "variation_type": row["variation_type"] or None, "variation_value": row["variation_value"] or None,
        "price_usd":float(row["price_usd"]), "ingredient_label": label, "confirmed_label": confirmed,
        "ingredients": [] if pid == "P427529" else ingredient_items(confirmed.rstrip(". ")),
        "label_tokenization": ("unseparated_source" if pid == "P427529" else
                               "source_with_joined_terms" if pid == "P504016" else "source_delimiters"),
        "may_contain": conditional,
        "overlay_id":overlay, "match_scope":match_scope,
    }, None
