from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote, urljoin


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_rumor_evidence_system.evidence_service import cosine, extract_core_facts, ngrams  # noqa: E402
from ai_rumor_evidence_system.weibo_authority_search import (  # noqa: E402
    REFUTE_WORDS,
    SUPPORT_WORDS,
    clean_text,
    contains_any,
    extract_subject_terms,
    has_subject_match,
    now_text,
    safe_attr,
    safe_filename,
    safe_inner_text,
)


DEFAULT_USER_DATA_DIR = ROOT / "douyin_user_data"
DEFAULT_OUTPUT_DIR = ROOT / "ai_rumor_evidence_system" / "output"
DEFAULT_DEBUG_DIR = DEFAULT_OUTPUT_DIR / "douyin_debug"
SEARCH_URL = "https://www.douyin.com/search/{query}?type=general"
PAGE_TIMEOUT_MS = 35_000

BLOCK_WORDS = ["验证码", "安全验证", "访问异常", "系统检测", "请稍后再试", "verify", "captcha"]
LOGIN_WORDS = ["登录后即可搜索", "扫码登录", "验证码登录", "密码登录", "登录即代表同意"]
NO_RESULT_WORDS = ["暂无搜索结果", "未找到相关结果", "没有找到"]
OFFICIAL_WORDS = ["官方", "发布", "公安", "警方", "法院", "检察", "卫健委", "教育局", "应急", "消防", "工作室", "央视", "人民日报", "新华社"]


@dataclass
class DouyinSearchResult:
    search_query: str
    author: str
    title: str
    content: str
    url: str
    stats_text: str
    subject_match: bool
    similarity: float
    stance: str
    official_likelihood: float
    authority_score: float
    crawled_at: str


def body_text(page, limit: int = 1400) -> str:
    try:
        return clean_text(page.locator("body").inner_text(timeout=3000))[:limit]
    except Exception:
        return ""


def infer_stance(text: str) -> str:
    if contains_any(text, REFUTE_WORDS):
        return "platform_refute"
    if contains_any(text, SUPPORT_WORDS):
        return "platform_support"
    return "mention"


def official_likelihood(author: str, title: str, content: str, subject_match: bool) -> float:
    text = f"{author} {title} {content}"
    score = 0.0
    if contains_any(author, OFFICIAL_WORDS):
        score += 0.55
    elif contains_any(text, OFFICIAL_WORDS):
        score += 0.15
    if subject_match and contains_any(author, OFFICIAL_WORDS):
        score += 0.20
    if not subject_match:
        score = min(score, 0.10)
    return max(0.0, min(1.0, score))


def authority_score(similarity: float, stance: str, official_score: float, subject_match: bool) -> float:
    score = 0.45 * official_score + 0.35 * similarity
    if stance in {"platform_refute", "platform_support"} and official_score >= 0.45 and subject_match:
        score += 0.20
    return round(max(0.0, min(1.0, score)), 4)


def generate_douyin_queries(text: str, max_queries: int = 8) -> dict:
    facts = extract_core_facts(text)
    subjects = facts.get("subjects") or []
    claims = facts.get("claim_sentences") or [text]
    first_subject = str(subjects[0]) if subjects else ""
    short_claim = clean_text(str(claims[0]))[:36]

    queries: list[str] = []
    if first_subject:
        for suffix in ["辟谣", "声明", "回应", "官方"]:
            queries.append(clean_text(f"{first_subject} {suffix}"))
    for suffix in ["辟谣", "声明", "通报", "回应"]:
        queries.append(clean_text(f"{short_claim} {suffix}"))
    queries.append(short_claim)

    deduped: list[str] = []
    for query in queries:
        if query and query not in deduped:
            deduped.append(query)
    return {"facts": facts, "queries": deduped[:max_queries]}


def block_heavy_resources(route) -> None:
    request = route.request
    if request.resource_type in {"image", "media", "font"}:
        route.abort()
    else:
        route.continue_()


