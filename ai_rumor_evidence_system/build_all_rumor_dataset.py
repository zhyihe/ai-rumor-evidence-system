from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "ai_rumor_evidence_system" / "output"
OUT_CSV = OUT_DIR / "all_rumor_dataset.csv"
SUMMARY_JSON = OUT_DIR / "all_rumor_dataset_summary.json"

JIAOZHEN_CSV = ROOT / "jiaozhen_rumor.csv"
MCFEND_NEWS_CSV = ROOT / "mcfend" / "news.csv"
AI_RUMOR_POSITIVE_CSV = (
    ROOT
    / "ai_rumor_model"
    / "output_event_review_from_weibo"
    / "ai_rumor_event_positive_review_first.csv"
)

FIELDS = [
    "rumor_id",
    "source_dataset",
    "source_type",
    "original_id",
    "platform",
    "title",
    "claim_text",
    "content",
    "label_name",
    "label_id",
    "category",
    "keyword",
    "url",
    "publish_time",
    "check_time",
    "evidence",
    "dedupe_key",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("\u200b", "")).strip()


def normalize_for_dedupe(value: str) -> str:
    value = clean(value).lower()
    value = re.sub(r"https?://\S+", "", value)
    value = re.sub(r"[^\w\u4e00-\u9fff]+", "", value)
    return value


def stable_id(prefix: str, *parts: str) -> str:
    raw = "|".join(parts)
    digest = hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def make_key(title: str, claim: str, content: str) -> str:
    base = claim or title or content
    normalized = normalize_for_dedupe(base)
    if not normalized:
        normalized = normalize_for_dedupe(f"{title}{content}")
    return normalized


def make_row(
    *,
    source_dataset: str,
    source_type: str,
    original_id: str,
    platform: str,
    title: str,
    claim_text: str,
    content: str,
    category: str = "",
    keyword: str = "",
    url: str = "",
    publish_time: str = "",
    check_time: str = "",
    evidence: str = "",
) -> dict[str, str]:
    title = clean(title)
    claim_text = clean(claim_text)
    content = clean(content)
    dedupe_key = make_key(title, claim_text, content)
    return {
        "rumor_id": stable_id("rumor", source_dataset, original_id, dedupe_key),
        "source_dataset": source_dataset,
        "source_type": source_type,
        "original_id": clean(original_id),
        "platform": clean(platform),
        "title": title,
        "claim_text": claim_text or title or content[:160],
        "content": content,
        "label_name": "rumor",
        "label_id": "1",
        "category": clean(category),
        "keyword": clean(keyword),
        "url": clean(url),
        "publish_time": clean(publish_time),
        "check_time": clean(check_time),
        "evidence": clean(evidence),
        "dedupe_key": dedupe_key,
    }


def load_jiaozhen() -> list[dict[str, str]]:
    rows = []
    for row in read_csv(JIAOZHEN_CSV):
        if clean(row.get("result")) != "假":
            continue
        claim = clean(row.get("流传说法"))
        title = clean(row.get("title"))
        content = clean(row.get("explain") or row.get("abstract"))
        if not (claim or title):
            continue
        rows.append(
            make_row(
                source_dataset="jiaozhen_rumor",
                source_type="factcheck_rumor",
                original_id=row.get("id", ""),
                platform=clean(row.get("source")) or "腾讯较真",
                title=title,
                claim_text=claim,
                content=content,
                category=clean(row.get("tag") or row.get("section")),
                keyword=clean(row.get("keyword")),
                url=clean(row.get("oriurl")),
                publish_time=clean(row.get("date")),
                check_time=clean(row.get("updatedAt")),
                evidence=clean(row.get("explain")),
            )
        )
    return rows


def load_mcfend_rumors() -> list[dict[str, str]]:
    rows = []
    for row in read_csv(MCFEND_NEWS_CSV):
        if clean(row.get("label")) != "谣言":
            continue
        title = clean(row.get("title"))
        content = clean(row.get("content"))
        if not (title or content):
            continue
        rows.append(
            make_row(
                source_dataset="mcfend_news",
                source_type="factcheck_rumor",
                original_id=row.get("news_id", ""),
                platform=row.get("platform", ""),
                title=title,
                claim_text=title,
                content=content,
                category=clean(row.get("hashtag")),
                url=clean(row.get("url")),
                publish_time=clean(row.get("publish_time")),
                check_time=clean(row.get("check_time")),
                evidence=clean(row.get("label")),
            )
        )
    return rows


def load_ai_rumor_positive() -> list[dict[str, str]]:
    rows = []
    for row in read_csv(AI_RUMOR_POSITIVE_CSV):
        if clean(row.get("suggested_label")) != "1":
            continue
        title = clean(row.get("topic_title"))
        claim = clean(row.get("claim_text"))
        evidence = clean(row.get("ai_evidence") or row.get("representative_posts"))
        if not (claim or title):
            continue
        rows.append(
            make_row(
                source_dataset="ai_rumor_event_positive_review_first",
                source_type="constructed_rumor",
                original_id=row.get("event_id", ""),
                platform=clean(row.get("platform")) or "微博",
                title=title,
                claim_text=claim or title,
                content=clean(row.get("source_detail_text")),
                category=row.get("category", ""),
                keyword=row.get("keyword", ""),
                url=row.get("topic_url", ""),
                evidence=evidence,
            )
        )
    return rows


def dedupe_rows(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], Counter[str]]:
    seen: dict[str, dict[str, str]] = {}
    skipped = Counter()
    priority = {
        "ai_rumor_event_positive_review_first": 3,
        "jiaozhen_rumor": 2,
        "mcfend_news": 1,
    }
    for row in rows:
        key = row["dedupe_key"]
        if not key:
            skipped["empty_key"] += 1
            continue
        existing = seen.get(key)
        if existing is None:
            seen[key] = row
            continue
        old_priority = priority.get(existing["source_dataset"], 0)
        new_priority = priority.get(row["source_dataset"], 0)
        if new_priority > old_priority:
            seen[key] = row
        skipped[f"duplicate_{row['source_dataset']}"] += 1
    return list(seen.values()), skipped


def build_dataset() -> tuple[list[dict[str, str]], dict[str, Any]]:
    source_rows = load_jiaozhen() + load_mcfend_rumors() + load_ai_rumor_positive()
    rows, skipped = dedupe_rows(source_rows)
    rows.sort(key=lambda item: (item["source_dataset"], item["rumor_id"]))
    summary = {
        "output": str(OUT_CSV),
        "rows_before_dedupe": len(source_rows),
        "rows_after_dedupe": len(rows),
        "skipped": dict(skipped),
        "source_dataset_counts": dict(Counter(row["source_dataset"] for row in rows)),
        "source_type_counts": dict(Counter(row["source_type"] for row in rows)),
        "label_counts": dict(Counter(row["label_name"] for row in rows)),
        "input_files": {
            "jiaozhen_rumor": str(JIAOZHEN_CSV),
            "mcfend_news": str(MCFEND_NEWS_CSV),
            "ai_rumor_positive": str(AI_RUMOR_POSITIVE_CSV),
        },
        "note": "This dataset contains unified rumor-positive records only. It intentionally does not distinguish AI rumors as a separate label, and excludes evidence_items.csv, ordinary Weibo posts, facts, and uncertain labels.",
    }
    return rows, summary


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows, summary = build_dataset()
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
