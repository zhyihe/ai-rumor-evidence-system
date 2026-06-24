from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, quote_plus, urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_rumor_evidence_system.evidence_service import (
    build_weibo_authority_plan,
    cosine,
    extract_core_facts,
    infer_subject_type,
    ngrams,
)


DEFAULT_OUTPUT_DIR = ROOT / "ai_rumor_evidence_system" / "output"

BING_WEB_URL = "https://www.bing.com/search?q={query}&setlang=zh-CN&mkt=zh-CN"
BING_NEWS_URL = "https://www.bing.com/news/search?q={query}&setlang=zh-CN&mkt=zh-CN"
BING_WEB_RSS_URL = "https://www.bing.com/search?format=rss&q={query}&setlang=zh-CN&mkt=zh-CN"
BING_NEWS_RSS_URL = "https://www.bing.com/news/search?format=rss&q={query}&setlang=zh-CN&mkt=zh-CN"
SOGOU_WEB_URL = "https://www.sogou.com/web?query={query}"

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
    "查证",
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
    "通知",
]

OFFICIAL_MEDIA_DOMAINS = [
    "xinhuanet.com",
    "people.com.cn",
    "cctv.com",
    "cntv.cn",
    "chinanews.com.cn",
    "china.com.cn",
    "gmw.cn",
    "ce.cn",
    "legaldaily.com.cn",
]

FACTCHECK_DOMAINS = [
    "piyao.org.cn",
    "factpaper.cn",
    "jfdaily.com",
]

LOW_TRUST_HINTS = [
    "baijiahao",
    "sohu.com/a/",
    "163.com/dy/",
    "toutiao.com",
    "知乎",
    "论坛",
]


@dataclass
class OfficialSearchResult:
    search_query: str
    search_type: str
    title: str
    snippet: str
    url: str
    domain: str
    source_kind: str
    subject_type: str
    subject_match: bool
    similarity: float
    stance: str
    official_likelihood: float
    authority_score: float
    crawled_at: str


def clean_text(value: str | None) -> str:
    value = html.unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    value = value.replace("\u200b", "")
    return re.sub(r"\s+", " ", value).strip()


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def contains_any(text: str, words: list[str]) -> bool:
    lower = text.lower()
    return any(word.lower() in lower for word in words)


def get_domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def infer_source_kind(url: str, title: str, snippet: str) -> str:
    domain = get_domain(url)
    text = f"{title} {snippet} {url}".lower()
    if domain.endswith(".gov.cn") or ".gov.cn" in domain or "gov.cn" in domain:
        return "government_official"
    if any(item in domain for item in FACTCHECK_DOMAINS) and contains_any(f"{title} {snippet}", REFUTE_WORDS):
        return "factcheck_or_refute"
    if domain.endswith("mp.weixin.qq.com") and contains_any(f"{title} {snippet}", REFUTE_WORDS):
        return "social_refute_article"
    if any(item in domain for item in OFFICIAL_MEDIA_DOMAINS):
        return "official_media"
    if contains_any(text, LOW_TRUST_HINTS):
        return "ordinary_or_self_media"
    if any(word in text for word in ["official", "官网", "公告", "about", "news"]):
        return "possible_official_site"
    return "ordinary_web"


def infer_stance(title: str, snippet: str) -> str:
    text = f"{title} {snippet}"
    if contains_any(text, REFUTE_WORDS):
        return "official_refute"
    if contains_any(text, SUPPORT_WORDS):
        return "official_support"
    return "mention"


def official_likelihood(source_kind: str, title: str, snippet: str) -> float:
    text = f"{title} {snippet}"
    score = {
        "government_official": 0.95,
        "factcheck_or_refute": 0.92,
        "official_media": 0.78,
        "possible_official_site": 0.62,
        "social_refute_article": 0.45,
        "ordinary_web": 0.25,
        "ordinary_or_self_media": 0.10,
    }.get(source_kind, 0.2)
    if contains_any(text, ["官方", "权威", "通报", "公告", "声明", "辟谣"]):
        score += 0.08
    if contains_any(text, ["自媒体", "网传", "爆料", "网友称"]) and source_kind not in {
        "government_official",
        "factcheck_or_refute",
    }:
        score -= 0.12
    return round(max(0.0, min(1.0, score)), 4)


