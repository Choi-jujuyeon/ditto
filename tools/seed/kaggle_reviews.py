"""Stream review facts and (optionally) local source texts from the original archive."""

import csv
import gzip
import hashlib
import io
import re
from collections import Counter
from contextlib import contextmanager

from prepare_kaggle_demo import REVIEW_FILES, read_csv

FIELDS = ("id","product_id","rating","skin_type","submission_time","is_recommended","source_file","record_number","topics","lang")
# Tags report mentions, not polarity or observed skin reactions.
TOPICS = {
    "pilling": r"pill(?:ed|ing|s)|balls? up|balled up",
    "fragrance": r"fragranc\w*|scent\w*|smell\w*|unscented",
    "texture": r"textur\w*|sticky|tacky|greas\w*|lightweight|heavy|thick",
    "hydration": r"hydrat\w*|moisturi[sz]\w*|moisture|drying|dried out",
    "white_cast": r"white cast|whitecast|white residue",
    "size": r"mini|full[ -]size|travel[ -]size|trial[ -]size|sample size",
    "price": r"pric\w*|expensive|affordabl\w*|worth|cost",
}
TOPIC_RX = re.compile(r"\b(?:" + "|".join(f"(?P<{key}>{value})" for key,value in TOPICS.items()) + r")\b", re.I)
PII = re.compile(r"@|https?://|www\.|\b[a-z][a-z0-9.-]*\.(?:com|org|net)\b|\b\d{3}[-. )]+\d{3}[-. ]+\d{4}\b|\d{7,}"
                 r"|\b\d{5}(?:-\d{4})?\b|\b(?:my (?:full |first |last )?name is|call me|my address|"
                 r"my (?:daughter|son)|(?:\d{1,2}|teen)[ -]?(?:years?[ -]?old|y/o)|middle school|high school)\b", re.I)
ENGLISH = re.compile(r"\b(?:the|and|this|my|it|was|would|but)\b", re.I)
SKIN_TYPES = {"dry","normal","combination","oily"}


@contextmanager
def compressed_csv(stream, fields):
    with gzip.GzipFile(filename="", mode="wb", fileobj=stream, compresslevel=5, mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as text:
            writer = csv.writer(text, lineterminator="\r\n" if fields == ("id","text_original") else "\n")
            writer.writerow(fields)
            yield writer


def export_reviews(archive, products, public, private):
    counts, files, product_reviews = Counter(), {}, Counter()
    duplicates = set()
    with compressed_csv(public,FIELDS) as facts, compressed_csv(private,("id","text_original")) as bodies:
        for filename in REVIEW_FILES:
            n = 0
            for n, row in enumerate(read_csv(archive,filename),1):
                pid = row["product_id"]
                if pid not in products:
                    counts["outside_product_scope"] += 1
                    continue
                product_reviews[pid] += 1
                counts["review_count"] += 1
                rid = "kg_" + hashlib.sha256(f"sephora-v2/{filename}/{n}/{pid}".encode()).hexdigest()[:20]
                rating = int(row["rating"])
                if not 1 <= rating <= 5:
                    raise ValueError(f"Unexpected rating at {filename} record {n}")
                rec = {"1":"true","1.0":"true","0":"false","0.0":"false","":""}[row["is_recommended"]]
                skin = row["skin_type"] if row["skin_type"] in SKIN_TYPES else ""
                body = row["review_text"]
                if not body.strip():
                    counts["empty_original"] += 1
                elif PII.search(body):
                    counts["original_suppressed_privacy_pattern"] += 1
                else:
                    bodies.writerow((rid,body))
                    counts["text_count"] += 1
                # The export lacks a review ID. Distinct source records remain addressable;
                # count equal product/author/date/rating/recommendation/body tuples without
                # writing the source's reviewer identifier or fingerprint anywhere.
                observation = "\x1f".join((pid,row["author_id"],row["submission_time"],row["rating"],rec,body))
                key = hashlib.sha256(observation.encode()).digest()
                if key in duplicates:
                    counts["possible_duplicate_source_observations_retained"] += 1
                duplicates.add(key)
                topics = {match.lastgroup for match in TOPIC_RX.finditer(body.lower())}
                lang = "en" if ENGLISH.search(body) else "und"
                facts.writerow((rid,"prod_kaggle_"+pid,rating,skin,row["submission_time"],rec,filename,n,
                                "|".join(t for t in TOPICS if t in topics),lang))
            files[filename] = n
    counts["review_rows_scanned"] = sum(files.values())
    counts["products_with_reviews"] = len(product_reviews)
    assert counts["review_count"] + counts["outside_product_scope"] == counts["review_rows_scanned"]
    assert counts["text_count"] + counts["empty_original"] + counts["original_suppressed_privacy_pattern"] == counts["review_count"]
    for pid, product in products.items():
        product["historical_review_rows"] = product_reviews[pid]
    return {**counts, "rows_by_csv":files}
