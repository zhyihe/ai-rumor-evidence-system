from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from typing import Any
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from rumor_system.web_scraper import ARTICLE_SELECTORS, USER_AGENT, normalized_host, scrape_article


DEFAULT_SEARCH_DOMAINS = [
    "m.weibo.cn",
    "weibo.com",
    "news.sina.com.cn",
    "new.qq.com",
    "www.thepaper.cn",
    "www.163.com",
    "www.sohu.com",
    "news.ifeng.com",
    "www.guancha.cn",
    "news.cctv.com",
    "www.news.cn",
    "www.gov.cn",
    "www.chinanews.com.cn",
    "www.people.com.cn",
    "www.ce.cn",
    "news.yunnan.cn",
    "news.ynet.com",
    "china.com.cn",
    "gmw.cn",
    "cnr.cn",
    "cri.cn",
    "youth.cn",
    "mp.weixin.qq.com",
    "mygopen.com",
    "taiwanfactcheck.org.tw",
    "factcheck.afp.com",
    "factchecklab.org",
]

STOPWORDS = {
    "一个",
    "一些",
    "这个",
    "那个",
    "近日",
    "目前",
    "相关",
    "消息",
    "新闻",
    "视频",
    "图片",
    "官方",
    "表示",
    "发布",
    "称",
    "记者",
    "中国",
}


@dataclass(frozen=True)
class SpreadSearchResult:
    title: str
    url: str
    platform: str
    snippet: str
    similarity: float
    source: str = "bing"
    crawlable: bool = False
    publish_time: str = ""
    publish_ts: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def search_spread(
    title: str,
    content: str = "",
    platforms: list[str] | None = None,
    limit: int = 10,
    timeout: int = 10,
) -> dict[str, Any]:
    queries = build_queries(title, content)
    if not queries:
        raise ValueError("缺少可用于传播查询的标题或正文关键词。")

    domains = normalize_domains(platforms) if platforms else DEFAULT_SEARCH_DOMAINS
    raw_results: list[SpreadSearchResult] = []
    seen: set[str] = set()
    for query in queries:
        search_queries = [query]
        if platforms:
            search_queries.extend(f"{query} site:{domain}" for domain in domains[:8])
        for search_query in search_queries:
            for item in search_web(search_query, timeout=timeout):
                clean_url = canonical_url(item["url"])
                if not clean_url or clean_url in seen:
                    continue
                seen.add(clean_url)
                host = normalized_host(clean_url)
                if platforms and not host_matches_domains(host, domains):
                    continue
                text = f"{item['title']} {item['snippet']}"
                score = similarity_score(f"{title} {content[:500]}", text)
                if score < 0.05 or is_bad_search_result(item["title"], clean_url):
                    continue
                crawlable = is_supported_host(host)
                if crawlable and len(raw_results) < max(5, limit):
                    score = max(score, crawled_similarity_score(f"{title} {content[:800]}", clean_url, timeout=min(timeout, 8)))
                publish_time, publish_ts = parse_search_time(item.get("snippet", ""))
                raw_results.append(
                    SpreadSearchResult(
                        title=item["title"],
                        url=clean_url,
                        platform=host,
                        snippet=item["snippet"],
                        similarity=score,
                        source=item.get("source", "search"),
                        crawlable=crawlable,
                        publish_time=publish_time,
                        publish_ts=publish_ts,
                    )
                )
                if len(raw_results) >= limit * 3:
                    break
            if len(raw_results) >= limit * 3:
                break
        if len(raw_results) >= limit * 3:
            break

    results = sorted(raw_results, key=lambda item: item.similarity, reverse=True)[:limit]
    return {
        "query": queries[0],
        "queries": queries,
        "searched_domains": domains,
        "count": len(results),
        "timeline": [item.to_dict() for item in sorted(results, key=lambda item: item.publish_ts or 9_999_999_999)],
        "results": [item.to_dict() for item in results],
    }


