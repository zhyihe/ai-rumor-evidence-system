from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from ai_rumor_evidence_system.subject_registry import match_subject_registry, registry_queries
from ai_rumor_evidence_system.historical_vector_retrieval import retrieve_vector_rumors
from ai_rumor_evidence_system.claim_category import classify_claim_category
from ai_rumor_evidence_system.time_utils import extract_time_context


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RUMOR_CSV = ROOT / "ai_rumor_evidence_system" / "output" / "all_rumor_dataset.csv"

STRONG_HISTORY_MATCH = 0.35
WEAK_HISTORY_MATCH = 0.12

COMMON_LOCATION_ALIASES = [
    "北京",
    "上海",
    "天津",
    "重庆",
    "广州",
    "深圳",
    "杭州",
    "南京",
    "武汉",
    "成都",
    "西安",
    "郑州",
    "长沙",
    "合肥",
    "福州",
    "厦门",
    "济南",
    "青岛",
    "沈阳",
    "大连",
    "哈尔滨",
    "长春",
    "石家庄",
    "太原",
    "南昌",
    "南宁",
    "昆明",
    "贵阳",
    "兰州",
    "银川",
    "西宁",
    "乌鲁木齐",
    "呼和浩特",
    "海口",
    "三亚",
    "苏州",
    "宁波",
    "无锡",
    "佛山",
    "东莞",
]

