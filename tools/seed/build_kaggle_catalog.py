"""Assemble all attributable facial skincare and matched reviews from the pinned v2 ZIP.

Inputs can be regenerated independently. The default build publishes structured
review observations only. --private-output explicitly enables the offline viewer.
"""

import argparse
import json
from pathlib import Path
from collections import Counter
from tempfile import NamedTemporaryFile, TemporaryDirectory, TemporaryFile
import hashlib
import shutil
import zipfile
from prepare_kaggle_demo import SOURCE, ZIP_SHA256, file_hash, product, read_csv
from kaggle_reviews import export_reviews


HERE = Path(__file__).resolve().parent
SEED = HERE.parents[1] / "app" / "seed"
BRANDS = ("LANEIGE", "COSRX", "PURITO", "SKIN1004", "Beauty of Joseon")
US_IDS = {"wb50", "wb20", "cx96", "cx92", "oat100", "s1004uv", "boj50", "cxgel", "cxtoner", "s1004duo"}
FLAT_LABELS = {"해당 옵션 표기 확인", "표기 순서 차이"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def keep(d, names):
    return {name: d[name] for name in names if name in d}


def referenced_sources(node):
    if isinstance(node, list):
        for item in node:
            yield from referenced_sources(item)
    elif isinstance(node, dict):
        yield from node.get("source_ids", ())
        for value in node.values():
            yield from referenced_sources(value)


def extract_us(research):
    """Keep just the observed catalog, its channel prices and cited evidence."""
    observed = research["observed"]
    fields = ("id", "name", "category", "shade", "amount", "identifiers",
              "version_note", "formula", "verified_ingredient_mentions")
    products = []
    for row in observed["products"]:
        if row["id"] not in US_IDS:
            continue
        item = keep(row, fields)
        item["prices"] = [price for price in observed["retail_prices"]
                          if price["product_id"] == row["id"]]
        products.append(item)
    if len(products) != len(US_IDS) or {p["id"] for p in products} != US_IDS:
        raise ValueError("Expected the ten facial skincare options")
    urls = {key: research["sources"][key] for key in sorted(set(referenced_sources(products)))}
    return {"market": research["market"], "checked_on": research["research_date_kst"],
            "sources": urls, "products": products}


def volume(value, unit):
    # The legacy app field is an integer mL. Keep masses and any fractional
    # volume in the original evidence instead of converting or rounding them.
    if unit == "mL" and isinstance(value, (float, int)) and value > 0 and int(value) == value:
        return int(value)
    return None


def amount_label(item):
    if item.get("amount"):
        amount = item["amount"]
        return f"{amount['value']} {amount['unit']}"
    return " + ".join(amount_label(component) for component in item["formula"]["components"])


def current_product(item, us, related):
    formula = item["formula"]
    price = next(p for p in item["prices"] if p["displayed_one_time_price"] is not None)
    # One storefront per display price. Keep every channel with its own date
    # and list/sale/subscription semantics in the underlying evidence.
    source = us["sources"][price["source_ids"][0]]
    complete = formula["comparison_status"] in FLAT_LABELS
    ingredients = None
    if complete:
        label = formula["labels"][0]
        terms = label["items"] if "items" in label else [a["name"] for a in label["active"]] + label["inactive"]
        ingredients = ", ".join(terms)
    amount = item.get("amount") or {}
    option = " · ".join(v for v in (item.get("shade"), amount_label(item)) if v)
    note = f"{price['channel']} · {price['observed_on']} 미국 1회 구매 표시가. {formula['note']}"
    if related:
        note += f" 2023년 상품 자료는 별도 항목 ‘{related['name']}’에서 확인하세요."
        if related["has_reviews"]:
            note += " 당시 후기는 그 항목에서 조회할 수 있습니다."
    extra = keep(item, ("shade", "amount", "identifiers", "version_note", "formula", "prices"))
    extra.update(catalog_scope="official_us_option", price_as_of=price["observed_on"],
                 formula_status=formula["comparison_status"], flat_label_complete=complete,
                 historical_product_id=related["id"] if related else None,
                 sources={key: us["sources"][key] for key in sorted(set(referenced_sources(item)))})
    return {"id": "prod_us_" + item["id"], "brand": next(b for b in BRANDS if item["name"].startswith(b)),
            "name": f"{item['name']} · {option}", "category": item["category"],
            "price_usd": price["displayed_one_time_price"], "volume_ml": volume(amount.get("value"), amount.get("unit")),
            "key_ingredients": item.get("verified_ingredient_mentions", []) if complete else [],
            "full_ingredients": ingredients, "source_url": source, "data_label": "REAL",
            "usage_note": note, "evidence": extra}



def historical_product(row):
    name = row["name"] + (f" · {row['size_label']}" if row["size_label"] else "") + " (2023)"
    archival = keep(row, ("product_id","source_categories","size_label","quantity","unit","variation_type",
                          "variation_value","ingredient_label","label_tokenization","ingredients","may_contain","historical_review_rows",
                          "match_scope"))
    archival.update(catalog_scope="kaggle_archive",price_as_of="2023-03",current_formula_verified=False,
                    flat_label_complete=not row["may_contain"] and row["label_tokenization"] == "source_delimiters",
                    current_product_id=("prod_us_"+row["overlay_id"]) if row["overlay_id"] else None)
    return {"id":"prod_kaggle_"+row["product_id"], "brand":row["brand"], "name":name, "category":row["category"],
            "price_usd":row["price_usd"], "volume_ml":volume(row["quantity"],row["unit"]),
            "key_ingredients":[], "full_ingredients":row["confirmed_label"], "source_url":SOURCE+"?select=product_info.csv",
            "usage_note":"2023년 3월 상품 표기·가격. 후기는 상품 ID 기준이며 작성자가 사용한 옵션과 현재 배합은 미확인입니다.",
            "data_label":"REAL","evidence":archival}


def build(source, us, metadata_stream, private_stream):
    if file_hash(source) != ZIP_SHA256:
        raise ValueError("Expected the original version 2 Kaggle ZIP. Check the version and checksum.")
    excluded, products = Counter(), {}
    missing_in_source = 0
    with zipfile.ZipFile(source) as archive:
        catalog_rows = 0
        for catalog_rows,row in enumerate(read_csv(archive,"product_info.csv"),1):
            if not row["ingredients"].strip():
                missing_in_source += 1
            item, reason = product(row)
            if reason:
                excluded[reason] += 1
            else:
                pid = item["product_id"]
                if pid in products:
                    raise ValueError(f"Duplicate product ID {pid}")
                products[pid] = item
        counts = export_reviews(archive,products,metadata_stream,private_stream)
    counts.update(catalog_rows_scanned=catalog_rows, catalog_missing_ingredients_before_category_filter=missing_in_source,
                  products_selected=len(products),
                  excluded_products=dict(sorted(excluded.items())),
                  category_counts=dict(sorted(Counter(p["category"] for p in products.values()).items())),
                  products_with_conditional_ingredients=sum(bool(p["may_contain"]) for p in products.values()),
                  reviews_selected=counts["review_count"])
    assert len(products) + sum(excluded.values()) == catalog_rows
    archives = [historical_product(p) for p in products.values()]
    related = {p["overlay_id"]:{"id":a["id"],"name":a["name"],"has_reviews":bool(p["historical_review_rows"])}
               for p,a in zip(products.values(),archives) if p["overlay_id"]}
    current, reference_only = [], []
    for item in us["products"]:
        if item["id"] not in US_IDS:
            continue
        if item["formula"]["comparison_status"] in FLAT_LABELS:
            current.append(current_product(item, us, related.get(item["id"])))
        else:
            reference_only.append({**item, "sources":{k:us["sources"][k] for k in sorted(set(referenced_sources(item)))}})
    attribution = {"dataset":"Sephora Products and Skincare Reviews","uploader":"Nady Inky","url":SOURCE,
                   "version":2,"source_snapshot":"2023-03","zip_sha256":ZIP_SHA256,
                   "download_url":"https://api.kaggle.com/v1/datasets/download/nadyinky/sephora-products-and-skincare-reviews?datasetVersionNumber=2",
                   "license_as_listed_by_uploader":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/",
                   "original_retailer":"Sephora","retailer_terms":"https://www.sephora.com/beauty/terms-of-use",
                   "selection":"Every single attributable, untinted facial skincare formula in the supported catalog categories; all matched review rows. The review archive covers only part of the catalog.",
                   "transformation":"Historical option label and ordered declaration, including separately flagged may-contain terms. No ingredient concentration inferred. Case-insensitive keyword topics; rough en/und language heuristic.",
                   "record_number":"1-based logical CSV data record excluding header; embedded newlines count once.",
                   "text_policy":"Structured source metadata is public. Optional local body file omits blanks and privacy-pattern matches. Reviewer identifiers, appearance and purchase claims are not exported.",
                   "date_semantics":"Product prices/formulae are the 2023-03 snapshot; dates on review rows describe submission. Current official variants have separate dated source references.",
                   "counts":counts, "us_checked_on":us["checked_on"]}
    return {"attribution":attribution,"products":current+archives,"official_reference_only":reference_only}


def stream_hash(stream):
    stream.seek(0)
    digest = hashlib.sha256()
    for block in iter(lambda:stream.read(1024*1024),b""):
        digest.update(block)
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path,help="Original Sephora v2 ZIP")
    parser.add_argument("--output",type=Path,default=SEED/"kaggle_catalog.json")
    parser.add_argument("--private-output",type=Path,help="Opt-in path for the local review-body gzip")
    parser.add_argument("--us-source",type=Path,default=HERE/"us_demo_products.json")
    parser.add_argument("--research-json",type=Path,help="Regenerate the official source subset first")
    args=parser.parse_args()
    out=args.output.resolve()
    facts=out.with_name("kaggle_reviews.csv.gz")
    private=args.private_output.resolve() if args.private_output else None
    paths=[p.resolve() for p in (out,facts,private,args.corpus,args.us_source,args.research_json) if p]
    if len(paths)!=len(set(paths)):
        parser.error("All input and output paths must be distinct")
    if private and private.is_relative_to(SEED.parents[1]) and private != (SEED/"kaggle_review_text.local.csv.gz").resolve():
        parser.error("Inside the checkout use app/seed/kaggle_review_text.local.csv.gz for local bodies")
    if args.research_json:
        write(args.us_source,extract_us(load(args.research_json)))
    with TemporaryDirectory(dir=out.parent) as tmp, TemporaryFile(mode="w+b") as bodies:
        staged=Path(tmp)
        with (staged/facts.name).open("wb") as metadata:
            data=build(args.corpus,load(args.us_source),metadata,bodies)
        counts=data["attribution"]["counts"]
        data["manifest"]={"format_version":2,"review_file":facts.name,"review_sha256":file_hash(staged/facts.name),
                          "review_count":counts["review_count"],"text_file":"kaggle_review_text.local.csv.gz",
                          "text_sha256":stream_hash(bodies),"text_count":counts["text_count"]}
        write(staged/out.name,data)
        if private:
            bodies.seek(0)
            with NamedTemporaryFile(dir=private.parent, prefix="."+private.name+".", delete=False) as target:
                staged_private = Path(target.name)
            try:
                with staged_private.open("wb") as target:
                    shutil.copyfileobj(bodies,target,1024*1024)
                staged_private.replace(private)
            finally:
                staged_private.unlink(missing_ok=True)
        (staged/facts.name).replace(facts)
        (staged/out.name).replace(out)
    print(json.dumps(counts,ensure_ascii=True,indent=2))


if __name__ == "__main__":
    main()