def authority_score(similarity: float, stance: str, official_score: float) -> float:
    score = 0.48 * official_score + 0.32 * similarity
    if stance in {"official_refute", "official_support"} and official_score >= 0.6:
        score += 0.20
    return round(max(0.0, min(1.0, score)), 4)


def extract_query_subjects(text: str, facts: dict[str, Any]) -> list[str]:
    registry_subjects = [
        str(item.get("subject_name") or "").strip()
        for item in facts.get("authority_subject_matches") or []
        if str(item.get("subject_name") or "").strip()
    ]
    registry_aliases: list[str] = []
    for item in facts.get("authority_subject_matches") or []:
        for alias in item.get("aliases") or []:
            alias = str(alias or "").strip()
            if alias:
                registry_aliases.append(alias)
    subjects = [str(item).strip() for item in facts.get("subjects") or [] if str(item).strip()]
    locations = [str(item).strip() for item in facts.get("locations") or [] if str(item).strip()]
    generic_registry = {"艺人公众人物", "某AI公司"}
    cleaned: list[str] = []
    for item in [*registry_subjects, *registry_aliases, *subjects, *locations]:
        if item in generic_registry and subjects:
            continue
        if 2 <= len(item) <= 18 and item not in cleaned:
            cleaned.append(item)
    return cleaned[:10]


def subject_matches_result(title: str, snippet: str, subjects: list[str]) -> bool:
    if not subjects:
        return True
    text = f"{title} {snippet}"
    return any(subject and subject in text for subject in subjects)