def diagnose_page(page) -> dict[str, str]:
    text = body_text(page, limit=2000)
    title = page.title()
    card_count = "0"
    try:
        card_count = str(
            page.locator(
                "a[href*='/video/'], div[data-e2e*='search'], div[data-e2e*='feed'], li:has(a[href*='/video/'])"
            ).count()
        )
    except Exception:
        pass

    if contains_any(f"{title} {text}", BLOCK_WORDS):
        status = "blocked_or_captcha"
    elif (contains_any(text, LOGIN_WORDS) or ("登录" in text and "综合" in text and "视频" in text)) and int(card_count or "0") <= 1:
        status = "login_required"
    elif contains_any(text, NO_RESULT_WORDS):
        status = "no_result"
    elif int(card_count or "0") > 1:
        status = "ok"
    else:
        status = "unknown"
    return {
        "status": status,
        "url": page.url,
        "title": title,
        "card_count": card_count,
        "body_head": text[:600],
    }


def save_debug_snapshot(page, debug_dir: Path, name: str) -> dict[str, str]:
    debug_dir.mkdir(parents=True, exist_ok=True)
    base = safe_filename(name)
    html_path = debug_dir / f"{base}.html"
    png_path = debug_dir / f"{base}.png"
    try:
        html_path.write_text(page.content(), encoding="utf-8-sig")
    except Exception:
        html_path = Path("")
    try:
        page.screenshot(path=str(png_path), full_page=True)
    except Exception:
        png_path = Path("")
    return {
        "debug_html": str(html_path) if str(html_path) else "",
        "debug_screenshot": str(png_path) if str(png_path) else "",
    }


def open_douyin_search_page(page, url: str, timeout_ms: int = PAGE_TIMEOUT_MS) -> dict[str, str]:
    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_timeout(4500)
    for _ in range(2):
        page.mouse.wheel(0, 1000)
        page.wait_for_timeout(800)
    return diagnose_page(page)


def extract_video_card(card) -> tuple[str, str, str, str, str]:
    text = safe_inner_text(card, timeout=1200)
    href = safe_attr(card.locator("a[href*='/video/']").first, "href", timeout=1000)
    url = urljoin("https://www.douyin.com", href) if href else ""
    author = ""
    author_match = re.search(r"@([^\s|｜·]{2,30})", text)
    if author_match:
        author = author_match.group(1)
    title = ""
    title_parts = [part.strip() for part in re.split(r"\s+\|\s+|@", text) if part.strip()]
    if title_parts:
        title = title_parts[0][:120]
    stats = " ".join(re.findall(r"\d+(?:\.\d+)?[万亿]?", text)[:6])
    return title, text, author, stats, url


def parse_search_page(page, original_text: str, search_query: str, limit: int) -> list[DouyinSearchResult]:
    query_tokens = ngrams(original_text)
    subject_terms = extract_subject_terms(original_text, search_query)
    results: list[DouyinSearchResult] = []
    cards = page.locator("li:has(a[href*='/video/']), div:has(a[href*='/video/'])").all()
    seen_texts: set[str] = set()
    for card in cards:
        title, content, author, stats, url = extract_video_card(card)
        merged = clean_text(f"{title} {content}")
        if len(merged) < 8 or merged[:120] in seen_texts:
            continue
        seen_texts.add(merged[:120])
        similarity = cosine(query_tokens, ngrams(merged))
        subject_match = has_subject_match(author, merged, subject_terms)
        stance = infer_stance(merged)
        official_score = official_likelihood(author, title, content, subject_match)
        results.append(
            DouyinSearchResult(
                search_query=search_query,
                author=author,
                title=title,
                content=content,
                url=url,
                stats_text=stats,
                subject_match=subject_match,
                similarity=round(similarity, 4),
                stance=stance,
                official_likelihood=round(official_score, 4),
                authority_score=authority_score(similarity, stance, official_score, subject_match),
                crawled_at=now_text(),
            )
        )
        if len(results) >= limit:
            break
    results.sort(key=lambda item: item.authority_score, reverse=True)
    return results


