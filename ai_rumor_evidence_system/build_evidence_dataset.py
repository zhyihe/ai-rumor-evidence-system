from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "ai_rumor_evidence_system" / "output"
EVIDENCE_CSV = OUT_DIR / "evidence_items.csv"
SUMMARY_CSV = OUT_DIR / "evidence_summary.csv"


FIELDS = [
    "evidence_id",
    "source_type",
    "dataset_source",
    "platform",
    "author",
    "title",
    "claim_text",
    "content",
    "url",
    "label",
    "stance",
    "credibility",
    "publish_time",
    "check_time",
    "keyword",
    "category",
    "read_count",
    "discuss_count",
    "interact_count",
    "original_count",
    "post_count",
    "like_count",
    "comment_count",
    "repost_count",
    "ai_signal_score",
    "crawled_at",
]

REFUTE_WORDS = [
    "谣言",
    "辟谣",
    "不实",
    "虚假",
    "假的",
    "伪造",
    "误导",
    "诈骗",
    "勿信",
    "false",
    "fake",
    "misleading",
]
SUPPORT_WORDS = ["属实", "真实", "确认", "证实", "公告", "通报", "发布", "confirmed", "true"]
UNCLEAR_WORDS = ["存疑", "尚无定论", "无法证实", "待核实", "uncertain"]
AI_WORDS = [
    "ai",
    "aigc",
    "人工智能",
    "生成式",
    "deepfake",
    "深度伪造",
    "换脸",
    "换声",
    "合成",
    "ai生成",
]
RUMOR_WORDS = ["谣言", "造谣", "不实", "虚假", "诈骗", "伪造", "辟谣", "误导"]
FACTCHECK_PLATFORMS = {
    "中国互联网联合辟谣平台",
    "腾讯新闻较真平台",
    "腾讯较真",
    "较真",
    "Taiwan FactCheck Center",
    "HKU Annie Lab",
    "Factcheck Lab",
    "China Daily",
    "mygopen",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("\u200b", "")).strip()


def text(row: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = normalize_text(str(row.get(key) or ""))
        if value:
            return value
    return ""


def number(row: dict[str, Any], key: str) -> str:
    value = str(row.get(key) or "").strip()
    if not value:
        return ""
    try:
        return str(float(value))
    except ValueError:
        return value


def contains_any(haystack: str, words: list[str]) -> bool:
    lower = haystack.lower()
    return any(word.lower() in lower for word in words)


def infer_stance(label: str, content: str) -> str:
    haystack = f"{label} {content}"
    if contains_any(haystack, REFUTE_WORDS):
        return "refute"
    if contains_any(haystack, SUPPORT_WORDS):
        return "support"
    if contains_any(haystack, UNCLEAR_WORDS):
        return "unclear"
    return "neutral"


def infer_credibility(source_type: str, platform: str, label: str) -> str:
    if source_type == "factcheck_article":
        return "high"
    if platform in FACTCHECK_PLATFORMS or label:
        return "high"
    if source_type == "review_event":
        return "medium"
    if source_type == "weibo_topic":
        return "medium"
    return "low"


def ai_signal_score(content: str, keyword: str, category: str) -> str:
    haystack = f"{content} {keyword} {category}"
    score = 0.0
    score += min(sum(1 for word in AI_WORDS if word.lower() in haystack.lower()) * 0.15, 0.6)
    score += min(sum(1 for word in RUMOR_WORDS if word.lower() in haystack.lower()) * 0.1, 0.4)
    return f"{min(score, 1.0):.3f}"


def make_item(index: int, source_type: str, row: dict[str, str], dataset_source: str = "") -> dict[str, str]:
    title = text(row, "topic_title", "title")
    content = text(row, "claim_text", "content", "intro", "representative_posts", "source_detail_text")
    claim = text(row, "claim_text") or title or content[:120]
    platform = text(row, "platform", "site") or ("微博" if source_type.startswith("weibo") else "")
    author = text(row, "author", "author_name", "host")
    label = text(row, "label", "suggested_label")
    keyword = text(row, "keyword")
    category = text(row, "category", "topic_category")
    stance = infer_stance(label, f"{title} {claim} {content}")
    return {
        "evidence_id": f"ev_{index:07d}",
        "source_type": source_type,
        "dataset_source": dataset_source or text(row, "dataset_source"),
        "platform": platform,
        "author": author,
        "title": title,
        "claim_text": claim,
        "content": content,
        "url": text(row, "topic_url", "post_url", "url", "event_key"),
        "label": label,
        "stance": stance,
        "credibility": infer_credibility(source_type, platform, label),
        "publish_time": text(row, "publish_time"),
        "check_time": text(row, "check_time"),
        "keyword": keyword,
        "category": category,
        "read_count": number(row, "read_count"),
        "discuss_count": number(row, "discuss_count"),
        "interact_count": number(row, "interact_count"),
        "original_count": number(row, "original_count"),
        "post_count": number(row, "post_count"),
        "like_count": number(row, "like_count") or number(row, "like_count_sum"),
        "comment_count": number(row, "comment_count") or number(row, "comment_count_sum"),
        "repost_count": number(row, "repost_count") or number(row, "repost_count_sum"),
        "ai_signal_score": ai_signal_score(f"{title} {claim} {content}", keyword, category),
        "crawled_at": text(row, "crawled_at"),
    }


def build_items() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    index = 1

    merged = read_csv(ROOT / "merged_ai_rumor_topic_detail.csv")
    for row in merged:
        source = row.get("dataset_source") or ""
        source_type = "weibo_topic" if source == "weibo" else "factcheck_article"
        item = make_item(index, source_type, row, source)
        if item["title"] or item["content"] or item["claim_text"]:
            rows.append(item)
            index += 1

    posts = read_csv(ROOT / "weibo_ai_topic_crawler" / "output" / "topic_posts.csv")
    seen_post_keys = set()
    for row in posts:
        key = "|".join([row.get("post_url", ""), row.get("author_name", ""), row.get("content", ""), row.get("publish_time", "")])
        if key in seen_post_keys:
            continue
        seen_post_keys.add(key)
        item = make_item(index, "weibo_post", row, "weibo")
        if len(item["content"]) >= 12:
            rows.append(item)
            index += 1

    review_rows = read_csv(ROOT / "ai_rumor_model" / "output_event_review_from_weibo" / "ai_rumor_event_review_dataset.csv")
    for row in review_rows:
        item = make_item(index, "review_event", row, "weibo_review")
        if item["claim_text"] or item["title"]:
            rows.append(item)
            index += 1

    return rows


def write_summary(rows: list[dict[str, str]]) -> None:
    counters = Counter((row["source_type"], row["platform"], row["stance"], row["credibility"]) for row in rows)
    with SUMMARY_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["source_type", "platform", "stance", "credibility", "count"])
        writer.writeheader()
        for (source_type, platform, stance, cred), count in sorted(counters.items()):
            writer.writerow(
                {
                    "source_type": source_type,
                    "platform": platform,
                    "stance": stance,
                    "credibility": cred,
                    "count": count,
                }
            )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = build_items()
    with EVIDENCE_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    write_summary(rows)
    summary = {
        "evidence_items": str(EVIDENCE_CSV),
        "summary": str(SUMMARY_CSV),
        "rows": len(rows),
        "source_type_counts": dict(Counter(row["source_type"] for row in rows)),
        "stance_counts": dict(Counter(row["stance"] for row in rows)),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