def extract_event_terms(text: str, max_terms: int = 4) -> list[str]:
    event_vocab = [
        "去世",
        "死亡",
        "逝世",
        "身亡",
        "离婚",
        "婚外",
        "婚外情",
        "外遇",
        "出轨",
        "婚内出轨",
        "隐婚",
        "私生子",
        "塌房",
        "被抓",
        "被拘",
        "逮捕",
        "封杀",
        "违法",
        "犯罪",
        "吸毒",
        "嫖娼",
        "偷税",
        "代孕",
        "倒闭",
        "破产",
        "裁员",
        "召回",
        "爆炸",
        "爆燃",
        "燃气泄漏",
        "危化品泄漏",
        "泄漏",
        "事故",
        "遇险",
        "伤亡",
        "死伤",
        "遇难",
        "失踪",
        "被困",
        "救援",
        "地震",
        "余震",
        "震级",
        "震源",
        "海啸",
        "火灾",
        "台风",
        "暴雨",
        "暴雪",
        "洪水",
        "洪涝",
        "内涝",
        "山洪",
        "泥石流",
        "山体滑坡",
        "滑坡",
        "塌方",
        "坍塌",
        "垮塌",
        "楼房倒塌",
        "桥梁坍塌",
        "隧道坍塌",
        "塌陷",
        "停课",
        "停运",
        "封闭",
        "封路",
        "交通管制",
        "取消",
        "停飞",
        "停航",
        "晚点",
        "景区",
        "索道",
        "游乐设施",
        "电梯",
        "踩踏",
        "暴乱",
        "骚乱",
        "群体性事件",
        "聚众",
        "冲突",
        "打砸",
        "持刀",
        "砍人",
        "伤人",
        "袭击",
        "枪击",
        "恐袭",
        "校园暴力",
        "校园安全",
        "强制",
        "禁止",
        "政策",
        "法律",
        "法规",
        "条例",
        "新规",
        "新政策",
        "政策调整",
        "一律",
        "全部",
        "取消",
        "停止办理",
        "暂停办理",
        "不能毕业",
        "取消学籍",
        "开除",
        "高考",
        "中考",
        "考研",
        "公务员考试",
        "国考",
        "省考",
        "教师资格",
        "招生",
        "录取",
        "学籍",
        "毕业",
        "延期开学",
        "行政处罚",
        "拘留",
        "罚款",
        "判决",
        "判刑",
        "起诉",
        "批捕",
        "案件",
        "服兵役",
        "兵役",
        "征兵",
        "入伍",
        "社保",
        "养老金",
        "就业",
        "职业资格",
        "低保",
        "婚姻登记",
        "结婚",
        "离婚",
        "领证",
        "结婚证",
        "离婚证",
        "户口本",
        "户口簿",
        "身份证",
        "全国通办",
        "异地办理",
        "补领",
        "户籍",
        "落户",
        "居住证",
        "房产证",
        "不动产",
        "公积金",
        "生育登记",
        "出生证明",
        "驾驶证",
        "行驶证",
        "车辆年检",
        "电动车上牌",
        "护照",
        "出入境",
        "营业执照",
        "个税",
        "税务",
        "银行",
        "存款",
        "取款",
        "兑付",
        "挤兑",
        "取不出钱",
        "无法取出",
        "理财",
        "信托",
        "基金",
        "保险",
        "P2P",
        "非法集资",
        "爆雷",
        "跑路",
        "清退",
        "提现困难",
        "账户冻结",
        "支付异常",
        "贷款",
        "房贷",
        "车贷",
        "征信",
        "信用卡",
        "银行卡",
        "股票",
        "股市",
        "A股",
        "港股",
        "美股",
        "涨停",
        "跌停",
        "暴涨",
        "暴跌",
        "停牌",
        "退市",
        "内幕消息",
        "荐股",
        "降息",
        "降准",
        "LPR",
        "利率",
        "汇率",
        "外汇",
        "外汇管制",
        "数字人民币",
        "虚拟货币",
        "比特币",
        "网信",
        "实名制",
        "封禁账号",
        "未成年人",
        "替代医生",
        "致癌",
        "致死",
        "有毒",
        "不孕",
        "流产",
        "后遗症",
        "疫苗",
        "接种",
        "免疫",
        "疫情",
        "传染病",
        "感染",
        "新冠",
        "流感",
        "病毒",
        "治疗",
        "治愈",
        "根治",
        "特效药",
        "神药",
        "偏方",
        "秘方",
        "停药",
        "停用",
        "紧急停用",
        "全部停用",
        "替代药",
        "癌症",
        "肿瘤",
        "抗癌",
        "防癌",
        "高血压",
        "糖尿病",
        "降压",
        "降糖",
        "胰岛素",
        "保健品",
        "药品",
        "药物",
        "处方药",
        "抗生素",
        "医保",
        "AI生成",
        "AI造谣",
        "AI伪造",
        "AI合成",
        "AI换脸",
        "AI语音",
        "AI视频",
        "AI图片",
        "AI照片",
        "AI截图",
        "AIGC",
        "生成式AI",
        "深度伪造",
        "deepfake",
        "换脸",
        "合成视频",
        "合成语音",
        "合成图片",
        "克隆声音",
        "声音克隆",
        "虚假录音",
        "虚假视频",
        "虚假图片",
        "伪造声明",
        "伪造通报",
        "伪造截图",
        "冒充亲友",
        "冒充客服",
        "冒充领导",
        "数字人",
        "虚拟主播",
        "发售",
        "开售",
        "开卖",
        "上市",
        "发布",
        "发布会",
        "预售",
        "交付",
    ]
    terms: list[str] = []
    for word in event_vocab:
        if word in text and word not in terms:
            terms.append(word)
    return terms[:max_terms]