def build_query(title: str, content: str) -> str:
    queries = build_queries(title, content)
    return queries[0] if queries else ""


def build_queries(title: str, content: str) -> list[str]:
    title = normalize_text(title)
    candidates: list[str] = []
    if len(title) >= 8:
        candidates.append(title[:80])
        loose_title = normalize_text(re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+", " ", title))
        if loose_title and loose_title != title:
            candidates.append(loose_title[:80])
    keywords = extract_keywords(f"{title} {content}")
    if keywords:
        compact_keywords = [word[:12] for word in keywords if len(word) >= 2]
        candidates.append(" ".join(compact_keywords[:6]))
        candidates.append(" ".join(compact_keywords[:4]))
    return dedupe_queries(candidates)


def extract_keywords(text: str) -> list[str]:
    words = re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9]{3,}", text)
    scored: dict[str, int] = {}
    for word in words:
        if word in STOPWORDS:
            continue
        scored[word] = scored.get(word, 0) + len(word)
    return [word for word, _ in sorted(scored.items(), key=lambda item: item[1], reverse=True)]


def search_bing(query: str, timeout: int) -> list[dict[str, str]]:
    url = f"https://cn.bing.com/search?q={quote_plus(query)}&setlang=zh-CN&cc=cn"
    response = requests.get(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for node in soup.select("li.b_algo")[:12]:
        link = node.select_one("h2 a")
        if not link or not link.get("href"):
            continue
        title = normalize_text(link.get_text(" ", strip=True))
        snippet_node = node.select_one(".b_caption p") or node.select_one("p")
        snippet = normalize_text(snippet_node.get_text(" ", strip=True) if snippet_node else "")
        if title:
            results.append({"title": title, "url": str(link["href"]), "snippet": snippet, "source": "bing"})
    return results


def search_duckduckgo(query: str, timeout: int) -> list[dict[str, str]]:
    response = requests.post(
        "https://html.duckduckgo.com/html/",
        data={"q": query},
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for node in soup.select(".result")[:12]:
        link = node.select_one(".result__a")
        if not link or not link.get("href"):
            continue
        title = normalize_text(link.get_text(" ", strip=True))
        snippet_node = node.select_one(".result__snippet")
        snippet = normalize_text(snippet_node.get_text(" ", strip=True) if snippet_node else "")
        if title:
            results.append({"title": title, "url": str(link["href"]), "snippet": snippet, "source": "duckduckgo"})
    return results


def search_sogou(query: str, timeout: int) -> list[dict[str, str]]:
    response = requests.get(
        f"https://www.sogou.com/web?query={quote_plus(query)}",
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for node in soup.select(".vrwrap")[:12]:
        if "middle-better-hintBox" in (node.get("class") or []):
            continue
        link = node.select_one("h3 a")
        if not link or not link.get("href"):
            continue
        title = normalize_text(link.get_text(" ", strip=True))
        url = resolve_sogou_url(urljoin("https://www.sogou.com", str(link["href"])), timeout=min(timeout, 6))
        snippet = normalize_text(node.get_text(" ", strip=True))
        if title and url:
            results.append({"title": title, "url": url, "snippet": snippet, "source": "sogou"})
    return results


def search_web(query: str, timeout: int) -> list[dict[str, str]]:
    merged: list[dict[str, str]] = []
    for searcher in [search_bing, search_sogou, search_duckduckgo]:
        try:
            merged.extend(searcher(query, timeout))
        except Exception:
            continue
    return merged


def canonical_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.netloc.endswith("bing.com") and parsed.path.startswith("/ck/a"):
        values = parse_qs(parsed.query)
        for key in ["u", "url"]:
            if values.get(key):
                return values[key][0]
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        values = parse_qs(parsed.query)
        if values.get("uddg"):
            return values["uddg"][0]
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return url


def resolve_sogou_url(url: str, timeout: int = 6) -> str:
    parsed = urlparse(url)
    if not parsed.netloc.endswith("sogou.com") or not parsed.path.startswith("/link"):
        return canonical_url(url)
    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9", "Accept-Encoding": "gzip, deflate"},
            timeout=timeout,
            allow_redirects=True,
        )
        return canonical_url(response.url)
    except Exception:
        return ""


def normalize_domains(platforms: list[str]) -> list[str]:
    domains = []
    for item in platforms:
        clean = item.strip().lower()
        if not clean:
            continue
        if clean.startswith("http"):
            clean = normalized_host(clean)
        domains.append(clean[4:] if clean.startswith("www.") else clean)
    return domains[:20] or DEFAULT_SEARCH_DOMAINS


def host_matches_domains(host: str, domains: list[str]) -> bool:
    clean_host = host[4:] if host.startswith("www.") else host
    for domain in domains:
        clean_domain = domain[4:] if domain.startswith("www.") else domain
        if clean_host == clean_domain or clean_host.endswith("." + clean_domain):
            return True
    return False


def is_supported_host(host: str) -> bool:
    return any(host == domain or host.endswith("." + domain) for domain in ARTICLE_SELECTORS) or host in {"m.weibo.cn", "weibo.com"}


def crawled_similarity_score(source: str, url: str, timeout: int = 8) -> float:
    try:
        article = scrape_article(url, timeout=timeout)
    except Exception:
        return 0.0
    return similarity_score(source, f"{article.title} {article.content[:1000]}")


def parse_search_time(text: str) -> tuple[str, float]:
    clean = normalize_text(text)
    now = datetime.now()
    match = re.search(r"(\d+)\s*分钟之前", clean)
    if match:
        dt = now - timedelta(minutes=int(match.group(1)))
        return format_time(dt), dt.timestamp()
    match = re.search(r"(\d+)\s*小时之前", clean)
    if match:
        dt = now - timedelta(hours=int(match.group(1)))
        return format_time(dt), dt.timestamp()
    match = re.search(r"(\d+)\s*天前", clean)
    if match:
        dt = now - timedelta(days=int(match.group(1)))
        return format_time(dt), dt.timestamp()
    match = re.search(r"(20\d{2})[-年/](\d{1,2})[-月/](\d{1,2})", clean)
    if match:
        year, month, day = (int(part) for part in match.groups())
        dt = datetime(year, month, day)
        return format_time(dt), dt.timestamp()
    match = re.search(r"(\d{1,2})月(\d{1,2})日", clean)
    if match:
        month, day = (int(part) for part in match.groups())
        dt = datetime(now.year, month, day)
        if dt > now + timedelta(days=1):
            dt = datetime(now.year - 1, month, day)
        return format_time(dt), dt.timestamp()
    return "", 0.0


def format_time(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")


def similarity_score(source: str, candidate: str) -> float:
    source_clean = normalize_text(source)
    candidate_clean = normalize_text(candidate)
    if not source_clean or not candidate_clean:
        return 0.0
    seq = SequenceMatcher(None, source_clean[:500], candidate_clean[:500]).ratio()
    source_tokens = set(extract_keywords(source_clean)[:20])
    candidate_tokens = set(extract_keywords(candidate_clean)[:20])
    overlap = len(source_tokens & candidate_tokens) / max(1, len(source_tokens | candidate_tokens))
    return round(min(1.0, seq * 0.45 + overlap * 0.55), 4)


def is_bad_search_result(title: str, url: str) -> bool:
    text = f"{title} {url}".lower()
    bad = ["sina visitor system", "登录 - 微博", "login", "passport", "用户登录", "安全验证", "captcha"]
    return any(token.lower() in text for token in bad)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def dedupe_queries(values: list[str]) -> list[str]:
    queries = []
    seen = set()
    for value in values:
        clean = normalize_text(value)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        queries.append(clean)
    return queries


def chunked(values: list[str], size: int) -> list[list[str]]:
    return [values[index : index + size] for index in range(0, len(values), size)]
