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

from ai_rumor_evidence_system.evidence_service import (  # noqa: E402
    build_weibo_authority_plan,
    cosine,
    extract_core_facts,
    extract_claim_event_terms,
    infer_subject_type,
    ngrams,
)
from ai_rumor_evidence_system.subject_registry import match_subject_registry  # noqa: E402


DEFAULT_USER_DATA_DIR = ROOT / "weibo_ai_topic_crawler" / "user_data"
DEFAULT_OUTPUT_DIR = ROOT / "ai_rumor_evidence_system" / "output"
DEFAULT_DEBUG_DIR = DEFAULT_OUTPUT_DIR / "weibo_debug"
SEARCH_URL = "https://s.weibo.com/weibo?q={query}&page={page}"
PAGE_TIMEOUT_MS = 25_000

LOGIN_WORDS = ["登录", "扫码登录", "账号登录", "验证码", "请输入验证码"]
BLOCK_WORDS = ["访问异常", "系统检测到异常", "请稍后再试", "安全验证", "verify", "captcha"]
NO_RESULT_WORDS = ["抱歉，未找到相关结果", "未找到相关结果", "没有找到相关结果"]

REFUTE_WORDS = [
    "辟谣",
    "不实",
    "谣言",
    "假的",
    "虚假",
    "伪造",
    "网传不实",
    "并非事实",
    "无此事",
    "否认",
    "澄清",
]
SUPPORT_WORDS = [
    "属实",
    "确认",
    "证实",
    "通报",
    "公告",
    "声明",
    "发布",
    "回应",
]
OFFICIAL_AUTHOR_WORDS = [
    "官方",
    "工作室",
    "发布",
    "公安",
    "警方",
    "网警",
    "检察",
    "法院",
    "卫健委",
    "教育局",
    "应急",
    "消防",
    "气象",
    "市场监管",
    "央行",
    "人民银行",
    "金融监管",
    "金监",
    "证监会",
    "交易所",
    "上交所",
    "深交所",
    "北交所",
    "外汇局",
    "银行",
    "证券",
    "券商",
    "基金",
    "保险",
    "支付机构",
    "中国政府网",
    "教育部",
    "教育厅",
    "考试院",
    "司法部",
    "最高法",
    "最高检",
    "人社",
    "民政",
    "住建",
    "自然资源",
    "移民管理",
    "交管",
    "税务",
    "网信",
    "疾控",
    "药监",
    "医保",
    "国家疾控局",
    "中国疾控",
    "国家药监局",
    "国家医保局",
    "中国政府网",
    "新华社",
    "人民日报",
    "央视",
    "医院",
    "学校",
]
LOW_TRUST_AUTHOR_WORDS = ["超话", "粉丝", "后援会", "娱乐博主", "营销号"]
CLAIM_EVENT_GROUPS = [
    ["婚外", "婚外情", "外遇", "出轨", "婚内出轨"],
    ["去世", "死亡", "逝世", "身亡"],
    ["被抓", "被拘", "被捕", "逮捕", "警方带走"],
    ["封杀", "塌房", "违法", "犯罪", "吸毒", "嫖娼", "偷税", "代孕"],
    ["倒闭", "破产", "停业"],
    ["爆炸", "爆燃", "火灾", "燃气泄漏", "危化品泄漏", "泄漏"],
    ["事故", "遇险", "伤亡", "死伤", "遇难", "失踪", "被困", "救援"],
    ["地震", "余震", "震级", "震源", "海啸"],
    ["台风", "暴雨", "暴雪", "洪水", "洪涝", "内涝", "山洪", "泥石流", "山体滑坡", "滑坡", "塌方"],
    ["坍塌", "垮塌", "楼房倒塌", "桥梁坍塌", "隧道坍塌", "塌陷"],
    ["停课", "停运", "封闭", "封路", "交通管制", "取消", "停飞", "停航", "晚点"],
    ["景区", "索道", "游乐设施", "电梯", "踩踏", "大型活动", "演唱会"],
    ["暴乱", "骚乱", "群体性事件", "聚众", "冲突", "打砸", "持刀", "砍人", "伤人", "袭击", "枪击", "恐袭", "校园暴力", "校园安全"],
    ["强制", "禁止", "服兵役", "兵役", "征兵", "入伍"],
    ["政策", "法律", "规定", "法规", "条例", "新规", "新政策", "政策调整", "全国", "强制", "禁止"],
    ["高考", "中考", "考研", "公务员考试", "国考", "省考", "教师资格", "招生", "录取", "学籍", "毕业", "停课", "延期开学"],
    ["判决", "判刑", "起诉", "批捕", "案件", "行政处罚", "拘留", "罚款", "司法"],
    ["社保", "养老金", "就业", "职业资格", "低保", "婚姻登记", "结婚", "离婚", "领证", "户口本", "户口簿", "身份证", "全国通办", "异地办理", "补领", "户籍", "落户", "居住证", "房产证", "不动产", "公积金", "生育登记", "出生证明", "驾驶证", "行驶证", "车辆年检", "电动车上牌", "护照", "出入境", "营业执照", "个税", "税务"],
    ["网信", "实名制", "封禁账号", "未成年人", "平台治理"],
    ["银行", "存款", "取款", "兑付", "挤兑", "倒闭", "破产", "取不出钱", "无法取出"],
    ["理财", "信托", "基金", "保险", "P2P", "非法集资", "爆雷", "跑路", "清退", "提现困难"],
    ["股票", "股市", "A股", "港股", "美股", "涨停", "跌停", "暴涨", "暴跌", "停牌", "退市", "内幕消息", "荐股"],
    ["贷款", "房贷", "车贷", "征信", "信用卡", "银行卡", "账户冻结", "支付异常"],
    ["降息", "降准", "LPR", "利率", "汇率", "外汇", "外汇管制", "数字人民币", "虚拟货币", "比特币"],
    ["AI生成", "AI造谣", "AI伪造", "AI合成", "AIGC", "生成式AI", "深度伪造", "deepfake", "换脸"],
    ["AI语音", "合成语音", "克隆声音", "声音克隆", "虚假录音", "冒充亲友", "冒充客服", "冒充领导"],
    ["AI视频", "AI图片", "AI照片", "AI截图", "合成视频", "合成图片", "伪造截图", "伪造声明", "伪造通报"],
    ["数字人", "虚拟主播", "AI直播", "虚拟人"],
    ["替代医生", "替代"],
    ["疫苗", "接种", "免疫", "不孕", "后遗症"],
    ["疫情", "传染病", "新冠", "流感", "病毒", "感染", "防控", "隔离"],
    ["治疗", "治愈", "根治", "特效药", "神药", "偏方", "秘方", "停药", "停用", "紧急停用", "全部停用", "替代药"],
    ["癌", "癌症", "肿瘤", "致癌", "抗癌", "防癌"],
    ["高血压", "糖尿病", "降压", "降糖", "胰岛素"],
    ["药品", "药物", "处方药", "抗生素", "保健品", "医疗器械"],
]