def build_focused_queries(text: str, facts: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    subjects = extract_query_subjects(text, facts)
    event_terms = extract_event_terms(text)
    time_context = facts.get("time_context") or {}
    time_terms = [str(item) for item in (time_context.get("query_terms") or []) if str(item).strip()]
    claim_sentences = facts.get("claim_sentences") or []
    short_claim = (claim_sentences[0] if claim_sentences else text)[:42]
    queries: list[str] = []
    product_release_query = plan.get("subject_type") == "company_or_product" and any(
        word in text for word in ["发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"]
    )
    if not product_release_query:
        event_terms = [term for term in event_terms if term not in {"发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"}]

    if plan.get("subject_type") in {"policy_or_national_event", "judicial", "public_health", "finance", "ai_generated_deepfake"}:
        for query in plan.get("recommended_queries") or []:
            query = clean_text(query)
            if query:
                queries.append(query)

    if subjects:
        subject = subjects[0]
        event_part = " ".join(event_terms)
        if product_release_query:
            queries.append(clean_text(f"{short_claim} 官网"))
            queries.append(clean_text(f"{short_claim} 官方"))
            queries.append(clean_text(f"{subject} {event_part} 官网"))
            queries.append(clean_text(f"{subject} {event_part} 发布"))
            queries.append(clean_text(f"{subject} {event_part} 上市"))
        elif event_part:
            for suffix in ["辟谣", "声明", "回应", "官方", "通报"]:
                queries.append(clean_text(f"{subject} {event_part} {suffix}"))
        if not product_release_query:
            for suffix in ["辟谣", "官方 通报", "权威发布", "声明"]:
                queries.append(clean_text(f"{subject} {suffix}"))
    else:
        base = " ".join(event_terms) if event_terms else short_claim
        if product_release_query:
            for suffix in ["官网", "官方", "发布", "上市", "新闻"]:
                queries.append(clean_text(f"{short_claim} {suffix}"))
        else:
            for suffix in ["辟谣", "官方 通报", "权威 发布", "新闻", "公告"]:
                queries.append(clean_text(f"{base} {suffix}"))
        if event_terms and not product_release_query:
            health_query = any(
                word in text
                for word in [
                    "医院",
                    "医生",
                    "医疗",
                    "药",
                    "疫苗",
                    "病毒",
                    "疫情",
                    "传染病",
                    "感染",
                    "疾控",
                    "癌",
                    "致癌",
                    "治疗",
                    "治愈",
                    "医保",
                    "保健品",
                ]
            )
            policy_query = any(
                word in text
                for word in [
                    "政策",
                    "法律",
                    "规定",
                    "新规",
                    "全国",
                    "强制",
                    "禁止",
                    "教育部",
                    "教育局",
                    "考试院",
                    "高考",
                    "中考",
                    "考研",
                    "公务员考试",
                    "法院",
                    "检察院",
                    "公安",
                    "判决",
                    "处罚",
                    "社保",
                    "养老金",
                    "人社",
                    "民政",
                    "婚姻登记",
                    "结婚",
                    "离婚",
                    "户口本",
                    "户口簿",
                    "身份证",
                    "户籍",
                    "落户",
                    "房产证",
                    "不动产",
                    "公积金",
                    "驾驶证",
                    "护照",
                    "出入境",
                    "营业执照",
                    "税务",
                    "网信",
                ]
            )
            finance_query = any(
                word in text
                for word in [
                    "银行",
                    "央行",
                    "人民银行",
                    "金融",
                    "证监会",
                    "交易所",
                    "证券",
                    "基金",
                    "保险",
                    "存款",
                    "贷款",
                    "征信",
                    "理财",
                    "非法集资",
                    "爆雷",
                    "股票",
                    "股市",
                    "降息",
                    "降准",
                    "LPR",
                    "汇率",
                    "外汇",
                    "虚拟货币",
                    "数字人民币",
                ]
            )
            ai_deepfake_query = any(
                word in text
                for word in [
                    "AI生成",
                    "AI造谣",
                    "AI伪造",
                    "AI合成",
                    "AI换脸",
                    "AI语音",
                    "AI视频",
                    "AI图片",
                    "AIGC",
                    "生成式AI",
                    "深度伪造",
                    "deepfake",
                    "合成视频",
                    "合成语音",
                    "克隆声音",
                    "伪造声明",
                    "伪造通报",
                    "伪造截图",
                    "冒充亲友",
                    "冒充客服",
                    "冒充领导",
                    "数字人",
                    "虚拟主播",
                ]
            )
            authorities = ["主管部门", "卫健委", "中国政府网", "市场监管", "公安 通报"]
            if health_query:
                authorities = ["国家卫健委", "国家疾控局", "中国疾控", "国家药监局", "国家医保局"]
            elif finance_query:
                authorities = ["中国人民银行", "国家金融监督管理总局", "证监会", "交易所", "国家外汇管理局", "公安 通报"]
            elif ai_deepfake_query:
                authorities = ["网信办", "公安 通报", "国家反诈中心", "中国互联网联合辟谣平台", "平台 处置", "新华社"]
            elif policy_query:
                authorities = ["中国政府网", "民政部", "公安部", "教育部", "最高人民法院", "人社部", "住建部", "市场监管总局", "税务总局", "网信办"]
            for authority in authorities:
                queries.append(clean_text(f"{base} {authority}"))

    if not product_release_query:
        for query in plan.get("recommended_web_queries") or []:
            query = clean_text(query)
            if query:
                queries.append(query)

    deduped: list[str] = []
    for query in queries:
        if query and query not in deduped:
            deduped.append(query)
    if time_terms:
        timed_queries: list[str] = []
        for query in deduped[:10]:
            for time_term in time_terms[:2]:
                candidate = clean_text(f"{query} {time_term}")
                if candidate and candidate not in deduped and candidate not in timed_queries:
                    timed_queries.append(candidate)
        deduped = [*timed_queries, *deduped]
    if plan.get("subject_type") in {"policy_or_national_event", "judicial", "finance", "ai_generated_deepfake"}:
        priority_terms = [
            "网信办",
            "国家网信办",
            "公安",
            "反诈",
            "国家反诈中心",
            "中国互联网联合辟谣平台",
            "平台处置",
            "辟谣",
            "澄清",
            "AI造谣",
            "AI伪造",
            "深度伪造",
            "中国人民银行",
            "央行",
            "国家金融监督管理总局",
            "金融监管",
            "证监会",
            "交易所",
            "上交所",
            "深交所",
            "国家外汇管理局",
            "外汇局",
            "银行",
            "证券",
            "基金",
            "保险",
            "民政部",
            "民政局",
            "公安部",
            "公安局",
            "教育部",
            "教育局",
            "考试院",
            "人社部",
            "人社局",
            "住建部",
            "自然资源部",
            "公积金",
            "移民管理局",
            "市场监管",
            "税务总局",
            "网信办",
            "中国政府网",
        ]

        def priority(query: str) -> int:
            return 0 if any(term in query for term in priority_terms) else 1

        deduped = sorted(enumerate(deduped), key=lambda item: (priority(item[1]), item[0]))
        deduped = [item for _, item in deduped]
    return deduped


def build_official_queries(text: str, max_queries: int = 8) -> dict[str, Any]:
    facts = extract_core_facts(text)
    subject_type = infer_subject_type(text, facts)
    plan = build_weibo_authority_plan(text, facts)[0]
    subject_type = plan.get("subject_type") or subject_type
    facts["authority_subject_matches"] = plan.get("registry_matches") or []
    queries = build_focused_queries(text, facts, plan)

    return {
        "facts": facts,
        "subject_type": subject_type,
        "query_subjects": extract_query_subjects(text, facts),
        "official_web_sources": plan.get("official_web_sources") or [],
        "queries": queries[:max_queries],
    }


def fetch_url(url: str, timeout: int = 12) -> str:
    req = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
        },
    )
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    for encoding in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def parse_bing_web(html_text: str, limit: int) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    blocks = re.findall(r'<li class="b_algo"[^>]*>(.*?)</li>', html_text, flags=re.S | re.I)
    for block in blocks:
        link = re.search(r"<h2[^>]*>.*?<a[^>]+href=\"([^\"]+)\"[^>]*>(.*?)</a>", block, flags=re.S | re.I)
        if not link:
            continue
        snippet_match = re.search(r'<p[^>]*>(.*?)</p>', block, flags=re.S | re.I)
        results.append(
            {
                "title": clean_text(link.group(2)),
                "url": html.unescape(link.group(1)),
                "snippet": clean_text(snippet_match.group(1) if snippet_match else ""),
            }
        )
        if len(results) >= limit:
            break
    return results


