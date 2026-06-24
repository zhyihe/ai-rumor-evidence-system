from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import pickle
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_RUMOR_CSV = ROOT / "ai_rumor_evidence_system" / "output" / "all_rumor_dataset.csv"
DEFAULT_INDEX = ROOT / "ai_rumor_evidence_system" / "output" / "historical_vector_index.pkl.gz"
TEXT_FIELDS = ["title", "claim_text", "content", "category", "keyword"]


def normalize(value: str) -> str:
    import re

    value = (value or "").lower().replace("\u200b", "")
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^\w\u4e00-\u9fff]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def ngrams(text: str) -> Counter[str]:
    clean = normalize(text)
    chars = [ch for ch in clean if not ch.isspace()]
    grams: list[str] = []
    for n in (2, 3):
        grams.extend("".join(chars[i : i + n]) for i in range(max(0, len(chars) - n + 1)))
    grams.extend(part for part in clean.split() if len(part) >= 2)
    return Counter(grams)


@dataclass
class VectorIndex:
    version: str
    doc_count: int
    idf: dict[str, float]
    postings: dict[str, list[tuple[int, float]]]
    docs: list[dict[str, str]]


def row_text(row: dict[str, str]) -> str:
    return " ".join(row.get(field, "") for field in TEXT_FIELDS if row.get(field, "")).strip()


def public_doc(row: dict[str, str], score: float) -> dict[str, Any]:
    return {
        "rumor_id": row.get("rumor_id", ""),
        "source_dataset": row.get("source_dataset", ""),
        "source_type": row.get("source_type", ""),
        "platform": row.get("platform", ""),
        "title": row.get("title", ""),
        "claim_text": row.get("claim_text", ""),
        "url": row.get("url", ""),
        "publish_time": row.get("publish_time", ""),
        "check_time": row.get("check_time", ""),
        "category": row.get("category", ""),
        "keyword": row.get("keyword", ""),
        "vector_similarity": round(score, 4),
        "retrieval_method": "tfidf_char_ngram",
    }


def build_index(
    csv_path: Path = DEFAULT_RUMOR_CSV,
    out_path: Path = DEFAULT_INDEX,
    *,
    max_docs: int = 0,
    min_df: int = 2,
    max_features: int = 120_000,
) -> dict[str, Any]:
    rows: list[dict[str, str]] = []
    counters: list[Counter[str]] = []
    df: Counter[str] = Counter()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            text = row_text(row)
            if not text:
                continue
            counter = ngrams(text)
            if not counter:
                continue
            rows.append({key: row.get(key, "") for key in [*TEXT_FIELDS, "rumor_id", "source_dataset", "source_type", "platform", "url", "publish_time", "check_time"]})
            counters.append(counter)
            df.update(counter.keys())
            if max_docs and len(rows) >= max_docs:
                break

    doc_count = len(rows)
    kept_terms = [term for term, count in df.items() if count >= min_df]
    kept_terms.sort(key=lambda term: df[term], reverse=True)
    kept_terms = kept_terms[:max_features]
    kept = set(kept_terms)
    idf = {term: math.log((doc_count + 1) / (df[term] + 1)) + 1.0 for term in kept_terms}

    postings: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for doc_id, counter in enumerate(counters):
        weights: dict[str, float] = {}
        for term, tf in counter.items():
            if term in kept:
                weights[term] = (1.0 + math.log(tf)) * idf[term]
        norm = math.sqrt(sum(value * value for value in weights.values()))
        if not norm:
            continue
        for term, weight in weights.items():
            postings[term].append((doc_id, weight / norm))

    index = {
        "version": "tfidf_char_ngram_v1",
        "doc_count": doc_count,
        "idf": idf,
        "postings": dict(postings),
        "docs": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_path, "wb") as f:
        pickle.dump(index, f, protocol=pickle.HIGHEST_PROTOCOL)
    return {
        "doc_count": doc_count,
        "term_count": len(idf),
        "out": str(out_path),
        "method": index["version"],
    }


@lru_cache(maxsize=2)
def load_index(path: str = str(DEFAULT_INDEX)) -> VectorIndex | None:
    index_path = Path(path)
    if not index_path.exists():
        return None
    with gzip.open(index_path, "rb") as f:
        raw = pickle.load(f)
    if isinstance(raw, VectorIndex):
        return raw
    return VectorIndex(
        version=raw["version"],
        doc_count=raw["doc_count"],
        idf=raw["idf"],
        postings=raw["postings"],
        docs=raw["docs"],
    )


def query_index(query: str, index: VectorIndex, limit: int = 8, min_score: float = 0.08) -> list[dict[str, Any]]:
    counter = ngrams(query)
    weights: dict[str, float] = {}
    for term, tf in counter.items():
        if term in index.idf:
            weights[term] = (1.0 + math.log(tf)) * index.idf[term]
    norm = math.sqrt(sum(value * value for value in weights.values()))
    if not norm:
        return []
    query_weights = {term: weight / norm for term, weight in weights.items()}
    scores: defaultdict[int, float] = defaultdict(float)
    for term, query_weight in query_weights.items():
        for doc_id, doc_weight in index.postings.get(term, []):
            scores[doc_id] += query_weight * doc_weight
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [public_doc(index.docs[doc_id], score) for doc_id, score in ranked[:limit] if score >= min_score]


def retrieve_vector_rumors(query: str, limit: int = 8, index_path: Path = DEFAULT_INDEX) -> list[dict[str, Any]]:
    index = load_index(str(index_path))
    if index is None:
        return []
    return query_index(query, index, limit=limit)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or query the local historical rumor vector index.")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--query", default="")
    parser.add_argument("--csv", type=Path, default=DEFAULT_RUMOR_CSV)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--max-docs", type=int, default=0)
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()

    if args.build:
        print(json.dumps(build_index(args.csv, args.index, max_docs=args.max_docs), ensure_ascii=False, indent=2))
    if args.query:
        index = load_index(str(args.index))
        if index is None:
            raise SystemExit(f"Index not found: {args.index}. Run --build first.")
        print(json.dumps(query_index(args.query, index, limit=args.limit), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