@dataclass
class WeiboSearchResult:
    search_query: str
    subject_type: str
    source_role: str
    author: str
    content: str
    url: str
    publish_time: str
    source: str
    subject_match: bool
    event_match: bool
    similarity: float
    stance: str
    official_likelihood: float
    authority_score: float
    crawled_at: str


def clean_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("\u200b", "")).strip()


def now_text() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def contains_any(text: str, words: list[str]) -> bool:
    lower = text.lower()
    return any(word.lower() in lower for word in words)


def safe_filename(value: str, limit: int = 40) -> str:
    value = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", value)
    value = value.strip("_")[:limit]
    return value or "weibo"


def body_text(page, limit: int = 1200) -> str:
    try:
        return clean_text(page.locator("body").inner_text(timeout=3000))[:limit]
    except Exception:
        return ""


def diagnose_page(page) -> dict[str, str | bool]:
    text = body_text(page, limit=1800)
    card_count = 0
    try:
        card_count = page.locator("div[action-type='feed_list_item'], div.card-wrap[action-type='feed_list_item']").count()
    except Exception:
        card_count = 0

    if contains_any(text, BLOCK_WORDS):
        status = "blocked_or_captcha"
    elif contains_any(text, LOGIN_WORDS) and card_count == 0:
        status = "login_required"
    elif contains_any(text, NO_RESULT_WORDS):
        status = "no_result"
    elif card_count > 0:
        status = "ok"
    else:
        status = "unknown"

    return {
        "status": status,
        "url": page.url,
        "title": page.title(),
        "card_count": str(card_count),
        "body_head": text[:500],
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


def block_heavy_resources(route) -> None:
    request = route.request
    if request.resource_type in {"image", "media", "font"}:
        route.abort()
    else:
        route.continue_()


def accept_possible_dialogs(page) -> None:
    for text in ["同意", "确定", "我知道了", "关闭"]:
        try:
            page.get_by_text(text, exact=True).click(timeout=600)
            page.wait_for_timeout(400)
        except Exception:
            pass


def open_weibo_search_page(page, url: str, timeout_ms: int = PAGE_TIMEOUT_MS) -> dict[str, str | bool]:
    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_timeout(1200)
    accept_possible_dialogs(page)
    try:
        page.wait_for_selector(
            "div[action-type='feed_list_item'], div.card-wrap[action-type='feed_list_item'], .m-error, body",
            timeout=10_000,
        )
    except Exception:
        pass
    for _ in range(2):
        page.mouse.wheel(0, 900)
        page.wait_for_timeout(500)
    return diagnose_page(page)


def infer_stance(content: str) -> str:
    if contains_any(content, REFUTE_WORDS):
        return "official_refute"
    if contains_any(content, SUPPORT_WORDS):
        return "official_support"
    return "mention"


def official_likelihood(author: str, content: str, source_role: str, subject_match: bool) -> float:
    text = f"{author} {content}"
    score = 0.0
    author_is_official = contains_any(author, OFFICIAL_AUTHOR_WORDS)
    if contains_any(author, OFFICIAL_AUTHOR_WORDS):
        score += 0.60
    elif contains_any(content, OFFICIAL_AUTHOR_WORDS):
        score += 0.10
    if (
        subject_match
        and author_is_official
        and source_role in {"celebrity_official", "local_official", "company_official", "institution_official", "national_official"}
    ):
        score += 0.20
    if contains_any(text, LOW_TRUST_AUTHOR_WORDS):
        score -= 0.35
    if not subject_match:
        score = min(score, 0.10)
    return max(0.0, min(1.0, score))


def authority_score(similarity: float, stance: str, official_score: float, subject_match: bool) -> float:
    score = 0.45 * official_score + 0.35 * similarity
    if stance == "official_support" and similarity < 0.18:
        return round(max(0.0, min(0.38, score)), 4)
    if stance in {"official_refute", "official_support"} and official_score >= 0.45 and (subject_match or similarity >= 0.12):
        score += 0.20
    return round(max(0.0, min(1.0, score)), 4)


def extract_subject_terms(original_text: str, search_query: str) -> list[str]:
    facts = extract_core_facts(original_text)
    terms = [str(item) for item in facts.get("subjects") or []]
    for item in match_subject_registry(original_text, facts):
        subject_name = str(item.get("subject_name") or "")
        if subject_name:
            terms.append(subject_name)
        for alias in item.get("aliases") or []:
            alias = str(alias or "")
            if alias:
                terms.append(alias)
    if not terms:
        for part in re.split(r"\s+", search_query):
            part = clean_text(part)
            if len(part) >= 2 and part not in {
                "辟谣",
                "声明",
                "通报",
                "回应",
                "官方微博",
                "公司公告",
                "官网",
                "公告",
                "工作室",
                "本人",
                "微博",
                "经纪公司",
                "官方",
                "监管部门",
                "主管部门",
                "权威发布",
                "婚外",
                "婚外情",
                "外遇",
                "出轨",
                "去世",
                "死亡",
                "被抓",
                "封杀",
                "倒闭",
                "破产",
                "强制",
                "禁止",
            }:
                terms.append(part)
    cleaned: list[str] = []
    for term in terms:
        term = re.sub(r"^(某|该|网传)", "", term)
        if 2 <= len(term) <= 16 and term not in cleaned:
            cleaned.append(term)
    return cleaned[:8]


def has_subject_match(author: str, content: str, subject_terms: list[str]) -> bool:
    if not subject_terms:
        return False
    text = f"{author} {content}"
    return any(term and term in text for term in subject_terms)


def event_terms_for_search(text: str) -> list[str]:
    terms: list[str] = []
    for group in CLAIM_EVENT_GROUPS:
        if any(word in text for word in group):
            for word in group:
                if word not in terms:
                    terms.append(word)
    for term in extract_claim_event_terms(text):
        if term not in terms:
            terms.append(term)
    return terms


def has_event_match(content: str, event_terms: list[str]) -> bool:
    if not event_terms:
        return True
    return any(term and term in content for term in event_terms)


def source_role_for_subject(subject_type: str) -> str:
    return {
        "celebrity": "celebrity_official",
        "region_or_public_event": "local_official",
        "company_or_product": "company_official",
        "public_health": "institution_official",
        "policy_or_national_event": "national_official",
    }.get(subject_type, "unknown_official")


def generate_weibo_queries(text: str, max_queries: int = 8) -> dict:
    facts = extract_core_facts(text)
    subject_type = infer_subject_type(text, facts)
    plan = build_weibo_authority_plan(text, facts)[0]
    subject_type = plan.get("subject_type") or subject_type
    queries = []

    for query in plan.get("recommended_queries") or []:
        query = clean_text(query)
        if query and query not in queries:
            queries.append(query)

    claim_sentences = facts.get("claim_sentences") or []
    product_release_query = subject_type == "company_or_product" and any(
        word in text for word in ["发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"]
    )
    if claim_sentences and not product_release_query:
        short_claim = claim_sentences[0][:40]
        for suffix in ["辟谣", "声明", "通报", "回应"]:
            query = clean_text(f"{short_claim} {suffix}")
            if query not in queries:
                queries.append(query)

    event_terms = event_terms_for_search(text)
    if subject_type != "company_or_product":
        event_terms = [term for term in event_terms if term not in {"发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"}]
    if event_terms:
        focused = [query for query in queries if has_event_match(query, event_terms)]
        if focused:
            queries = focused

    return {
        "facts": facts,
        "subject_type": subject_type,
        "source_role": source_role_for_subject(subject_type),
        "recommended_sources": plan.get("recommended_sources") or [],
        "event_terms": event_terms,
        "queries": queries[:max_queries],
    }


def safe_inner_text(locator, timeout: int = 1200) -> str:
    try:
        if locator.count() == 0:
            return ""
        return clean_text(locator.first.inner_text(timeout=timeout))
    except Exception:
        return ""


def safe_attr(locator, attr: str, timeout: int = 1200) -> str:
    try:
        if locator.count() == 0:
            return ""
        return locator.first.get_attribute(attr, timeout=timeout) or ""
    except Exception:
        return ""


def extract_card_content(card) -> str:
    selectors = [
        "[node-type='feed_list_content_full']",
        "[node-type='feed_list_content']",
        ".content p.txt",
        "p.txt",
    ]
    for selector in selectors:
        text = safe_inner_text(card.locator(selector), timeout=1000)
        if text:
            return clean_text(text.replace("展开", " "))
    return safe_inner_text(card, timeout=1000)


def extract_card_url(card) -> str:
    href = safe_attr(
        card.locator("a[action-type='feed_list_item_date'], a[href*='/detail/'], a[href*='/status/'], .from a").first,
        "href",
    )
    if not href:
        return ""
    return urljoin("https://weibo.com", href)


def extract_publish_source(card) -> tuple[str, str]:
    from_text = safe_inner_text(card.locator(".from").first, timeout=1000)
    if not from_text:
        return "", ""
    parts = from_text.split("来自", 1)
    publish_time = clean_text(parts[0])
    source = clean_text(parts[1]) if len(parts) > 1 else ""
    return publish_time, source


def parse_search_page(page, original_text: str, search_query: str, subject_type: str, source_role: str, limit: int) -> list[WeiboSearchResult]:
    query_tokens = ngrams(original_text)
    subject_terms = extract_subject_terms(original_text, search_query)
    event_terms = event_terms_for_search(original_text)
    results: list[WeiboSearchResult] = []
    cards = page.locator("div[action-type='feed_list_item'], div.card-wrap[action-type='feed_list_item']").all()
    for card in cards[:limit]:
        author = safe_inner_text(card.locator("a.name, a[nick-name]").first, timeout=1000)
        content = extract_card_content(card)
        if not content:
            continue
        publish_time, source = extract_publish_source(card)
        url = extract_card_url(card)
        similarity = cosine(query_tokens, ngrams(content))
        stance = infer_stance(content)
        subject_match = has_subject_match(author, content, subject_terms)
        event_match = has_event_match(content, event_terms)
        official_score = official_likelihood(author, content, source_role, subject_match)
        results.append(
            WeiboSearchResult(
                search_query=search_query,
                subject_type=subject_type,
                source_role=source_role,
                author=author,
                content=content,
                url=url,
                publish_time=publish_time,
                source=source,
                subject_match=subject_match,
                event_match=event_match,
                similarity=round(similarity, 4),
                stance=stance,
                official_likelihood=round(official_score, 4),
                authority_score=authority_score(similarity, stance, official_score, subject_match),
                crawled_at=now_text(),
            )
        )
    results.sort(key=lambda item: item.authority_score, reverse=True)
    return results


def run_weibo_search(
    text: str,
    *,
    max_queries: int = 6,
    max_pages: int = 1,
    max_results_per_query: int = 8,
    user_data_dir: Path = DEFAULT_USER_DATA_DIR,
    headed: bool = False,
    delay: float = 1.5,
    save_debug: bool = False,
    debug_dir: Path = DEFAULT_DEBUG_DIR,
    load_media: bool = False,
    timeout_ms: int = PAGE_TIMEOUT_MS,
) -> dict:
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    from playwright.sync_api import sync_playwright

    plan = generate_weibo_queries(text, max_queries=max_queries)
    all_results: list[WeiboSearchResult] = []
    failures: list[dict[str, str]] = []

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
        query_statuses: list[dict[str, str]] = []

        for query in plan["queries"]:
            for page_no in range(1, max_pages + 1):
                url = SEARCH_URL.format(query=quote(query), page=page_no)
                try:
                    page_status = open_weibo_search_page(page, url, timeout_ms=timeout_ms)
                    query_statuses.append(
                        {
                            "query": query,
                            "page": str(page_no),
                            "status": str(page_status.get("status", "")),
                            "card_count": str(page_status.get("card_count", "")),
                            "url": str(page_status.get("url", "")),
                            "title": str(page_status.get("title", "")),
                        }
                    )
                    if page_status.get("status") in {"login_required", "blocked_or_captcha"}:
                        debug_paths = save_debug_snapshot(page, debug_dir, f"{query}_{page_no}_{page_status.get('status')}") if save_debug else {}
                        failures.append(
                            {
                                "query": query,
                                "page": str(page_no),
                                "reason": str(page_status.get("status")),
                                "body_head": str(page_status.get("body_head", "")),
                                **debug_paths,
                            }
                        )
                        break
                    results = parse_search_page(
                        page,
                        original_text=text,
                        search_query=query,
                        subject_type=plan["subject_type"],
                        source_role=plan["source_role"],
                        limit=max_results_per_query,
                    )
                    all_results.extend(results)
                    if not results and save_debug:
                        debug_paths = save_debug_snapshot(page, debug_dir, f"{query}_{page_no}_empty")
                        failures.append(
                            {
                                "query": query,
                                "page": str(page_no),
                                "reason": str(page_status.get("status", "empty")),
                                "body_head": str(page_status.get("body_head", "")),
                                **debug_paths,
                            }
                        )
                except PlaywrightTimeoutError:
                    failures.append({"query": query, "page": str(page_no), "reason": "timeout"})
                except Exception as exc:
                    failures.append({"query": query, "page": str(page_no), "reason": str(exc)[:200]})
                time.sleep(delay)
        context.close()

    deduped: dict[tuple[str, str, str], WeiboSearchResult] = {}
    for item in all_results:
        key = (item.url, item.author, item.content[:80])
        old = deduped.get(key)
        if old is None or item.authority_score > old.authority_score:
            deduped[key] = item
    final_results = sorted(deduped.values(), key=lambda item: item.authority_score, reverse=True)

    return {
        "input_text": text,
        "query_plan": plan,
        "results": [asdict(item) for item in final_results],
        "failures": failures,
        "query_statuses": query_statuses,
        "summary": summarize_results(final_results),
    }


def check_weibo_access(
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

    url = SEARCH_URL.format(query=quote("人民日报"), page=1)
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
        try:
            status = open_weibo_search_page(page, url, timeout_ms=timeout_ms)
            debug_paths = save_debug_snapshot(page, debug_dir, "login_check") if save_debug else {}
            result = {"ok": status.get("status") == "ok", **status, **debug_paths}
        except PlaywrightTimeoutError:
            result = {"ok": False, "status": "timeout", "url": url}
        except Exception as exc:
            result = {"ok": False, "status": "error", "url": url, "reason": str(exc)[:300]}
        context.close()
    return result


def summarize_results(results: list[WeiboSearchResult]) -> dict:
    if not results:
        return {
            "best_stance": "no_result",
            "best_authority_score": 0.0,
            "official_refute_count": 0,
            "official_support_count": 0,
            "message": "未抓取到可比较的微博结果，可能需要登录、放宽关键词或人工检查。",
        }
    official_refute = [
        item
        for item in results
        if item.stance == "official_refute"
        and item.official_likelihood >= 0.5
        and item.subject_match
        and item.event_match
        and item.similarity >= 0.08
    ]
    official_support = [
        item
        for item in results
        if item.stance == "official_support"
        and item.official_likelihood >= 0.5
        and item.subject_match
        and item.event_match
        and (
            item.similarity >= 0.18
            or (
                item.subject_type in {"policy_or_national_event", "judicial"}
                and item.official_likelihood >= 0.55
                and item.authority_score >= 0.30
                and item.similarity >= 0.06
            )
        )
    ]
    best = results[0]
    if official_refute:
        best_stance = "official_refute"
        message = "微博官方/准官方来源中发现反驳或辟谣信号。"
    elif official_support:
        best_stance = "official_support"
        message = "微博官方/准官方来源中发现支持或证实信号。"
    else:
        best_stance = "uncertain"
        message = "未发现足够强的官方支持或官方反驳，需要人工复核。"
    return {
        "best_stance": best_stance,
        "best_authority_score": best.authority_score,
        "official_refute_count": len(official_refute),
        "official_support_count": len(official_support),
        "message": message,
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "search_query",
        "subject_type",
        "source_role",
        "author",
        "content",
        "url",
        "publish_time",
        "source",
        "subject_match",
        "event_match",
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
    parser = argparse.ArgumentParser(description="Search Weibo official sources for claim verification.")
    parser.add_argument("--text", default="", help="User claim text.")
    parser.add_argument("--max-queries", type=int, default=6)
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--max-results-per-query", type=int, default=8)
    parser.add_argument("--user-data-dir", type=Path, default=DEFAULT_USER_DATA_DIR)
    parser.add_argument("--headed", action="store_true", help="Show browser for login/debug.")
    parser.add_argument("--delay", type=float, default=1.5)
    parser.add_argument("--timeout-ms", type=int, default=PAGE_TIMEOUT_MS)
    parser.add_argument("--login-check", action="store_true", help="Only verify Weibo search access with current user_data.")
    parser.add_argument("--save-debug", action="store_true", help="Save screenshot/html when a page has no parsable results or is blocked.")
    parser.add_argument("--debug-dir", type=Path, default=DEFAULT_DEBUG_DIR)
    parser.add_argument("--load-media", action="store_true", help="Do not block images/media/fonts.")
    parser.add_argument("--dry-run", action="store_true", help="Only print keyword extraction and query plan.")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUTPUT_DIR / "weibo_authority_results.json")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUTPUT_DIR / "weibo_authority_results.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.login_check:
        print(
            json.dumps(
                check_weibo_access(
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
        print(json.dumps(generate_weibo_queries(args.text, max_queries=args.max_queries), ensure_ascii=False, indent=2))
        return

    result = run_weibo_search(
        args.text,
        max_queries=args.max_queries,
        max_pages=args.max_pages,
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