def parse_bing_news(html_text: str, limit: int) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    patterns = [
        r'<a[^>]+class="title"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        r'<a[^>]+href="([^"]+)"[^>]+class="title"[^>]*>(.*?)</a>',
    ]
    seen: set[str] = set()
    for pattern in patterns:
        for url, title in re.findall(pattern, html_text, flags=re.S | re.I):
            url = html.unescape(url)
            if url in seen or not url.startswith("http"):
                continue
            seen.add(url)
            results.append({"title": clean_text(title), "url": url, "snippet": ""})
            if len(results) >= limit:
                return results
    return results


def parse_rss(xml_text: str, limit: int) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return results
    for item in root.findall(".//item"):
        title = clean_text(item.findtext("title") or "")
        url = clean_text(item.findtext("link") or "")
        snippet = clean_text(item.findtext("description") or "")
        if not title or not url or not url.startswith("http"):
            continue
        results.append({"title": title, "url": url, "snippet": snippet})
        if len(results) >= limit:
            break
    return results


def parse_sogou_web(html_text: str, limit: int) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    blocks = re.split(r'<h3[^>]+class="vr-title[^"]*"[^>]*>', html_text, flags=re.S | re.I)
    for block in blocks[1:]:
        link = re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, flags=re.S | re.I)
        if not link:
            continue
        snippet_match = re.search(r'<p[^>]*>(.*?)</p>', block, flags=re.S | re.I)
        title = clean_text(link.group(2).replace("<!--red_beg-->", "").replace("<!--red_end-->", ""))
        snippet = clean_text((snippet_match.group(1) if snippet_match else "").replace("<!--red_beg-->", "").replace("<!--red_end-->", ""))
        url = html.unescape(link.group(1))
        if not title or not url:
            continue
        results.append({"title": title, "url": url, "snippet": snippet})
        if len(results) >= limit:
            break
    return results


