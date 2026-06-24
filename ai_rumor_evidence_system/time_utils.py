from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any


RELATIVE_DAY_OFFSETS = {
    "今天": 0,
    "今日": 0,
    "当天": 0,
    "昨日": -1,
    "昨天": -1,
    "前天": -2,
    "明天": 1,
    "明日": 1,
    "后天": 2,
}

RECENT_WORDS = ["近日", "最近", "近期", "这两天", "这几天", "刚刚", "今晚", "今早", "今天凌晨", "昨晚"]
FUTURE_WORDS = ["明天", "明日", "后天", "今晚", "下周", "下月", "下个月", "明年", "即将", "马上", "开始", "起"]
PAST_WORDS = ["去年", "前年", "上月", "上个月", "上周", "此前", "曾经", "旧闻", "多年前"]
MONTH_WORDS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


@dataclass
class TimeMention:
    raw: str
    normalized: str
    granularity: str
    relation: str
    recency_days: int | None = None


def _safe_date(year: int, month: int, day: int = 1) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _relation(target: date, today: date, granularity: str) -> tuple[str, int | None]:
    delta = (target - today).days
    if granularity == "month":
        month_delta = (target.year - today.year) * 12 + (target.month - today.month)
        if month_delta < 0:
            return "past", delta
        if month_delta == 0:
            return "current", delta
        return "future", delta
    if delta < 0:
        return "past", delta
    if delta == 0:
        return "current", delta
    return "future", delta


def _append_unique(items: list[TimeMention], mention: TimeMention) -> None:
    key = (mention.raw, mention.normalized, mention.granularity)
    if not any((item.raw, item.normalized, item.granularity) == key for item in items):
        items.append(mention)


def extract_time_context(text: str, today: date | None = None) -> dict[str, Any]:
    """Extract Chinese time expressions for claim verification.

    This is intentionally rule-based and transparent. It favors common rumor
    wording such as "今年3月", "明天起", "2026年", "近日", and "去年".
    """
    today = today or date.today()
    clean = re.sub(r"\s+", "", text or "")
    mentions: list[TimeMention] = []

    for raw, offset in RELATIVE_DAY_OFFSETS.items():
        if raw in clean:
            target = today + timedelta(days=offset)
            relation, recency_days = _relation(target, today, "day")
            _append_unique(mentions, TimeMention(raw, target.isoformat(), "day", relation, recency_days))

    for raw in RECENT_WORDS:
        if raw in clean:
            _append_unique(mentions, TimeMention(raw, today.isoformat(), "recent", "recent", 0))

    for raw in FUTURE_WORDS:
        if raw in clean and raw not in RELATIVE_DAY_OFFSETS:
            _append_unique(mentions, TimeMention(raw, raw, "relative", "future", None))

    for raw in PAST_WORDS:
        if raw in clean:
            _append_unique(mentions, TimeMention(raw, raw, "relative", "past", None))

    for match in re.finditer(r"(20\d{2})年(\d{1,2})月(\d{1,2})日", clean):
        year, month, day = map(int, match.groups())
        target = _safe_date(year, month, day)
        if target:
            relation, recency_days = _relation(target, today, "day")
            _append_unique(mentions, TimeMention(match.group(0), target.isoformat(), "day", relation, recency_days))

    for match in re.finditer(r"(?<!\d)(\d{1,2})月(\d{1,2})日", clean):
        month, day = map(int, match.groups())
        target = _safe_date(today.year, month, day)
        if target:
            relation, recency_days = _relation(target, today, "day")
            _append_unique(mentions, TimeMention(match.group(0), target.isoformat(), "day", relation, recency_days))

    for match in re.finditer(r"(20\d{2})年(\d{1,2})月", clean):
        year, month = map(int, match.groups())
        target = _safe_date(year, month, 1)
        if target:
            relation, recency_days = _relation(target, today, "month")
            _append_unique(mentions, TimeMention(match.group(0), f"{year:04d}-{month:02d}", "month", relation, recency_days))

    for match in re.finditer(r"(今年|明年|去年)(\d{1,2}|[一二三四五六七八九十])月", clean):
        prefix, month_text = match.groups()
        year = today.year + (1 if prefix == "明年" else -1 if prefix == "去年" else 0)
        month = int(month_text) if month_text.isdigit() else MONTH_WORDS.get(month_text, 0)
        target = _safe_date(year, month, 1)
        if target:
            relation, recency_days = _relation(target, today, "month")
            _append_unique(mentions, TimeMention(match.group(0), f"{year:04d}-{month:02d}", "month", relation, recency_days))

    for match in re.finditer(r"(20\d{2})年", clean):
        year = int(match.group(1))
        target = _safe_date(year, 1, 1)
        if target:
            if year < today.year:
                relation = "past"
            elif year == today.year:
                relation = "current"
            else:
                relation = "future"
            _append_unique(mentions, TimeMention(match.group(0), f"{year:04d}", "year", relation, None))

    raw_times = [item.raw for item in mentions]
    normalized_times = [item.normalized for item in mentions]
    relations = sorted({item.relation for item in mentions})
    has_recent = any(item.relation in {"recent", "current"} or (item.recency_days is not None and abs(item.recency_days) <= 14) for item in mentions)
    has_future = any(item.relation == "future" for item in mentions)
    has_past = any(item.relation == "past" for item in mentions)
    has_specific = any(item.granularity in {"day", "month", "year"} for item in mentions)

    query_terms: list[str] = []
    for item in mentions:
        if item.raw not in query_terms:
            query_terms.append(item.raw)
        if item.normalized and item.normalized not in query_terms and item.granularity in {"day", "month", "year"}:
            query_terms.append(item.normalized)

    return {
        "today": today.isoformat(),
        "raw_times": raw_times,
        "normalized_times": normalized_times,
        "mentions": [asdict(item) for item in mentions],
        "relations": relations,
        "has_recent_or_current": has_recent,
        "has_future": has_future,
        "has_past": has_past,
        "has_specific_time": has_specific,
        "query_terms": query_terms[:8],
    }