def run_douyin_search(
    text: str,
    *,
    max_queries: int = 4,
    max_results_per_query: int = 6,
    user_data_dir: Path = DEFAULT_USER_DATA_DIR,
    headed: bool = False,
    delay: float = 2.0,
    save_debug: bool = False,
    debug_dir: Path = DEFAULT_DEBUG_DIR,
    load_media: bool = False,
    timeout_ms: int = PAGE_TIMEOUT_MS,
) -> dict:
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    from playwright.sync_api import sync_playwright

    query_plan = generate_douyin_queries(text, max_queries=max_queries)
    all_results: list[DouyinSearchResult] = []
    failures: list[dict[str, str]] = []
    query_statuses: list[dict[str, str]] = []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=not headed,
            viewport={"width": 1440, "height": 1000},
            locale="zh-CN",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
        )
        if not load_media:
            context.route("**/*", block_heavy_resources)
        page = context.pages[0] if context.pages else context.new_page()
        for query in query_plan["queries"]:
            url = SEARCH_URL.format(query=quote(query, safe=""))
            try:
                status = open_douyin_search_page(page, url, timeout_ms=timeout_ms)
                query_statuses.append(
                    {
                        "query": query,
                        "status": status.get("status", ""),
                        "card_count": status.get("card_count", ""),
                        "url": status.get("url", ""),
                        "title": status.get("title", ""),
                    }
                )
                if status.get("status") in {"blocked_or_captcha", "login_required"}:
                    debug_paths = save_debug_snapshot(page, debug_dir, f"{query}_{status.get('status')}") if save_debug else {}
                    failures.append(
                        {
                            "query": query,
                            "reason": status.get("status", ""),
                            "body_head": status.get("body_head", ""),
                            **debug_paths,
                        }
                    )
                    break
                results = parse_search_page(page, text, query, limit=max_results_per_query)
                all_results.extend(results)
                if not results and save_debug:
                    debug_paths = save_debug_snapshot(page, debug_dir, f"{query}_empty")
                    failures.append(
                        {
                            "query": query,
                            "reason": status.get("status", "empty"),
                            "body_head": status.get("body_head", ""),
                            **debug_paths,
                        }
                    )
            except PlaywrightTimeoutError:
                failures.append({"query": query, "reason": "timeout"})
            except Exception as exc:
                failures.append({"query": query, "reason": str(exc)[:250]})
            time.sleep(delay)
        context.close()

    deduped: dict[tuple[str, str, str], DouyinSearchResult] = {}
    for item in all_results:
        key = (item.url, item.author, item.content[:80])
        old = deduped.get(key)
        if old is None or item.authority_score > old.authority_score:
            deduped[key] = item
    final_results = sorted(deduped.values(), key=lambda item: item.authority_score, reverse=True)
    return {
        "platform": "douyin",
        "input_text": text,
        "query_plan": query_plan,
        "results": [asdict(item) for item in final_results],
        "failures": failures,
        "query_statuses": query_statuses,
        "summary": summarize_results(final_results, failures),
    }


def summarize_results(results: list[DouyinSearchResult], failures: list[dict]) -> dict:
    if not results:
        if any(item.get("reason") == "login_required" for item in failures):
            return {
                "best_stance": "login_required",
                "best_authority_score": 0.0,
                "message": "抖音搜索页需要登录后查看更多结果；请使用 --headed 手动登录后再测试，系统不会绕过登录限制。",
            }
        if any(item.get("reason") == "blocked_or_captcha" for item in failures):
            return {
                "best_stance": "platform_blocked",
                "best_authority_score": 0.0,
                "message": "抖音搜索页出现验证或访问限制；已记录失败原因和调试文件。",
            }
        return {
            "best_stance": "no_result",
            "best_authority_score": 0.0,
            "message": "未抓取到可比较的抖音搜索结果。",
        }
    best = results[0]
    return {
        "best_stance": best.stance if best.authority_score >= 0.45 else "uncertain",
        "best_authority_score": best.authority_score,
        "message": "已抓取到抖音搜索结果；抖音以视频内容和账号转述为主，通常作为传播线索或辅助证据。",
    }