def search_once(query: str, search_type: str, limit: int, timeout: int) -> tuple[list[dict[str, str]], dict[str, str]]:
    if search_type == "web":
        url = SOGOU_WEB_URL.format(query=quote(query))
        try:
            body = fetch_url(url, timeout=timeout)
            rows = parse_sogou_web(body, limit=limit)
            if rows:
                return rows, {"query": query, "search_type": search_type, "status": "ok", "url": url, "engine": "sogou"}
        except Exception:
            pass

    url = (BING_NEWS_RSS_URL if search_type == "news" else BING_WEB_RSS_URL).format(query=quote_plus(query))
    try:
        body = fetch_url(url, timeout=timeout)
        rows = parse_rss(body, limit=limit)
        if not rows:
            fallback_url = (BING_NEWS_URL if search_type == "news" else BING_WEB_URL).format(query=quote_plus(query))
            body = fetch_url(fallback_url, timeout=timeout)
            parser = parse_bing_news if search_type == "news" else parse_bing_web
            rows = parser(body, limit=limit)
            url = fallback_url
        status = "ok" if rows else "no_result"
        return rows, {"query": query, "search_type": search_type, "status": status, "url": url}
    except Exception as exc:
        return [], {"query": query, "search_type": search_type, "status": "error", "url": url, "reason": str(exc)[:220]}


def run_official_web_news_search(
    text: str,
    *,
    max_queries: int = 6,
    max_results_per_query: int = 5,
    search_types: list[str] | None = None,
    delay: float = 0.8,
    timeout: int = 12,
) -> dict[str, Any]:
    search_types = search_types or ["web", "news"]
    plan = build_official_queries(text, max_queries=max_queries)
    query_tokens = ngrams(text)
    query_subjects = plan.get("query_subjects") or []
    all_results: list[OfficialSearchResult] = []
    query_statuses: list[dict[str, str]] = []
    failures: list[dict[str, str]] = []

    for query in plan["queries"]:
        for search_type in search_types:
            rows, status = search_once(query, search_type, max_results_per_query, timeout)
            query_statuses.append(status)
            if status.get("status") == "error":
                failures.append(status)
            for row in rows:
                title = row.get("title", "")
                snippet = row.get("snippet", "")
                url = row.get("url", "")
                combined = f"{title} {snippet}"
                similarity = cosine(query_tokens, ngrams(combined))
                subject_match = subject_matches_result(title, snippet, query_subjects)
                if query_subjects and not subject_match:
                    continue
                source_kind = infer_source_kind(url, title, snippet)
                stance = infer_stance(title, snippet)
                official_score = official_likelihood(source_kind, title, snippet)
                all_results.append(
                    OfficialSearchResult(
                        search_query=query,
                        search_type=search_type,
                        title=title,
                        snippet=snippet,
                        url=url,
                        domain=get_domain(url),
                        source_kind=source_kind,
                        subject_type=plan["subject_type"],
                        subject_match=subject_match,
                        similarity=round(similarity, 4),
                        stance=stance,
                        official_likelihood=official_score,
                        authority_score=authority_score(similarity, stance, official_score),
                        crawled_at=now_text(),
                    )
                )
            time.sleep(delay)

    deduped: dict[str, OfficialSearchResult] = {}
    for item in all_results:
        old = deduped.get(item.url)
        if old is None or item.authority_score > old.authority_score:
            deduped[item.url] = item
    results = sorted(deduped.values(), key=lambda item: item.authority_score, reverse=True)

    return {
        "input_text": text,
        "query_plan": plan,
        "results": [asdict(item) for item in results],
        "failures": failures,
        "query_statuses": query_statuses,
        "summary": summarize_results(results),
    }