EVENT_SYNONYM_GROUPS = [
    ["去世", "死亡", "逝世", "身亡"],
    ["离婚", "婚外", "婚外情", "外遇", "出轨", "婚内出轨", "隐婚", "私生子"],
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

PERSON_REPUTATION_EVENT_WORDS = [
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
    "被捕",
    "逮捕",
    "违法",
    "犯罪",
    "封杀",
    "吸毒",
    "嫖娼",
    "偷税",
    "代孕",
]

PERSON_EVENT_CONNECTORS = [
    "有",
    "被曝",
    "曝出",
    "传出",
    "疑似",
    "涉嫌",
    "因为",
    "因",
    "已经",
    "确认",
]

PUBLIC_PERSON_CONTEXT_WORDS = ["明星", "艺人", "演员", "歌手", "导演", "主持人", "网红", "主播", "公众人物", "工作室", "经纪公司"]

SUBJECT_BOUNDARY_WORDS = [
    "今天",
    "今晚",
    "明天",
    "昨日",
    "近日",
    "最近",
    "已经",
    "正在",
    "将",
    "发生",
    "发布",
    "宣布",
    "确认",
    "通知",
    "通报",
    "要求",
    "全部",
    "全面",
    "强制",
    "禁止",
    "去世",
    "死亡",
    "逝世",
    "身亡",
    "离婚",
    "婚外",
    "婚外情",
    "外遇",
    "出轨",
    "被抓",
    "被拘",
    "封杀",
    "倒闭",
    "破产",
    "爆炸",
    "事故",
    "遇险",
    "暴乱",
    "骚乱",
    "冲突",
    "袭击",
    "持刀",
    "砍人",
    "伤人",
    "地震",
    "火灾",
    "停课",
    "停运",
    "替代",
]


@dataclass(frozen=True)
class RumorSample:
    row: dict[str, str]
    text: str
    tokens: Counter[str]

    def to_public(self, score: float) -> dict[str, Any]:
        return {
            "rumor_id": self.row.get("rumor_id", ""),
            "source_dataset": self.row.get("source_dataset", ""),
            "source_type": self.row.get("source_type", ""),
            "platform": self.row.get("platform", ""),
            "title": self.row.get("title", ""),
            "claim_text": self.row.get("claim_text", ""),
            "url": self.row.get("url", ""),
            "publish_time": self.row.get("publish_time", ""),
            "check_time": self.row.get("check_time", ""),
            "category": self.row.get("category", ""),
            "keyword": self.row.get("keyword", ""),
            "similarity": round(score, 4),
            "snippet": self.text[:220],
        }


def normalize(value: str) -> str:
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


def cosine(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a[key] * b[key] for key in set(a) & set(b))
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


@lru_cache(maxsize=2)
def load_historical_rumors(path: str = str(DEFAULT_RUMOR_CSV)) -> tuple[RumorSample, ...]:
    csv_path = Path(path)
    if not csv_path.exists():
        return tuple()

    rows: list[RumorSample] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            text = " ".join(
                part
                for part in [
                    row.get("title", ""),
                    row.get("claim_text", ""),
                    row.get("content", ""),
                    row.get("category", ""),
                    row.get("keyword", ""),
                ]
                if part
            ).strip()
            if text:
                rows.append(RumorSample(row=row, text=text, tokens=ngrams(text)))
    return tuple(rows)


def retrieve_historical_rumors(query: str, limit: int = 8) -> list[dict[str, Any]]:
    query_tokens = ngrams(query)
    scored: list[tuple[float, RumorSample]] = []
    for item in load_historical_rumors():
        score = cosine(query_tokens, item.tokens)
        if score >= WEAK_HISTORY_MATCH:
            scored.append((score, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item.to_public(score) for score, item in scored[: max(1, min(limit, 20))]]


def related_event_terms(text: str) -> list[str]:
    terms: list[str] = []
    for group in EVENT_SYNONYM_GROUPS:
        if any(word in text for word in group):
            for word in group:
                if word not in terms:
                    terms.append(word)
    for term in extract_claim_event_terms(text, max_terms=8):
        if term not in terms:
            terms.append(term)
    return terms


def historical_candidate_related(query: str, facts: dict[str, Any], item: dict[str, Any]) -> bool:
    sample_text = " ".join(
        str(item.get(key) or "")
        for key in ["title", "claim_text", "snippet", "category", "keyword", "platform"]
    )
    subjects = [str(value) for value in facts.get("subjects") or [] if str(value)]
    event_terms = related_event_terms(query)

    if subjects and not any(subject in sample_text for subject in subjects):
        return False
    if event_terms and not any(term in sample_text for term in event_terms):
        return False
    return True


def filter_related_history_matches(query: str, facts: dict[str, Any], items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not (facts.get("subjects") or related_event_terms(query)):
        return items
    return [item for item in items if historical_candidate_related(query, facts, item)]


def _dedupe_keep_order(items: list[str]) -> list[str]:
    cleaned: list[str] = []
    for item in items:
        item = (item or "").strip()
        previous = None
        while item and item != previous:
            previous = item
            item = re.sub(r"^(网传|据称|近日|最近|今天|昨日|明天|已经|在全国|全国|在|某)", "", item).strip()
            item = re.sub(r"(已经|正在|将要|可以|完全|强制|疑似|涉嫌|被曝|曝出|传出|确认|有|因|因为)$", "", item).strip()
            for boundary in SUBJECT_BOUNDARY_WORDS:
                index = item.find(boundary)
                if index > 0:
                    item = item[:index].strip()
                    break
        if item in {"公司", "企业", "平台", "医院", "学校", "政府", "官方", "部门", "工作室"}:
            continue
        if item and item not in cleaned:
            cleaned.append(item)
    return cleaned


def extract_person_reputation_subjects(text: str) -> list[str]:
    event_words = sorted(PERSON_REPUTATION_EVENT_WORDS, key=len, reverse=True)
    suffix_words = sorted([*PERSON_EVENT_CONNECTORS, *event_words, "被", "了"], key=len, reverse=True)
    prefix_pattern = re.compile(r"^(网传|据说|爆料|有人说|消息称|传闻|近日|今天|昨天|明天|刚刚|传)")
    subjects: list[str] = []
    for event in event_words:
        for match in re.finditer(re.escape(event), text):
            prefix = text[max(0, match.start() - 12) : match.start()]
            prefix_match = re.search(r"[\u4e00-\u9fff]{2,12}$", prefix)
            if not prefix_match:
                continue
            name = prefix_match.group(0)
            previous = None
            while name and name != previous:
                previous = name
                name = prefix_pattern.sub("", name)
                for suffix in suffix_words:
                    if name.endswith(suffix):
                        name = name[: -len(suffix)]
                        break
            if len(name) > 4:
                name = name[-4:]
            if 2 <= len(name) <= 4 and name not in {"男子", "女子", "网友", "有人", "消息", "传闻", "明星", "艺人", "演员", "导演", "主播", "婚外", "外遇", "出轨"}:
                subjects.append(name)
    return _dedupe_keep_order(subjects)


def has_person_reputation_event(text: str) -> bool:
    return any(word in text for word in PERSON_REPUTATION_EVENT_WORDS)


def extract_core_facts(text: str) -> dict[str, Any]:
    clean = re.sub(r"\s+", " ", text).strip()
    time_context = extract_time_context(clean)
    times = time_context.get("raw_times") or re.findall(r"\d{4}年\d{1,2}月\d{1,2}日|\d{1,2}月\d{1,2}日|近日|最近|今天|昨日|明天", clean)
    locations = re.findall(r"[\u4e00-\u9fff]{1,10}(?:省|市|县|区|镇|村)", clean)
    for location in COMMON_LOCATION_ALIASES:
        if location in clean and location not in locations:
            locations.append(location)
    organizations = re.findall(
        r"[\u4e00-\u9fffA-Za-z0-9]{1,20}(?:公司|企业|集团|平台|银行|证券|券商|基金|保险|信托|期货|支付|医院|学校|大学|学院|中学|小学|幼儿园|政府|人民政府|警方|公安|官方|部门|委员会|工作室|卫健委|教育部|教育厅|教育局|考试院|法院|检察院|司法局|人社局|民政局|住建局|市场监管局|应急管理局)",
        clean,
    )
    people = extract_person_reputation_subjects(clean)
    claims = [item.strip() for item in re.split(r"[。！？!?；;]", clean) if len(item.strip()) >= 6][:4]
    return {
        "subjects": _dedupe_keep_order(organizations + people)[:8],
        "times": _dedupe_keep_order(times)[:5],
        "time_context": time_context,
        "locations": _dedupe_keep_order(locations)[:8],
        "claim_sentences": claims,
    }


def infer_subject_type(text: str, facts: dict[str, Any]) -> str:
    clean = normalize(text)
    subjects = facts.get("subjects") or []
    ai_deepfake_words = [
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
    ]
    routine_ai_product_release = (
        any(word in clean for word in ["公司", "企业", "平台", "模型", "产品", "工具", "开放体验", "上线", "发布"])
        and any(word in clean for word in ["AI", "人工智能", "生成式AI", "AIGC", "大模型"])
        and any(word in clean for word in ["发布", "上线", "开放", "开放体验", "推出", "发售"])
        and not any(word in clean for word in ["伪造", "换脸", "深度伪造", "造谣", "诈骗", "冒充", "虚假", "伪造声明", "伪造通报", "伪造截图"])
    )
    if routine_ai_product_release:
        return "company_or_product"
    if any(word in clean for word in ai_deepfake_words):
        return "ai_generated_deepfake"
    if any(word in clean for word in PUBLIC_PERSON_CONTEXT_WORDS):
        return "celebrity"
    if has_person_reputation_event(text) and any(2 <= len(str(subject)) <= 4 for subject in subjects):
        return "celebrity"
    if any(word in clean for word in ["医院", "医生", "医疗", "门诊", "急诊", "手术", "住院", "药", "药品", "药物", "处方药", "抗生素", "疫苗", "接种", "免疫", "病毒", "疫情", "传染病", "感染", "新冠", "流感", "卫健委", "疾控", "药监", "医保", "癌", "癌症", "肿瘤", "致癌", "致死", "有毒", "不孕", "流产", "后遗症", "诊断", "治疗", "治愈", "根治", "特效药", "神药", "偏方", "秘方", "停药", "停用", "紧急停用", "全部停用", "替代药", "降压", "降糖", "高血压", "糖尿病", "保健品", "替代医生"]):
        return "public_health"
    finance_words = ["银行", "央行", "人民银行", "金融", "金融监管", "金监", "证监会", "交易所", "上交所", "深交所", "北交所", "券商", "证券", "基金", "保险", "信托", "期货", "支付", "支付宝", "微信支付", "银行卡", "信用卡", "存款", "取款", "兑付", "挤兑", "贷款", "房贷", "车贷", "征信", "理财", "P2P", "非法集资", "爆雷", "跑路", "清退", "提现困难", "账户冻结", "支付异常", "降息", "降准", "LPR", "利率", "汇率", "外汇", "外汇管制", "股市", "股票", "A股", "港股", "美股", "涨停", "跌停", "暴涨", "暴跌", "市值", "内幕消息", "荐股", "保本", "高收益", "停牌", "退市", "虚拟货币", "比特币", "数字人民币"]
    if any(word in clean for word in finance_words):
        return "finance"
    policy_words = ["政策", "法律", "法规", "条例", "新规", "新政策", "政策调整", "规定", "通知", "全国", "强制", "禁止", "一律", "所有学生", "不能毕业", "取消学籍", "高考", "中考", "考研", "公务员考试", "国考", "省考", "教师资格", "招生", "录取", "学籍", "毕业", "教育部", "教育厅", "教育局", "考试院", "司法", "法院", "检察院", "判决", "判刑", "起诉", "批捕", "行政处罚", "拘留", "罚款", "服兵役", "兵役", "征兵", "入伍", "社保", "养老金", "人社", "低保", "民政", "婚姻登记", "结婚", "离婚", "领证", "结婚证", "离婚证", "户口本", "户口簿", "身份证", "全国通办", "异地办理", "补领", "户籍", "落户", "居住证", "住建", "房产证", "不动产", "公积金", "生育登记", "出生证明", "驾驶证", "行驶证", "车辆年检", "电动车上牌", "护照", "出入境", "营业执照", "个税", "税务", "网信", "实名制", "封禁账号", "未成年人"]
    disaster_words = ["地震", "余震", "台风", "暴雨", "暴雪", "洪水", "泥石流", "坍塌", "火灾", "爆炸", "事故", "伤亡", "遇难", "被困", "暴乱", "骚乱", "持刀", "砍人", "枪击", "恐袭", "踩踏", "学校事故"]
    if any(word in clean for word in policy_words) and not any(word in clean for word in disaster_words):
        return "policy_or_national_event"
    if any(word in clean for word in ["省", "市", "县", "区", "地震", "余震", "震级", "台风", "暴雨", "暴雪", "洪水", "洪涝", "内涝", "山洪", "泥石流", "山体滑坡", "滑坡", "塌方", "坍塌", "垮塌", "火灾", "爆炸", "爆燃", "燃气泄漏", "危化品", "事故", "遇险", "伤亡", "死伤", "遇难", "失踪", "被困", "救援", "景区", "索道", "游乐设施", "电梯", "踩踏", "暴乱", "骚乱", "群体性事件", "聚众", "冲突", "打砸", "持刀", "砍人", "伤人", "袭击", "枪击", "恐袭", "校园暴力", "校园安全", "高铁", "铁路", "列车", "地铁", "公交", "航班", "机场", "高速", "公路", "桥梁", "隧道", "封路", "停运", "封闭", "交通管制", "停课", "停电", "停水", "停气", "学校事故"]):
        return "region_or_public_event"
    if any(word in clean for word in ["公司", "企业", "集团", "厂商", "厂家", "制造商", "品牌", "商品", "产品", "发布", "发售", "开售", "手机", "电脑", "笔记本", "平板", "汽车", "电动车", "摩托车", "耳机", "手表", "相机", "电视", "空调", "冰箱", "洗衣机", "热水器", "油烟机", "电饭煲", "扫地机器人", "净水器", "芯片", "显卡", "处理器", "软件", "系统", "路由器", "服务器", "家电", "家具", "杯子", "水杯", "保温杯", "餐具", "厨具", "箱包", "服装", "衣服", "鞋", "玩具", "文具", "纸巾", "洗发水", "洗衣液", "牙膏", "护肤品", "化妆品", "食品", "饮料", "零食", "奶粉", "母婴", "药品", "保健品", "医疗器械", "运动用品", "体育用品", "iphone", "ipone", "apple", "苹果", "裁员", "倒闭", "上市", "公告"]):
        return "company_or_product"
    if any(word in clean for word in policy_words):
        return "policy_or_national_event"
    return "general"


def extract_claim_event_terms(text: str, max_terms: int = 4) -> list[str]:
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
        "事故",
        "遇险",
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
        "网信",
        "实名制",
        "封禁账号",
        "未成年人",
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


def add_query(queries: list[str], query: str) -> None:
    query = re.sub(r"\s+", " ", query).strip()
    if query and query not in queries:
        queries.append(query)


def build_weibo_authority_plan(query: str, facts: dict[str, Any]) -> list[dict[str, Any]]:
    registry_matches = match_subject_registry(query, facts)
    if registry_matches:
        facts["authority_subject_matches"] = registry_matches
    subject_type = infer_subject_type(query, facts)
    claim_category = facts.get("claim_category") or {}
    subjects = facts.get("subjects") or []
    locations = facts.get("locations") or []
    first_registry_subject = str(registry_matches[0].get("subject_name") or "") if registry_matches else ""
    first_subject = subjects[0] if subjects else first_registry_subject
    if subject_type == "general" and registry_matches:
        subject_type = str(registry_matches[0].get("subject_type") or subject_type)
    first_location = locations[0] if locations else ""
    event_terms = extract_claim_event_terms(query)
    if subject_type != "company_or_product":
        event_terms = [term for term in event_terms if term not in {"发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"}]
    event_part = " ".join(event_terms)
    time_context = facts.get("time_context") or {}
    time_terms = [str(item) for item in (time_context.get("query_terms") or []) if str(item).strip()]

    if subject_type == "celebrity":
        queries = []
        if event_part:
            add_query(queries, f"{first_subject} {event_part} 辟谣")
            add_query(queries, f"{first_subject} {event_part} 声明")
            add_query(queries, f"{first_subject} 工作室 {event_part}")
        add_query(queries, f"{first_subject} 工作室 辟谣")
        add_query(queries, f"{first_subject} 工作室 声明")
        add_query(queries, f"{first_subject} 本人 微博 声明")
        add_query(queries, f"{first_subject} 经纪公司 公告")
        sources = ["明星本人微博", "明星工作室微博", "经纪公司公告", "警方或法院通报"]
        official_web_sources = ["明星/工作室认证账号主页", "经纪公司官网或公告", "法院/警方通报", "主流媒体采访或更正报道"]
    elif subject_type == "region_or_public_event":
        target = first_location or first_subject
        queries = []
        if event_part:
            add_query(queries, f"{target} {event_part} 辟谣")
            add_query(queries, f"{target} {event_part} 通报")
        add_query(queries, f"{target} 发布 辟谣")
        add_query(queries, f"{target} 公安 通报")
        add_query(queries, f"{target} 应急管理 通报")
        add_query(queries, f"{target} 卫健委 教育局 通报")
        sources = ["地方发布", "当地政府微博", "公安/网警", "应急/卫健委/教育局等主管部门"]
        official_web_sources = ["当地人民政府官网", "地方发布公众号/微博", "公安局/网警通报", "应急管理局/卫健委/教育局官网"]
    elif subject_type == "company_or_product":
        target = first_subject or (facts.get("claim_sentences") or [query[:24]])[0][:24]
        regulator_queries = []
        is_product_release = any(word in query for word in ["发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"])
        if any(word in query for word in ["医院", "医生", "医疗", "药品", "诊断", "卫健"]):
            regulator_queries.extend([f"{target} 卫健委 通报", f"{target} 国家药监局 公告"])
        if any(word in query for word in ["全国", "强制", "政策", "规定"]):
            regulator_queries.extend([f"{target} 主管部门 通知", f"{target} 强制使用 辟谣"])
        queries = []
        if is_product_release:
            add_query(queries, f"{query} 官网")
            add_query(queries, f"{query} 官方")
            add_query(queries, f"{target} {event_part} 官网")
            add_query(queries, f"{target} {event_part} 发布")
            add_query(queries, f"{target} {event_part} 上市")
        elif event_part:
            add_query(queries, f"{target} {event_part} 辟谣")
            add_query(queries, f"{target} {event_part} 声明")
        if not is_product_release:
            add_query(queries, f"{target} 官方微博 声明")
            add_query(queries, f"{target} 公司公告")
            add_query(queries, f"{target} 官网 公告")
            add_query(queries, f"{target} 监管部门 通报")
        for regulator_query in regulator_queries:
            add_query(queries, regulator_query)
        sources = ["公司官网", "公司官方微博", "上市公司公告", "监管部门公告", "相关主管部门微博/公告"]
        official_web_sources = ["公司官网新闻/公告", "公司官方微博", "上市公司公告平台", "市场监管/工信/卫健/药监等主管部门"]
    elif subject_type == "public_health":
        target = event_part or first_subject or (facts.get("claim_sentences") or [query[:24]])[0][:24]
        if (
            first_subject
            and event_part
            and first_subject != first_registry_subject
            and first_subject not in target
            and any(word in first_subject for word in ["医院", "卫健", "疾控", "药监", "医保"])
            and not any(word in first_subject for word in ["不需要", "不用", "不要", "可以"])
        ):
            target = f"{first_subject} {event_part}"
        queries = []
        if event_part:
            add_query(queries, f"{target} 卫健委 辟谣")
            add_query(queries, f"{target} 卫健委 通报")
            add_query(queries, f"{target} 疾控 辟谣")
            add_query(queries, f"{target} 医院 声明")
            add_query(queries, f"{target} 药监局 公告")
            add_query(queries, f"{target} 医保局 通知")
        if any(word in query for word in ["疫苗", "接种", "免疫", "疫情", "传染病", "病毒", "感染", "新冠", "流感"]):
            add_query(queries, f"{target} 国家疾控局 通报")
            add_query(queries, f"{target} 中国疾控 辟谣")
        if any(word in query for word in ["药", "药品", "药物", "处方药", "抗生素", "特效药", "保健品", "医疗器械"]):
            add_query(queries, f"{target} 国家药监局 公告")
            add_query(queries, f"{target} 药监局 辟谣")
        if any(word in query for word in ["医保", "报销", "医保目录"]):
            add_query(queries, f"{target} 国家医保局 通知")
        add_query(queries, f"{target} 国家卫健委 通报")
        add_query(queries, f"{target} 疾控中心 辟谣")
        add_query(queries, f"{target} 官方 声明")
        sources = ["国家卫健委/地方卫健委", "国家疾控局/中国疾控中心", "医院官网/官方微博", "国家药监局", "国家医保局", "主流媒体"]
        official_web_sources = ["国家卫健委/地方卫健委官网", "国家疾控局/中国疾控中心", "医院官网/官方微博", "国家药监局官网", "国家医保局官网", "主流媒体"]
    elif subject_type == "finance":
        target = event_part or first_subject or (facts.get("claim_sentences") or [query[:24]])[0][:24]
        if first_subject and event_part and first_subject not in target and first_subject != first_registry_subject:
            target = f"{first_subject} {event_part}"
        queries = []
        if event_part:
            add_query(queries, f"{target} 官方 公告")
            add_query(queries, f"{target} 辟谣")
            add_query(queries, f"{target} 风险提示")
        if any(word in query for word in ["银行", "存款", "取款", "兑付", "挤兑", "倒闭", "破产", "取不出钱", "无法取出"]):
            add_query(queries, f"{target} 国家金融监督管理总局 通报")
            add_query(queries, f"{target} 金融监管局 风险提示")
            add_query(queries, f"{target} 中国人民银行 通报")
            add_query(queries, f"{target} 银行 官网 公告")
        if any(word in query for word in ["理财", "信托", "保险", "P2P", "非法集资", "爆雷", "跑路", "清退", "提现困难", "高收益", "保本"]):
            add_query(queries, f"{target} 国家金融监督管理总局 风险提示")
            add_query(queries, f"{target} 地方金融监管局 风险提示")
            add_query(queries, f"{target} 公安 通报")
            add_query(queries, f"{target} 非法集资 辟谣")
        if any(word in query for word in ["股票", "股市", "A股", "港股", "美股", "涨停", "跌停", "暴涨", "暴跌", "停牌", "退市", "内幕消息", "荐股", "基金", "证券", "券商"]):
            add_query(queries, f"{target} 证监会 通报")
            add_query(queries, f"{target} 交易所 公告")
            add_query(queries, f"{target} 上交所 深交所 公告")
            add_query(queries, f"{target} 上市公司 公告")
        if any(word in query for word in ["贷款", "房贷", "车贷", "征信", "信用卡", "账户冻结", "支付异常", "银行卡"]):
            add_query(queries, f"{target} 中国人民银行 通知")
            add_query(queries, f"{target} 征信中心 公告")
            add_query(queries, f"{target} 银行 官方 公告")
            add_query(queries, f"{target} 支付机构 公告")
        if any(word in query for word in ["降息", "降准", "LPR", "利率", "数字人民币"]):
            add_query(queries, f"{target} 中国人民银行 公告")
            add_query(queries, f"{target} 央行 公告")
        if any(word in query for word in ["汇率", "外汇", "外汇管制"]):
            add_query(queries, f"{target} 国家外汇管理局 通知")
            add_query(queries, f"{target} 外汇局 公告")
        if any(word in query for word in ["虚拟货币", "比特币", "数字藏品", "区块链"]):
            add_query(queries, f"{target} 中国人民银行 风险提示")
            add_query(queries, f"{target} 金融监管 风险提示")
            add_query(queries, f"{target} 公安 通报")
        add_query(queries, f"{target} 中国人民银行")
        add_query(queries, f"{target} 国家金融监督管理总局")
        add_query(queries, f"{target} 证监会")
        add_query(queries, f"{target} 新华社")
        sources = ["中国人民银行/国家外汇管理局", "国家金融监督管理总局/地方金融监管局", "证监会/证券交易所", "银行/券商/基金/保险/支付机构官网", "公安/处非办风险提示", "权威财经媒体"]
        official_web_sources = ["中国人民银行官网", "国家金融监督管理总局官网", "证监会/交易所公告", "国家外汇管理局官网", "金融机构官网", "新华社/权威财经媒体"]
    elif subject_type == "ai_generated_deepfake":
        target = event_part or first_subject or (facts.get("claim_sentences") or [query[:28]])[0][:28]
        if first_subject and event_part and first_subject not in target and first_subject != first_registry_subject:
            target = f"{first_subject} {event_part}"
        queries = []
        add_query(queries, f"{target} 辟谣")
        add_query(queries, f"{target} 澄清")
        add_query(queries, f"{target} 官方 声明")
        add_query(queries, f"{target} AI造谣")
        add_query(queries, f"{target} 深度伪造")
        add_query(queries, f"{target} 网信办 通报")
        add_query(queries, f"{target} 公安 通报")
        add_query(queries, f"{target} 平台 处置")
        if any(word in query for word in ["明星", "艺人", "演员", "歌手", "公众人物", "换脸", "视频", "照片", "图片"]):
            add_query(queries, f"{target} 工作室 声明")
            add_query(queries, f"{target} 本人 微博 澄清")
            add_query(queries, f"{target} 经纪公司 声明")
        if any(word in query for word in ["领导", "官员", "政府", "警方", "通报", "政策", "文件", "公告", "声明"]):
            add_query(queries, f"{target} 政府官网 通报")
            add_query(queries, f"{target} 主管部门 声明")
            add_query(queries, f"{target} 网信办 辟谣")
        if any(word in query for word in ["语音", "录音", "克隆声音", "冒充", "亲友", "客服", "领导", "转账", "诈骗", "借钱"]):
            add_query(queries, f"{target} 公安 反诈 通报")
            add_query(queries, f"{target} 国家反诈中心 提醒")
        if any(word in query for word in ["地震", "火灾", "爆炸", "洪水", "事故", "坠机", "伤亡", "遇难"]):
            add_query(queries, f"{target} 应急管理 通报")
            add_query(queries, f"{target} 当地政府 辟谣")
        add_query(queries, f"{target} 中国互联网联合辟谣平台")
        add_query(queries, f"{target} 新华社")
        add_query(queries, f"{target} 央视新闻")
        sources = ["被冒用主体官方账号/工作室", "公安/反诈/网信部门通报", "平台处置公告", "中国互联网联合辟谣平台", "新华社/央视等主流媒体", "原始素材或专业鉴伪结果"]
        official_web_sources = ["被冒用主体官网或认证账号", "公安/网信/反诈部门官网", "平台治理公告", "中国互联网联合辟谣平台", "新华社/央视新闻/人民网", "原始素材来源或鉴伪说明"]
    elif subject_type == "policy_or_national_event":
        target = event_part or first_subject or (facts.get("claim_sentences") or [query[:24]])[0][:24]
        if first_subject and event_part and first_subject not in target and first_subject != first_registry_subject:
            target = f"{first_subject} {event_part}"
        queries = []
        if event_part:
            add_query(queries, f"{target} 官方 通报")
            add_query(queries, f"{target} 辟谣")
            add_query(queries, f"{target} 政策 文件")
            add_query(queries, f"{target} 主管部门 通知")
        if any(word in query for word in ["高考", "中考", "考研", "公务员考试", "国考", "省考", "教师资格", "招生", "录取", "学籍", "毕业", "停课", "延期开学", "学校", "学生"]):
            add_query(queries, f"{target} 教育部 通知")
            add_query(queries, f"{target} 教育局 通报")
            add_query(queries, f"{target} 考试院 公告")
        if any(word in query for word in ["案件", "判决", "判刑", "起诉", "批捕", "法院", "检察院", "司法"]):
            add_query(queries, f"{target} 法院 通报")
            add_query(queries, f"{target} 检察院 通报")
            add_query(queries, f"{target} 司法部 官方")
        if any(word in query for word in ["处罚", "行政处罚", "拘留", "罚款", "公安", "警方", "网络谣言", "造谣"]):
            add_query(queries, f"{target} 公安 通报")
            add_query(queries, f"{target} 网警 辟谣")
        if any(word in query for word in ["社保", "养老金", "就业", "职业资格", "人社"]):
            add_query(queries, f"{target} 人社部 通知")
            add_query(queries, f"{target} 人社局 公告")
        if any(word in query for word in ["低保", "婚姻登记", "结婚", "离婚", "领证", "结婚证", "离婚证", "民政"]):
            add_query(queries, f"{target} 民政部 通知")
            add_query(queries, f"{target} 民政局 公告")
            if first_location:
                add_query(queries, f"{first_location} 民政局 {target}")
                add_query(queries, f"{first_location} 婚姻登记 {target}")
        if any(word in query for word in ["户籍", "落户", "居住证", "户口本", "户口簿", "身份证"]):
            add_query(queries, f"{target} 公安部 通知")
            add_query(queries, f"{target} 公安局 公告")
            if first_location:
                add_query(queries, f"{first_location} 公安局 {target}")
        if any(word in query for word in ["房产证", "不动产", "住建", "公积金"]):
            add_query(queries, f"{target} 住建部 通知")
            add_query(queries, f"{target} 自然资源部 不动产")
            if any(word in query for word in ["公积金"]):
                add_query(queries, f"{target} 住房公积金 管理中心 通知")
        if any(word in query for word in ["生育登记", "出生证明"]):
            add_query(queries, f"{target} 卫健委 通知")
            add_query(queries, f"{target} 政务服务 公告")
        if any(word in query for word in ["驾驶证", "行驶证", "车辆年检", "电动车上牌"]):
            add_query(queries, f"{target} 公安交管 通知")
            add_query(queries, f"{target} 交警 公告")
        if any(word in query for word in ["护照", "出入境"]):
            add_query(queries, f"{target} 国家移民管理局 通知")
            add_query(queries, f"{target} 出入境 公告")
        if any(word in query for word in ["营业执照", "市场主体"]):
            add_query(queries, f"{target} 市场监管 通知")
            add_query(queries, f"{target} 政务服务 公告")
        if any(word in query for word in ["个税", "税务", "纳税"]):
            add_query(queries, f"{target} 税务总局 通知")
            add_query(queries, f"{target} 税务局 公告")
        if any(word in query for word in ["网信", "实名制", "封禁账号", "未成年人", "平台治理", "生成式AI"]):
            add_query(queries, f"{target} 网信办 通知")
            add_query(queries, f"{target} 平台 公告")
        add_query(queries, f"{target} 中国政府网")
        add_query(queries, f"{target} 主管部门 通知")
        add_query(queries, f"{target} 新华社")
        add_query(queries, f"{target} 央视新闻")
        sources = ["中国政府网", "主管部委官网", "教育部/考试院", "公安/法院/检察院", "人社/民政/住建/网信等主管部门", "新华社/人民日报/央视新闻"]
        official_web_sources = ["中国政府网/国务院政策文件库", "主管部委官网", "教育部/考试院官网", "公安/法院/检察院官网", "人社/民政/住建/网信等主管部门官网", "新华社/人民日报/央视新闻"]
    else:
        queries = [
            f"{query[:40]} 官方 声明",
            f"{query[:40]} 辟谣",
            f"{query[:40]} 通报",
        ]
        sources = ["事件主体官方账号", "主管部门", "主流媒体"]
        official_web_sources = ["事件主体官网或认证账号", "相关主管部门官网", "新华社/人民日报/央视等主流媒体"]

    web_queries = []
    base_target = first_subject or first_location or (facts.get("claim_sentences") or [query[:36]])[0][:36]
    if subject_type in {"public_health", "policy_or_national_event", "judicial", "ai_generated_deepfake"} and event_part:
        base_target = event_part
    for suffix in ["官网 声明", "官方 通报", "辟谣", "权威发布", "主管部门"]:
        candidate = f"{base_target} {suffix}".strip()
        if candidate and candidate not in web_queries:
            web_queries.append(candidate)

    registry_recommended_queries = registry_queries(registry_matches)
    if any(word in query for word in ["发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"]):
        merged_queries = [item for item in queries if item.strip()]
    elif subject_type == "public_health":
        merged_queries = [*[item for item in queries if item.strip()], *registry_recommended_queries]
    elif subject_type in {"policy_or_national_event", "judicial", "ai_generated_deepfake"}:
        merged_queries = [*[item for item in queries if item.strip()], *registry_recommended_queries]
    else:
        merged_queries = [*registry_recommended_queries, *[item for item in queries if item.strip()]]
    deduped_queries: list[str] = []
    for item in merged_queries:
        if item and item not in deduped_queries:
            deduped_queries.append(item)
    if time_terms:
        timed_queries: list[str] = []
        for item in deduped_queries[:8]:
            for time_term in time_terms[:2]:
                candidate = f"{item} {time_term}".strip()
                if candidate not in deduped_queries and candidate not in timed_queries:
                    timed_queries.append(candidate)
        deduped_queries = [*timed_queries, *deduped_queries]

    return [
        {
            "stage": "weibo_authority_check",
            "subject_type": subject_type,
            "claim_category": claim_category.get("category", ""),
            "claim_category_label": claim_category.get("label", ""),
            "claim_category_sources": claim_category.get("primary_sources", []),
            "registry_matches": registry_matches,
            "recommended_sources": sources,
            "official_web_sources": official_web_sources,
            "recommended_queries": deduped_queries,
            "recommended_web_queries": web_queries[:6],
            "rule": "只有事件主体或相关主管部门明确证实，才算权威支持；普通自媒体转述不算。",
        }
    ]


def risk_from_history(max_similarity: float) -> tuple[float, str]:
    if max_similarity >= STRONG_HISTORY_MATCH:
        return 0.85, "高谣言风险"
    if max_similarity >= WEAK_HISTORY_MATCH:
        return 0.45, "中等谣言风险"
    return 0.15, "待核验"


def evaluate_claim(title: str = "", content: str = "", limit: int = 8) -> dict[str, Any]:
    query = f"{title}\n{content}".strip()
    facts = extract_core_facts(query)
    facts["authority_subject_matches"] = match_subject_registry(query, facts)
    facts["claim_category"] = classify_claim_category(query, facts)
    matches = filter_related_history_matches(query, facts, retrieve_historical_rumors(query, limit=limit * 3))
    vector_matches = filter_related_history_matches(query, facts, retrieve_vector_rumors(query, limit=limit * 3))
    matches = matches[:limit]
    vector_matches = vector_matches[:limit]
    max_similarity = max((float(item.get("similarity") or 0) for item in matches), default=0.0)
    vector_max_similarity = max((float(item.get("vector_similarity") or 0) for item in vector_matches), default=0.0)
    rumor_score, rumor_risk = risk_from_history(max_similarity)
    strong_hit = max_similarity >= STRONG_HISTORY_MATCH

    if strong_hit:
        decision_path = "step1_historical_rumor_hit"
        reasons = [
            "输入内容与历史谣言样本库存在较高相似度。",
            "历史谣言样本主要来自辟谣平台、事实核查数据和已整理的谣言样本；字符相似或向量相似强命中后可作为高风险依据。",
        ]
        next_steps: list[dict[str, Any]] = []
    else:
        decision_path = "step2_need_weibo_authority_check"
        reasons = [
            "历史谣言样本库未发现强相似命中，不能据此直接判定为谣言。",
            "下一步应按事实主体去微博或官方渠道查证：明星看本人/工作室，地区看地方发布/公安/主管部门，公司看官网/公告/官方微博。",
        ]
        next_steps = build_weibo_authority_plan(query, facts)

    return {
        "query": query,
        "core_facts": facts,
        "decision_path": decision_path,
        "rumor_score": round(rumor_score, 4),
        "rumor_risk": rumor_risk,
        "history_max_similarity": round(max_similarity, 4),
        "vector_max_similarity": round(vector_max_similarity, 4),
        "matched_historical_rumors": matches,
        "matched_vector_rumors": vector_matches,
        "authority_check_plan": next_steps,
        "reasons": reasons,
        "method": "第一步查历史谣言/辟谣样本库；未强命中时，第二步按事实主体去微博和官方渠道核验。",
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate a claim with historical rumor samples first.")
    parser.add_argument("--title", default="")
    parser.add_argument("--text", default="", help="Claim text to evaluate.")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--out", default="", help="Optional JSON output path.")
    args = parser.parse_args()

    result = evaluate_claim(title=args.title, content=args.text, limit=args.limit)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8-sig")
    print(output)


if __name__ == "__main__":
    main()
