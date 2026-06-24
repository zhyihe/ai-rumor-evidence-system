from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import pandas as pd


UNCATEGORIZED = "综合热议"
_NEWS_CACHE: dict[Path, tuple[int, int, pd.DataFrame]] = {}
PLATFORM_DOMAINS = {
    "微博": ("weibo.com", "weibo.cn", "m.weibo.cn", "sinaimg.cn"),
    "新浪": ("sina.com.cn", "sina.cn"),
    "腾讯": ("qq.com",),
    "腾讯新闻较真平台": ("qq.com", "fact.qq.com"),
    "网易": ("163.com",),
    "搜狐": ("sohu.com",),
    "凤凰": ("ifeng.com",),
    "界面": ("jiemian.com",),
    "百家号": ("baijiahao.baidu.com", "mbd.baidu.com"),
    "China Daily": ("chinadaily.com.cn", "chinadaily.com"),
    "AFP Fact Check": ("factcheck.afp.com", "afp.com"),
    "HKU Annie Lab": ("annielab.org",),
    "Factcheck Lab": ("factchecklab.org",),
    "浸大事实查核": ("factcheck.hkbu.edu.hk",),
    "mygopen": ("mygopen.com",),
    "Taiwan FactCheck Center": ("taiwanfactcheck.org.tw", "tfc-taiwan.org.tw"),
}


@dataclass(frozen=True)
class RumorItem:
    news_id: str
    title: str
    content: str
    hashtag: str
    label: str
    platform: str
    publish_time: str
    url: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_news_frame(data_dir: Path) -> pd.DataFrame:
    path = data_dir / "news.csv"
    stat = path.stat()
    cache_key = path.resolve()
    cached = _NEWS_CACHE.get(cache_key)
    if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
        return cached[2].copy()

    frame = pd.read_csv(path, dtype=str).fillna("")
    frame["hashtag"] = frame["hashtag"].replace("", UNCATEGORIZED)
    _NEWS_CACHE[cache_key] = (stat.st_mtime_ns, stat.st_size, frame)
    return frame.copy()


def load_rumors(data_dir: Path, category: str | None = None, limit: int = 30, page: int = 1) -> list[RumorItem]:
    frame = load_news_frame(data_dir)
    frame = frame[frame["label"].isin(["事实", "谣言", "尚无定论"])].copy()
    if category and category != "全部":
        frame = frame[frame["hashtag"] == category]
    frame = frame.sort_values(["publish_time", "news_id"], ascending=[False, False], na_position="last")
    safe_limit = max(1, min(limit, 100))
    safe_page = max(1, page)
    start = (safe_page - 1) * safe_limit
    rows = frame.iloc[start : start + safe_limit].to_dict(orient="records")
    return [
        RumorItem(
            news_id=str(row.get("news_id") or ""),
            title=title_from_row(row),
            content=str(row.get("content") or ""),
            hashtag=str(row.get("hashtag") or UNCATEGORIZED),
            label=str(row.get("label") or ""),
            platform=str(row.get("platform") or ""),
            publish_time=str(row.get("publish_time") or ""),
            url=url_from_row(row),
        )
        for row in rows
    ]


def load_trending_rumors(data_dir: Path, limit: int = 28) -> list[RumorItem]:
    frame = load_news_frame(data_dir)
    frame = frame[frame["label"] == "谣言"].copy()
    if frame.empty:
        return []
    counts = frame["hashtag"].value_counts().to_dict()
    frame["_category_hotness"] = frame["hashtag"].map(counts).fillna(0)
    frame = frame.sort_values(
        ["_category_hotness", "publish_time", "news_id"],
        ascending=[False, False, False],
        na_position="last",
    )
    rows = frame.head(max(1, min(limit, 80))).to_dict(orient="records")
    return [
        RumorItem(
            news_id=str(row.get("news_id") or ""),
            title=title_from_row(row),
            content=str(row.get("content") or ""),
            hashtag=str(row.get("hashtag") or UNCATEGORIZED),
            label=str(row.get("label") or ""),
            platform=str(row.get("platform") or ""),
            publish_time=str(row.get("publish_time") or ""),
            url=url_from_row(row),
        )
        for row in rows
    ]


def count_rumors(data_dir: Path, category: str | None = None) -> int:
    frame = load_news_frame(data_dir)
    frame = frame[frame["label"].isin(["事实", "谣言", "尚无定论"])]
    if category and category != "全部":
        frame = frame[frame["hashtag"] == category]
    return int(len(frame))


def list_rumor_categories(data_dir: Path) -> list[dict[str, Any]]:
    frame = load_news_frame(data_dir)
    frame = frame[frame["label"].isin(["事实", "谣言", "尚无定论"])]
    counts = frame["hashtag"].value_counts()
    categories = [{"name": "全部", "count": int(len(frame))}]
    categories.extend({"name": str(name), "count": int(count)} for name, count in counts.items())
    return categories


def find_news_by_url(data_dir: Path, url: str) -> RumorItem | None:
    target = normalize_url_for_match(url)
    if not target:
        return None
    frame = load_news_frame(data_dir)
    frame["_match_url"] = frame["url"].map(normalize_url_for_match)
    matches = frame[frame["_match_url"] == target]
    if matches.empty:
        return None
    row = matches.iloc[0].to_dict()
    return RumorItem(
        news_id=str(row.get("news_id") or ""),
        title=title_from_row(row),
        content=str(row.get("content") or ""),
        hashtag=str(row.get("hashtag") or UNCATEGORIZED),
        label=str(row.get("label") or ""),
        platform=str(row.get("platform") or ""),
        publish_time=str(row.get("publish_time") or ""),
        url=url_from_row(row),
    )


def title_from_row(row: dict[str, Any]) -> str:
    title = str(row.get("title") or "").strip()
    if title:
        return title
    content = str(row.get("content") or "").strip()
    if content:
        return content[:42]
    return "未命名谣言"


def url_from_row(row: dict[str, Any]) -> str:
    url = str(row.get("url") or "").strip()
    platform = str(row.get("platform") or "").strip()
    if not url or not platform_url_matches(platform, url):
        return ""
    return url


def platform_url_matches(platform: str, url: str) -> bool:
    expected = PLATFORM_DOMAINS.get(platform)
    if not expected:
        return True
    clean = str(url or "").strip()
    if not clean.startswith(("http://", "https://")):
        return False
    host = urlsplit(clean).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return any(host == domain or host.endswith("." + domain) for domain in expected)


def normalize_url_for_match(url: str) -> str:
    clean = str(url or "").strip()
    if not clean.startswith(("http://", "https://")):
        return ""
    parts = urlsplit(clean)
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parts.path.rstrip("/")
    return urlunsplit((scheme, netloc, path, parts.query, ""))