def summarize_results(results: list[OfficialSearchResult]) -> dict[str, Any]:
    if not results:
        return {
            "best_stance": "no_result",
            "best_authority_score": 0.0,
            "official_refute_count": 0,
            "official_support_count": 0,
            "message": "未检索到可比较的官方网页或新闻结果。",
        }
    strong_kinds = {"government_official", "factcheck_or_refute", "official_media", "possible_official_site"}
    refutes = [
        item
        for item in results
        if item.stance == "official_refute"
        and item.source_kind in strong_kinds
        and item.subject_match
        and item.official_likelihood >= 0.6
        and item.authority_score >= 0.45
    ]
    supports = [
        item
        for item in results
        if item.stance == "official_support"
        and item.source_kind in strong_kinds
        and item.subject_match
        and item.official_likelihood >= 0.6
        and item.authority_score >= 0.45
        and (
            item.similarity >= 0.30
            or (
                item.source_kind in {"government_official", "official_media"}
                and item.authority_score >= 0.35
                and item.similarity >= 0.08
            )
        )
    ]
    product_page_supports = [
        item
        for item in results
        if item.source_kind == "possible_official_site"
        and item.subject_match
        and item.official_likelihood >= 0.6
        and item.similarity >= 0.45
    ]
    best = results[0]
    if refutes:
        message = "官方网页/权威新闻中发现辟谣、澄清或反驳信号。"
        best_stance = "official_refute"
    elif supports or product_page_supports:
        message = "官方网页/权威新闻中发现证实、公告、通报或高相关官网页面信号。"
        best_stance = "official_support"
    else:
        message = "检索到相关网页/新闻，但暂未形成明确官方支持或官方反驳。"
        best_stance = "uncertain"
    return {
        "best_stance": best_stance,
        "best_authority_score": best.authority_score,
        "official_refute_count": len(refutes),
        "official_support_count": len(supports) + len(product_page_supports),
        "message": message,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "search_query",
        "search_type",
        "title",
        "snippet",
        "url",
        "domain",
        "source_kind",
        "subject_type",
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
    parser = argparse.ArgumentParser(description="Search official web pages and news for claim verification.")
    parser.add_argument("--text", required=True)
    parser.add_argument("--max-queries", type=int, default=6)
    parser.add_argument("--max-results-per-query", type=int, default=5)
    parser.add_argument("--search-types", default="web,news", help="Comma-separated values: web,news")
    parser.add_argument("--delay", type=float, default=0.8)
    parser.add_argument("--timeout", type=int, default=12)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUTPUT_DIR / "official_web_news_results.json")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUTPUT_DIR / "official_web_news_results.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.dry_run:
        print(json.dumps(build_official_queries(args.text, max_queries=args.max_queries), ensure_ascii=False, indent=2))
        return
    search_types = [item.strip() for item in args.search_types.split(",") if item.strip()]
    result = run_official_web_news_search(
        args.text,
        max_queries=args.max_queries,
        max_results_per_query=args.max_results_per_query,
        search_types=search_types,
        delay=args.delay,
        timeout=args.timeout,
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