def check_douyin_access(
    *,
    user_data_dir: Path = DEFAULT_USER_DATA_DIR,
    headed: bool = False,
    save_debug: bool = False,
    debug_dir: Path = DEFAULT_DEBUG_DIR,
    load_media: bool = False,
    timeout_ms: int = PAGE_TIMEOUT_MS,
) -> dict:
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    from playwright.sync_api import sync_playwright

    url = SEARCH_URL.format(query=quote("AI谣言", safe=""))
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            headless=not headed,
            viewport={"width": 1440, "height": 1000},
            locale="zh-CN",
        )
        if not load_media:
            context.route("**/*", block_heavy_resources)
        page = context.pages[0] if context.pages else context.new_page()
        try:
            status = open_douyin_search_page(page, url, timeout_ms=timeout_ms)
            debug_paths = save_debug_snapshot(page, debug_dir, "login_check") if save_debug else {}
            result = {"ok": status.get("status") == "ok", **status, **debug_paths}
        except PlaywrightTimeoutError:
            result = {"ok": False, "status": "timeout", "url": url}
        except Exception as exc:
            result = {"ok": False, "status": "error", "url": url, "reason": str(exc)[:300]}
        context.close()
    return result


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "search_query",
        "author",
        "title",
        "content",
        "url",
        "stats_text",
        "subject_match",
        "similarity",
        "stance",
        "official_likelihood",
        "authority_score",
        "crawled_at",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test Douyin search for claim evidence.")
    parser.add_argument("--text", default="")
    parser.add_argument("--max-queries", type=int, default=4)
    parser.add_argument("--max-results-per-query", type=int, default=6)
    parser.add_argument("--user-data-dir", type=Path, default=DEFAULT_USER_DATA_DIR)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--delay", type=float, default=2.0)
    parser.add_argument("--timeout-ms", type=int, default=PAGE_TIMEOUT_MS)
    parser.add_argument("--login-check", action="store_true")
    parser.add_argument("--save-debug", action="store_true")
    parser.add_argument("--debug-dir", type=Path, default=DEFAULT_DEBUG_DIR)
    parser.add_argument("--load-media", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUTPUT_DIR / "douyin_authority_results.json")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUTPUT_DIR / "douyin_authority_results.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.login_check:
        print(
            json.dumps(
                check_douyin_access(
                    user_data_dir=args.user_data_dir,
                    headed=args.headed,
                    save_debug=args.save_debug,
                    debug_dir=args.debug_dir,
                    load_media=args.load_media,
                    timeout_ms=args.timeout_ms,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if not args.text.strip():
        raise SystemExit("--text is required unless --login-check is used.")
    if args.dry_run:
        print(json.dumps(generate_douyin_queries(args.text, max_queries=args.max_queries), ensure_ascii=False, indent=2))
        return

    result = run_douyin_search(
        args.text,
        max_queries=args.max_queries,
        max_results_per_query=args.max_results_per_query,
        user_data_dir=args.user_data_dir,
        headed=args.headed,
        delay=args.delay,
        save_debug=args.save_debug,
        debug_dir=args.debug_dir,
        load_media=args.load_media,
        timeout_ms=args.timeout_ms,
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    write_csv(args.out_csv, result["results"])
    print(
        json.dumps(
            {
                "platform": "douyin",
                "query_count": len(result["query_plan"]["queries"]),
                "result_count": len(result["results"]),
                "summary": result["summary"],
                "out_json": str(args.out_json),
                "out_csv": str(args.out_csv),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
