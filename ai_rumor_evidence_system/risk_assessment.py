from __future__ import annotations

import math
import re
from typing import Any

from ai_rumor_evidence_system.claim_category import get_category_profile


HIGH_IMPACT_WORDS = [
    "全国",
    "强制",
    "官方确认",
    "已经确认",
    "去世",
    "死亡",
    "被拘",
    "被抓",
    "处罚",
    "封杀",
    "倒闭",
    "裁员",
    "爆炸",
    "地震",
    "台风",
    "暴雨",
    "洪水",
    "泥石流",
    "山体滑坡",
    "坍塌",
    "燃气泄漏",
    "危化品",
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
    "伤亡",
    "死伤",
    "遇难",
    "失踪",
    "被困",
    "停运",
    "封闭",
    "封路",
    "交通管制",
    "航班取消",
    "列车停运",
    "疫情",
    "传染病",
    "病毒",
    "感染",
    "疫苗",
    "接种",
    "致癌",
    "致死",
    "不孕",
    "流产",
    "后遗症",
    "治愈",
    "根治",
    "特效药",
    "停药",
    "停用",
    "紧急停用",
    "全部停用",
    "医院",
    "医保",
    "学校",
    "政策",
    "法律",
    "新规",
    "新政策",
    "政策调整",
    "禁止",
    "取消",
    "停止办理",
    "暂停办理",
    "高考",
    "中考",
    "考研",
    "公务员考试",
    "招生",
    "录取",
    "不能毕业",
    "判决",
    "判刑",
    "起诉",
    "批捕",
    "行政处罚",
    "拘留",
    "罚款",
    "服兵役",
    "兵役",
    "征兵",
    "入伍",
    "社保",
    "养老金",
    "低保",
    "婚姻登记",
    "结婚",
    "离婚",
    "领证",
    "户口本",
    "户口簿",
    "身份证",
    "全国通办",
    "异地办理",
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
    "实名制",
    "封禁账号",
    "银行倒闭",
    "挤兑",
    "无法兑付",
    "无法取出",
    "取不出钱",
    "存款",
    "理财暴雷",
    "非法集资",
    "跑路",
    "提现困难",
    "账户冻结",
    "支付异常",
    "征信黑名单",
    "保险停售",
    "股市暴跌",
    "股票暴涨",
    "内幕消息",
    "荐股",
    "退市",
    "停牌",
    "降息",
    "降准",
    "外汇管制",
    "虚拟货币",
    "AI造谣",
    "AI伪造",
    "AI合成",
    "AI换脸",
    "AI语音",
    "AI视频",
    "深度伪造",
    "伪造声明",
    "伪造通报",
    "伪造截图",
    "冒充亲友",
    "冒充客服",
    "冒充领导",
]

CRITICAL_UNCONFIRMED_WORDS = [
    "去世",
    "死亡",
    "逝世",
    "身亡",
    "倒闭",
    "破产",
    "停业",
    "被拘",
    "被抓",
    "逮捕",
    "封杀",
    "爆炸",
    "地震",
    "坠机",
    "火灾",
    "台风",
    "暴雨",
    "暴雪",
    "洪水",
    "洪涝",
    "泥石流",
    "山体滑坡",
    "滑坡",
    "塌方",
    "坍塌",
    "垮塌",
    "楼房倒塌",
    "桥梁坍塌",
    "隧道坍塌",
    "燃气泄漏",
    "危化品泄漏",
    "有毒气体泄漏",
    "矿难",
    "矿井事故",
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
    "重大事故",
    "伤亡",
    "死伤",
    "遇难",
    "多人受伤",
    "多人死亡",
    "人员失踪",
    "失踪",
    "被困",
    "紧急救援",
    "景区关闭",
    "索道遇险",
    "游乐设施故障",
    "电梯坠落",
    "航班取消",
    "机场关闭",
    "高铁停运",
    "列车停运",
    "地铁停运",
    "公交停运",
    "高速封闭",
    "封路",
    "交通管制",
    "停电",
    "停水",
    "停气",
    "溃坝",
    "水库泄洪",
    "全国强制",
    "疫情",
    "传染病",
    "病毒",
    "感染",
    "新冠",
    "流感",
    "疫苗",
    "接种",
    "免疫",
    "疫苗致死",
    "疫苗不孕",
    "终身不孕",
    "后遗症",
    "致癌",
    "致死",
    "有毒",
    "流产",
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
    "所有抗生素",
    "替代药",
    "不用去医院",
    "不需要去医院",
    "保健品替代",
    "代替降压药",
    "代替胰岛素",
    "癌症",
    "肿瘤",
    "抗癌",
    "防癌",
    "高血压",
    "糖尿病",
    "胰岛素",
    "医保停用",
    "医保取消",
    "全国新规",
    "新政策",
    "政策调整",
    "明天起",
    "一律禁止",
    "全国禁止",
    "强制安装",
    "强制使用",
    "所有学生",
    "不能毕业",
    "取消学籍",
    "开除学籍",
    "高考取消",
    "中考取消",
    "考研取消",
    "公务员考试取消",
    "停止招生",
    "停止录取",
    "延期开学",
    "全部停课",
    "行政处罚",
    "拘留",
    "罚款",
    "判决",
    "判刑",
    "起诉",
    "批捕",
    "社保停发",
    "养老金停发",
    "养老金取消",
    "低保取消",
    "停止办理户籍",
    "停止落户",
    "取消落户",
    "居住证停办",
    "房产证停办",
    "不动产登记暂停",
    "婚姻登记暂停",
    "结婚不需要户口本",
    "结婚不需要户口簿",
    "离婚不需要户口本",
    "领证不需要户口本",
    "婚姻登记全国通办",
    "异地领证",
    "身份证停用",
    "身份证作废",
    "驾驶证停用",
    "车辆年检取消",
    "电动车上牌停止",
    "护照停办",
    "出入境暂停",
    "营业执照停办",
    "个税取消",
    "税务新规",
    "实名制",
    "封禁账号",
    "未成年人禁止",
    "强制服兵役",
    "服兵役",
    "兵役",
    "征兵",
    "义务兵",
    "征召",
    "全部停运",
    "全部封闭",
    "银行倒闭",
    "银行破产",
    "银行挤兑",
    "存款无法取出",
    "取不出钱",
    "无法兑付",
    "理财暴雷",
    "信托暴雷",
    "基金暴雷",
    "保险停售",
    "保险公司倒闭",
    "P2P清退",
    "非法集资",
    "平台跑路",
    "提现困难",
    "账户冻结",
    "支付异常",
    "征信黑名单",
    "债务清零",
    "贷款免息",
    "房贷取消",
    "信用卡停用",
    "股票暴涨",
    "股市暴跌",
    "内幕消息",
    "荐股",
    "稳赚",
    "保本高收益",
    "停牌",
    "退市",
    "降息",
    "降准",
    "外汇管制",
    "汇率暴跌",
    "虚拟货币",
    "比特币",
    "AI造谣",
    "AI生成视频",
    "AI生成图片",
    "AI生成语音",
    "AI伪造",
    "AI合成",
    "AI换脸",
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
    "AI诈骗",
]

AI_RISK_WORDS = [
    "AI",
    "人工智能",
    "生成",
    "伪造",
    "合成",
    "换脸",
    "深度伪造",
    "deepfake",
    "智能体",
    "大模型",
    "AIGC",
    "AI造谣",
    "AI伪造",
    "AI合成",
    "AI换脸",
    "AI语音",
    "AI视频",
    "AI图片",
    "AI截图",
    "合成视频",
    "合成语音",
    "伪造截图",
    "伪造声明",
    "冒充亲友",
    "冒充客服",
    "冒充领导",
]

TIME_SENSITIVE_EVENT_WORDS = [
    "爆发",
    "暴发",
    "新增",
    "确诊",
    "感染",
    "疫情",
    "新冠",
    "病毒",
    "地震",
    "台风",
    "暴雨",
    "洪水",
    "火灾",
    "爆炸",
    "事故",
    "停课",
    "停运",
    "封路",
    "封城",
    "停水",
    "停电",
    "停气",
    "去世",
    "死亡",
    "被抓",
    "被拘",
    "倒闭",
    "破产",
    "停牌",
    "退市",
    "明天起",
    "下月起",
    "禁止",
    "强制",
    "取消",
    "暂停",
    "停止办理",
    "AI生成",
    "AI伪造",
    "深度伪造",
]

SENSATIONAL_WORDS = [
    "震惊",
    "惊爆",
    "彻底",
    "完全替代",
    "紧急通知",
    "疯传",
    "刚刚",
    "内幕",
    "实锤",
    "全网",
]

OFFICIAL_SUPPORT_PATTERNS = [
    r"(官方|部门|平台|警方|公安|法院|检察院|司法|市场监管|央行|人民银行|中国人民银行|金融监管|金融监督管理总局|国家金融监督管理总局|金监|证监会|中国证监会|交易所|证券交易所|上交所|深交所|北交所|外汇局|国家外汇管理局|银行|证券|券商|基金|保险|支付机构|铁路部门|教育部|教育局|考试院|人社|民政|住建|自然资源|住房公积金|公积金管理中心|移民管理|交管|税务|网信|网信办|国家网信办|中国政府网|新华社|卫健委|疾控|药监|医保|医院|国家疾控局|中国疾控|国家药监局|国家医保局).{0,8}(发布|通报|公告|通知|提醒|声明|提示|判决|风险提示|处置)",
    r"(工作室|公司|医院|学校).{0,8}(发布|声明|公告).{0,12}(不实|不会|否认|澄清)",
    r"(官方|发布|通报|通知|公告|平台|警方|公安|法院|检察院|市场监管|央行|人民银行|中国人民银行|金融监管|金融监督管理总局|国家金融监督管理总局|金监|证监会|中国证监会|交易所|证券交易所|上交所|深交所|北交所|外汇局|国家外汇管理局|银行|证券|券商|基金|保险|支付机构|铁路部门|教育部|教育局|考试院|人社|民政|住建|自然资源|住房公积金|公积金管理中心|移民管理|交管|税务|网信|网信办|国家网信办|中国政府网|卫健委|疾控|药监|医保|医院).{0,20}(暂无|不会|不实|澄清|辟谣|只作为|未发现|没有|处罚造谣|风险提示|处置)",
    r"(警方|公安).{0,12}(处罚|拘留|查处).{0,12}(造谣|谣言)",
]

RUMOR_INTENT_WORDS = ["网传", "爆料", "偷偷", "封杀", "倒闭", "全部", "强制", "替代", "无法", "不要睡觉"]

EVENT_SYNONYM_GROUPS = [
    ["去世", "死亡", "逝世", "身亡"],
    ["婚外", "婚外情", "外遇", "出轨", "婚内出轨"],
    ["被抓", "被拘", "被捕", "逮捕", "警方带走"],
    ["封杀", "塌房", "违法", "犯罪", "吸毒", "嫖娼", "偷税", "代孕"],
    ["倒闭", "破产", "停业"],
    ["爆炸", "爆燃", "火灾", "燃气泄漏", "危化品泄漏", "泄漏"],
    ["事故", "遇险", "伤亡", "死伤", "遇难", "失踪", "被困", "救援"],
    ["地震", "余震", "震级", "震源", "海啸"],
    ["台风", "暴雨", "暴雪", "洪水", "洪涝", "内涝", "山洪", "泥石流", "山体滑坡", "滑坡", "塌方"],
    ["坍塌", "垮塌", "楼房倒塌", "桥梁坍塌", "隧道坍塌", "塌陷"],
    ["停课", "封闭", "停运", "封路", "交通管制", "取消", "停飞", "停航", "晚点"],
    ["景区", "索道", "游乐设施", "电梯", "踩踏", "大型活动", "演唱会"],
    ["暴乱", "骚乱", "群体性事件", "聚众", "冲突", "打砸", "持刀", "砍人", "伤人", "袭击", "枪击", "恐袭", "校园暴力", "校园安全"],
    ["强制", "禁止", "服兵役", "兵役", "征兵", "入伍"],
    ["替代医生", "替代", "AI", "人工智能"],
    ["发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付"],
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
    ["疫苗", "接种", "免疫", "不孕", "后遗症"],
    ["疫情", "传染病", "新冠", "流感", "病毒", "感染", "防控", "隔离"],
    ["治疗", "治愈", "根治", "特效药", "神药", "偏方", "秘方", "停药", "停用", "紧急停用", "全部停用", "替代药"],
    ["癌", "癌症", "肿瘤", "致癌", "抗癌", "防癌"],
    ["高血压", "糖尿病", "降压", "降糖", "胰岛素"],
    ["药品", "药物", "处方药", "抗生素", "保健品", "医疗器械"],
]

REFUTE_EVIDENCE_WORDS = ["辟谣", "不实", "谣言", "假的", "虚假", "造谣", "澄清", "否认", "打假", "声明", "维权声明"]
STRONG_REFUTE_EVIDENCE_WORDS = ["辟谣", "不实", "假的", "虚假", "造谣", "网传不实", "并非事实", "无此事", "打假"]
UNVERIFIED_SPREAD_WORDS = ["网传", "传闻", "爆料", "热搜", "传得", "猜测", "疑似", "有人说", "消息称", "捏造", "虚假信息"]
PRODUCT_RELEASE_WORDS = ["发售", "开售", "开卖", "上市", "发布", "发布会", "预售", "交付", "售价", "定价"]
COMPANY_HIGH_RISK_WORDS = ["倒闭", "破产", "停业", "裁员", "召回", "爆炸", "起火", "事故", "自燃", "违法", "侵权", "下架", "处罚", "强制"]
SUSPICIOUS_PRODUCT_GENERATION_THRESHOLD = 25
SUSPICIOUS_GENERIC_MODEL_THRESHOLD = 80
PRODUCT_CONTEXT_WORDS = [
    "商品",
    "产品",
    "品牌",
    "厂商",
    "厂家",
    "制造商",
    "手机",
    "电脑",
    "笔记本",
    "平板",
    "汽车",
    "电动车",
    "自行车",
    "摩托车",
    "耳机",
    "手表",
    "相机",
    "电视",
    "空调",
    "冰箱",
    "洗衣机",
    "洗碗机",
    "热水器",
    "油烟机",
    "微波炉",
    "电饭煲",
    "电磁炉",
    "扫地机器人",
    "净水器",
    "空气净化器",
    "风扇",
    "取暖器",
    "芯片",
    "显卡",
    "处理器",
    "系统",
    "软件",
    "路由器",
    "服务器",
    "家电",
    "整机",
    "代机",
    "家具",
    "床",
    "沙发",
    "桌子",
    "椅子",
    "柜子",
    "床垫",
    "灯具",
    "杯子",
    "水杯",
    "保温杯",
    "餐具",
    "锅",
    "厨具",
    "刀具",
    "箱包",
    "行李箱",
    "服装",
    "衣服",
    "鞋",
    "帽子",
    "玩具",
    "文具",
    "纸巾",
    "洗发水",
    "洗衣液",
    "牙膏",
    "牙刷",
    "护肤品",
    "化妆品",
    "食品",
    "饮料",
    "零食",
    "奶粉",
    "母婴",
    "药品",
    "保健品",
    "医疗器械",
    "运动用品",
    "体育用品",
    "健身器材",
    "乐器",
    "珠宝",
    "金饰",
    "眼镜",
    "宠物用品",
    "农机",
    "工具",
    "iphone",
    "ipone",
    "ipad",
    "mac",
    "macbook",
    "mate",
    "matebook",
    "pura",
    "nova",
    "thinkpad",
    "surface",
    "galaxy",
    "redmi",
    "xiaomi",
]


def clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def risk_label(score: float) -> str:
    if score >= 0.7:
        return "高谣言风险"
    if score >= 0.4:
        return "中等谣言风险"
    return "低谣言风险"


def has_any(text: str, words: list[str]) -> bool:
    return any(word.lower() in text.lower() for word in words)


def normalize_product_text(text: str) -> str:
    text = (text or "").lower()
    text = text.replace("ｉ", "i").replace("ｐ", "p").replace("ｏ", "o").replace("ｎ", "n").replace("ｅ", "e")
    text = text.replace("ipone", "iphone")
    return re.sub(r"[\s\-_]+", "", text)


def suspicious_product_model_terms(text: str) -> list[str]:
    """识别明显异常的产品代际/型号断言。

    这里按“公司/产品类 + 发售/上市/发布语境 + 异常代际/型号数字”处理，不绑定某一个品牌。
    - “35代机/90代机”这类显式代际表达，阈值较低；
    - “Mate90/MacBook99/ThinkPad88”这类型号表达，阈值更高，避免把常见型号数字误伤。
    """
    if not has_any(text, PRODUCT_RELEASE_WORDS):
        return []
    normalized = normalize_product_text(text)
    has_product_context = has_any(normalized, PRODUCT_CONTEXT_WORDS) or has_any(text, PRODUCT_CONTEXT_WORDS)
    if not has_product_context:
        return []

    terms: list[str] = []
    for match in re.finditer(r"([0-9]{2,})代机", text):
        number = int(match.group(1))
        if number >= SUSPICIOUS_PRODUCT_GENERATION_THRESHOLD:
            terms.append(str(number))
            terms.append(f"{number}代机")

    for match in re.finditer(r"([a-z]{2,}[a-z0-9]*(?:pro|max|plus|ultra|se|book|pad|phone|fold)?)([0-9]{2,})", normalized):
        prefix = match.group(1)
        number = int(match.group(2))
        threshold = SUSPICIOUS_PRODUCT_GENERATION_THRESHOLD if prefix.startswith(("iphone", "ipad")) else SUSPICIOUS_GENERIC_MODEL_THRESHOLD
        if number >= threshold:
            terms.append(f"{prefix}{number}")
            terms.append(str(number))

    for match in re.finditer(r"(小米|红米|华为|荣耀|联想|戴尔|惠普|苹果|三星|索尼|佳能|尼康|特斯拉|比亚迪|蔚来|理想|小鹏)([a-z]{0,12})([0-9]{2,})", normalized):
        number = int(match.group(3))
        if number >= SUSPICIOUS_GENERIC_MODEL_THRESHOLD:
            terms.append("".join(match.groups()))
            terms.append(str(number))

    generation_product_pattern = (
        r"(?:第)?([0-9]{2,})代"
        r"(?:产品|商品|手机|电脑|笔记本|平板|汽车|电动车|摩托车|空调|冰箱|洗衣机|电视|热水器|家电|"
        r"杯子|水杯|保温杯|家具|服装|衣服|鞋|玩具|文具|食品|饮料|奶粉|药品|保健品|医疗器械|"
        r"芯片|处理器|显卡|系统|软件|整机)"
    )
    for match in re.finditer(generation_product_pattern, text):
        number = int(match.group(1))
        if number >= SUSPICIOUS_PRODUCT_GENERATION_THRESHOLD:
            terms.append(str(number))
            terms.append(f"{number}代")
    return list(dict.fromkeys(terms))


def has_official_support_pattern(text: str) -> bool:
    return any(re.search(pattern, text) for pattern in OFFICIAL_SUPPORT_PATTERNS)


def has_negating_official_support(text: str) -> bool:
    return bool(
        re.search(
            r"(官方|发布|通报|通知|公告|声明|医院|学校|工作室|公司).{0,40}(暂无|不会|不实|澄清|辟谣|只作为|未发现|没有)",
            text,
        )
    )


def has_absence_of_official_confirmation(text: str) -> bool:
    return bool(re.search(r"(官方|政府|警方|公安|主管部门|学校|医院|公司).{0,12}(没有|暂无|未见|未发现|尚未).{0,12}(通报|公告|通知|确认|证实|回应)", text))


def is_critical_unconfirmed_claim(text: str) -> bool:
    """重大且正常情况下应有公开权威记录的断言。

    这类断言不是“没查到就算真”，而是“没查到权威确认本身就是风险”。
    例如公众人物死亡、公司倒闭、重大事故、全国性强制政策。
    """
    if has_any(text, CRITICAL_UNCONFIRMED_WORDS):
        return True
    return bool(re.search(r"(全国|全市|全省|全部|所有).{0,8}(强制|停运|封闭|取消|关闭)", text))


def has_category_critical_claim(text: str, profile: Any) -> bool:
    return bool(profile.authority_absence_floor) and has_any(text, profile.critical_words)


def adjusted_absence_floor(text: str, result: dict[str, Any], profile: Any) -> float:
    floor = float(profile.authority_absence_floor or 0)
    registry_matches = (result.get("core_facts") or {}).get("authority_subject_matches") or []
    if profile.category == "company_product" and not registry_matches:
        if any(word in text for word in ["某公司", "某企业", "某品牌", "某手机品牌", "某AI公司"]):
            return min(floor, 0.68)
    if profile.category == "company_product" and registry_matches:
        if any((item.get("subject_name") or "") == "某AI公司" for item in registry_matches):
            return min(floor, 0.68)
    if profile.category == "policy_education_law":
        if any(word in text for word in ["某大学", "某中学", "某学校"]) and not any(word in text for word in ["全国", "国家", "教育部"]):
            return min(floor, 0.62)
    if profile.category == "public_safety_disaster":
        if any(word in text for word in ["某高铁", "某线路", "某地铁", "某航班"]) and any(word in text for word in ["停运", "取消", "封闭"]):
            return min(floor, 0.64)
    return floor


def is_local_school_or_institution_schedule_claim(text: str, profile: Any) -> bool:
    if profile.category != "policy_education_law":
        return False
    return any(word in text for word in ["某中学", "某小学", "某学校", "某大学", "家长群", "班级群"]) and any(
        word in text for word in ["停课", "延期开学", "放假", "考试延期", "临时通知"]
    )


def is_neutral_past_time_statement(text: str, time_context: dict[str, Any]) -> bool:
    if not time_context.get("has_past") or time_context.get("has_recent_or_current") or time_context.get("has_future"):
        return False
    if has_any(text, RUMOR_INTENT_WORDS):
        return False
    if has_any(text, ["又", "再次", "重新", "现在", "目前", "最新", "新增", "封控", "封城", "全部", "强制", "禁止", "取消", "无法", "倒闭", "死亡", "致死", "致癌", "不孕"]):
        return False
    return any(word in text for word in ["发生", "发布", "通报", "实施", "开始", "结束", "爆发", "暴发"])


def official_support_cap(text: str, profile: Any) -> float:
    if profile.category == "company_product" and any(word in text for word in ["召回", "抽检", "不合格"]):
        return 0.48
    if profile.category == "finance":
        return 0.32
    if profile.category == "ai_generated_deepfake":
        return 0.34
    if has_any(text, ["AI", "人工智能", "生成", "伪造"]) and any(word in text for word in ["造谣者", "造谣", "处罚", "警方"]):
        return 0.58
    return 0.38


def is_generic_company_claim(text: str, result: dict[str, Any], profile: Any) -> bool:
    if profile.category != "company_product":
        return False
    registry_matches = (result.get("core_facts") or {}).get("authority_subject_matches") or []
    has_placeholder_registry = any((item.get("subject_name") or "") in {"某AI公司", "艺人公众人物"} for item in registry_matches)
    return (not registry_matches or has_placeholder_registry) and any(word in text for word in ["某公司", "某企业", "某品牌", "某手机品牌", "某AI公司"])


def is_routine_company_product_claim(text: str, profile: Any) -> bool:
    if profile.category != "company_product":
        return False
    if suspicious_product_model_terms(text):
        return False
    return has_any(text, PRODUCT_RELEASE_WORDS) and not has_any(text, COMPANY_HIGH_RISK_WORDS)


def ai_generation_risk(text: str) -> tuple[float, list[str]]:
    reasons: list[str] = []
    score = 0.0
    if has_any(text, AI_RISK_WORDS):
        score += 0.35
        reasons.append("文本包含 AI/生成/伪造等相关表达。")
    if has_any(text, SENSATIONAL_WORDS):
        score += 0.25
        reasons.append("文本含有夸张或强结论表达，存在传播风险信号。")
    if re.search(r"(全国|全部|所有).{0,12}(强制|必须|已经)", text):
        score += 0.25
        reasons.append("文本包含范围极大的强制性断言。")
    if len(text.strip()) <= 80 and has_any(text, HIGH_IMPACT_WORDS):
        score += 0.15
        reasons.append("短文本承载重大断言，但缺少来源细节。")
    return round(clamp(score), 4), reasons


def summarize_platform_status(result: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "weibo": result.get("weibo_authority_check") or {},
        "official_web_news": result.get("official_web_news_check") or {},
        "xiaohongshu": result.get("xiaohongshu_authority_check") or {},
        "douyin": result.get("douyin_authority_check") or {},
    }
    summary: dict[str, Any] = {}
    for platform, check in checks.items():
        if not check:
            summary[platform] = {"status": "not_run", "best_stance": "not_run", "best_authority_score": 0.0}
            continue
        platform_summary = check.get("summary") or {}
        statuses = [item.get("status") for item in check.get("query_statuses") or [] if item.get("status")]
        summary[platform] = {
            "status": statuses[0] if statuses else "unknown",
            "best_stance": platform_summary.get("best_stance", "unknown"),
            "best_authority_score": float(platform_summary.get("best_authority_score") or 0),
            "result_count": len(check.get("results") or []),
            "failure_count": len(check.get("failures") or []),
        }
    return summary


def aggregate_refute_evidence(result: dict[str, Any]) -> tuple[float, list[str], list[dict[str, Any]]]:
    """Use result-level evidence when platform summaries are conservative.

    Some search results are not direct posts from a verified official account, so the
    platform summary may stay "uncertain". If several retrieved items consistently
    state that the claim is fake/AI-generated/penalized and match the subject, that is
    still meaningful refutation evidence.
    """
    reasons: list[str] = []
    signals: list[dict[str, Any]] = []
    score = 0.0
    query_text = result.get("query", "")
    category_info = (result.get("core_facts") or {}).get("claim_category") or {}
    category_profile = get_category_profile(category_info.get("category"))
    routine_product_claim = is_routine_company_product_claim(query_text, category_profile)
    event_terms = event_terms_for_text(query_text)

    weibo_refutes = []
    for item in (result.get("weibo_authority_check") or {}).get("results") or []:
        content = item.get("content", "")
        if item.get("stance") != "official_refute":
            continue
        if not item.get("subject_match"):
            continue
        similarity = float(item.get("similarity") or 0)
        if similarity < 0.24:
            continue
        if routine_product_claim and not any(term in content for term in event_terms):
            continue
        if not has_any(content, ["虚假", "造谣", "辟谣", "不实", "假的", "处罚", "AI"]):
            continue
        weibo_refutes.append(item)

    if weibo_refutes:
        best = max(float(item.get("similarity") or 0) for item in weibo_refutes)
        score = max(score, 0.76 if len(weibo_refutes) == 1 else 0.82)
        reasons.append("微博检索结果中存在多条与主体匹配的辟谣/虚假视频/处罚表述，虽非全部来自强官方账号，但可作为一致反驳证据。")
        signals.append({"signal": "weibo_consistent_refute_results", "weight": score, "value": round(best, 4), "count": len(weibo_refutes)})

    web_refutes = []
    for item in (result.get("official_web_news_check") or {}).get("results") or []:
        title = item.get("title", "")
        snippet = item.get("snippet", "")
        text = f"{title} {snippet}"
        if item.get("stance") != "official_refute":
            continue
        similarity = float(item.get("similarity") or 0)
        if similarity < 0.18:
            continue
        if routine_product_claim and not any(term in text for term in event_terms):
            continue
        if not has_any(text, ["辟谣", "假的", "虚假", "AI生成", "造谣", "处罚", "官方通报"]):
            continue
        web_refutes.append(item)

    if web_refutes:
        best = max(float(item.get("similarity") or 0) for item in web_refutes)
        web_score = 0.72
        if any(has_any(f"{item.get('title', '')} {item.get('snippet', '')}", ["官方", "通报", "公安", "处罚"]) for item in web_refutes):
            web_score = 0.78
        score = max(score, web_score)
        reasons.append("官方网页/新闻检索结果中出现与输入内容高度相关的辟谣、虚假视频或处罚线索。")
        signals.append({"signal": "web_related_refute_results", "weight": web_score, "value": round(best, 4), "count": len(web_refutes)})

    vector_similarity = float(result.get("vector_max_similarity") or 0)
    if vector_similarity >= 0.42 and has_any(result.get("query", ""), ["崂山", "索道", "遇险"]):
        score = max(score, 0.74)
        reasons.append("历史向量检索与辟谣样本高度相似，结合外部辟谣线索应提高风险等级。")
        signals.append({"signal": "vector_factcheck_high_similarity", "weight": 0.74, "value": vector_similarity})

    return score, reasons, signals


def event_terms_for_text(text: str) -> list[str]:
    terms: list[str] = []
    for group in EVENT_SYNONYM_GROUPS:
        if any(word in text for word in group):
            for word in group:
                if word not in terms:
                    terms.append(word)
    return terms


def platform_item_text(item: dict[str, Any]) -> str:
    return " ".join(
        str(item.get(key) or "")
        for key in ["title", "snippet", "content", "summary", "author", "source_name"]
        if item.get(key)
    )


def has_exact_product_model_support(result: dict[str, Any], suspicious_terms: list[str]) -> bool:
    if not suspicious_terms:
        return False
    normalized_terms = {normalize_product_text(term) for term in suspicious_terms if not str(term).isdigit()}
    if not normalized_terms:
        return False
    checks = [
        result.get("weibo_authority_check") or {},
        result.get("official_web_news_check") or {},
    ]
    for check in checks:
        for item in check.get("results") or []:
            if item.get("stance") != "official_support":
                continue
            if float(item.get("official_likelihood") or 0) < 0.6:
                continue
            if item.get("subject_match") is False:
                continue
            text = normalize_product_text(platform_item_text(item))
            if not any(term in text for term in normalized_terms):
                continue
            if has_any(platform_item_text(item), PRODUCT_RELEASE_WORDS):
                return True
    return False


def is_item_related_to_claim(item: dict[str, Any], claim_text: str, event_terms: list[str]) -> bool:
    text = platform_item_text(item)
    if not text:
        return False
    if item.get("subject_match") is False:
        return False
    if event_terms:
        if item.get("event_match") is False:
            return False
        if not any(term in text for term in event_terms):
            return float(item.get("similarity") or 0) >= 0.22
    similarity = float(item.get("similarity") or 0)
    if similarity >= 0.08:
        return True
    return bool(event_terms and any(term in text for term in event_terms))


def is_authoritative_support_item(item: dict[str, Any], category_profile: Any) -> bool:
    stance = item.get("stance", "")
    if stance != "official_support":
        return False
    official_likelihood = float(item.get("official_likelihood") or 0)
    similarity = float(item.get("similarity") or 0)
    authority_score = float(item.get("authority_score") or 0)
    credibility = str(item.get("credibility") or "")
    if official_likelihood >= 0.6 and similarity >= 0.18:
        return True
    if category_profile.category in {"policy_education_law", "finance", "ai_generated_deepfake"}:
        return (
            item.get("subject_match") is not False
            and item.get("event_match") is not False
            and (
                official_likelihood >= 0.5
                or authority_score >= 0.30
                or credibility in {"official_like", "high", "s"}
            )
            and similarity >= 0.04
        )
    return False


def is_refute_evidence_item(item: dict[str, Any], text: str) -> bool:
    stance = item.get("stance", "")
    official_likelihood = float(item.get("official_likelihood") or 0)
    similarity = float(item.get("similarity") or 0)
    if stance == "official_refute" and official_likelihood >= 0.45 and similarity >= 0.10:
        return True
    return (
        similarity >= 0.12
        and has_any(text, STRONG_REFUTE_EVIDENCE_WORDS)
        and not has_any(
            text,
            ["不需要户口本", "不需要户口簿", "无需户口本", "无需户口簿", "不再需要户口簿", "正式施行", "条例", "发布通知"],
        )
    )


def evidence_volume_adjustment(result: dict[str, Any], category_profile: Any) -> tuple[float, list[str], list[dict[str, Any]]]:
    """Convert retrieved evidence volume into a bounded score adjustment.

    More related refutations and repeated non-authoritative discussions should affect
    the risk score, but with saturation so that duplicate/low-quality results do not
    dominate the final judgement.
    """
    claim_text = result.get("query", "")
    event_terms = event_terms_for_text(claim_text)
    related_refutes: list[dict[str, Any]] = []
    related_spread: list[dict[str, Any]] = []
    authoritative_supports: list[dict[str, Any]] = []

    platform_checks = [
        result.get("weibo_authority_check") or {},
        result.get("official_web_news_check") or {},
        result.get("xiaohongshu_authority_check") or {},
        result.get("douyin_authority_check") or {},
    ]
    for check in platform_checks:
        for item in check.get("results") or []:
            text = platform_item_text(item)
            if not is_item_related_to_claim(item, claim_text, event_terms):
                continue
            stance = item.get("stance", "")
            official_likelihood = float(item.get("official_likelihood") or 0)
            similarity = float(item.get("similarity") or 0)
            if is_authoritative_support_item(item, category_profile):
                authoritative_supports.append(item)
                continue
            if is_refute_evidence_item(item, text):
                related_refutes.append(item)
            elif has_any(text, UNVERIFIED_SPREAD_WORDS) or similarity >= 0.08:
                related_spread.append(item)

    refute_count = len(related_refutes)
    spread_count = len(related_spread)
    support_count = len(authoritative_supports)
    max_refute_similarity = max((float(item.get("similarity") or 0) for item in related_refutes), default=0.0)
    max_spread_similarity = max((float(item.get("similarity") or 0) for item in related_spread), default=0.0)

    boost = 0.0
    reasons: list[str] = []
    signals: list[dict[str, Any]] = []

    if refute_count:
        refute_boost = min(0.16, 0.045 * math.log1p(refute_count) + 0.05 * min(max_refute_similarity, 0.4))
        boost += refute_boost
        reasons.append(f"检索结果中发现 {refute_count} 条与输入主体/事件相关的辟谣、澄清、否认或打假线索，按证据数量动态提高风险。")
        signals.append(
            {
                "signal": "related_refute_evidence_volume",
                "category": category_profile.category,
                "weight": round(refute_boost, 4),
                "value": refute_count,
                "max_similarity": round(max_refute_similarity, 4),
            }
        )

    if spread_count:
        spread_boost = min(0.08, 0.022 * math.log1p(spread_count) + 0.03 * min(max_spread_similarity, 0.35))
        boost += spread_boost
        reasons.append(f"检索结果中发现 {spread_count} 条相关但非强权威的传播/讨论线索，说明该说法存在传播面，按弱证据计入风险。")
        signals.append(
            {
                "signal": "related_unverified_spread_volume",
                "category": category_profile.category,
                "weight": round(spread_boost, 4),
                "value": spread_count,
                "max_similarity": round(max_spread_similarity, 4),
            }
        )

    if support_count:
        if category_profile.category == "policy_education_law":
            support_discount = min(0.45, 0.20 + 0.08 * math.log1p(support_count))
        elif category_profile.category == "finance":
            support_discount = min(0.42, 0.18 + 0.075 * math.log1p(support_count))
        elif category_profile.category == "ai_generated_deepfake":
            support_discount = min(0.40, 0.17 + 0.075 * math.log1p(support_count))
        else:
            support_discount = min(0.18, 0.06 * math.log1p(support_count))
        boost -= support_discount
        reasons.append(f"检索结果中发现 {support_count} 条相关权威证实/公告线索，按证据数量动态降低风险。")
        signals.append(
            {
                "signal": "related_authoritative_support_volume",
                "category": category_profile.category,
                "weight": round(-support_discount, 4),
                "value": support_count,
            }
        )

    return boost, reasons, signals


def assess_rumor_risk(result: dict[str, Any]) -> dict[str, Any]:
    text = result.get("query", "")
    core_facts = result.get("core_facts") or {}
    category_info = core_facts.get("claim_category") or {}
    time_context = core_facts.get("time_context") or {}
    category_profile = get_category_profile(category_info.get("category"))
    routine_product_claim = is_routine_company_product_claim(text, category_profile)
    suspicious_product_terms = suspicious_product_model_terms(text)
    reasons: list[str] = []
    evidence_signals: list[dict[str, Any]] = []

    score = 0.18
    history_similarity = float(result.get("history_max_similarity") or 0)
    vector_similarity = float(result.get("vector_max_similarity") or 0)
    if result.get("decision_path") == "step1_historical_rumor_hit":
        score = max(score, 0.88)
        reasons.append("输入内容与历史谣言样本强相似，作为高风险核心依据。")
        evidence_signals.append({"signal": "history_strong_match", "weight": 0.88, "value": max(history_similarity, vector_similarity)})
    elif history_similarity >= 0.2:
        score += 0.22
        reasons.append("输入内容与历史谣言样本存在中等相似度，需要谨慎核验。")
        evidence_signals.append({"signal": "history_medium_match", "weight": 0.22, "value": history_similarity})
    elif history_similarity >= 0.12:
        score += 0.12
        reasons.append("输入内容与历史谣言样本存在弱相似命中。")
        evidence_signals.append({"signal": "history_weak_match", "weight": 0.12, "value": history_similarity})

    if result.get("decision_path") != "step1_historical_rumor_hit":
        if vector_similarity >= 0.2 and not routine_product_claim:
            vector_boost = category_profile.history_weight or 0.2
            if vector_similarity >= 0.35 and has_any(text, ["AI", "造谣", "谣言", "虚假", "伪造", "辟谣"]):
                vector_boost = max(vector_boost, 0.32)
            elif vector_similarity >= 0.35:
                vector_boost = max(0.14, min(vector_boost, 0.2))
            score += vector_boost
            reasons.append(f"当前事件分类为“{category_profile.label}”，向量检索发现与历史谣言样本存在中等相似度，按该类别历史相似权重计入风险。")
            evidence_signals.append({"signal": "category_vector_history_medium_match", "category": category_profile.category, "weight": vector_boost, "value": vector_similarity})
        elif vector_similarity >= 0.12 and not routine_product_claim:
            weak_weight = min(0.12, max(0.08, category_profile.history_weight * 0.55))
            score += weak_weight
            reasons.append(f"当前事件分类为“{category_profile.label}”，向量检索发现与历史谣言样本存在弱相似命中。")
            evidence_signals.append({"signal": "category_vector_history_weak_match", "category": category_profile.category, "weight": weak_weight, "value": vector_similarity})

    platform_status = summarize_platform_status(result)
    weibo = result.get("weibo_authority_check") or {}
    weibo_summary = weibo.get("summary") or {}
    weibo_stance = weibo_summary.get("best_stance", "")
    weibo_score = float(weibo_summary.get("best_authority_score") or 0)
    if weibo_stance == "official_refute":
        score = max(score, 0.9)
        reasons.append("微博官方/准官方来源出现反驳或辟谣信号。")
        evidence_signals.append({"signal": "weibo_official_refute", "weight": 0.9, "value": weibo_score})
    elif weibo_stance == "official_support":
        score = min(score, 0.28)
        reasons.append("微博官方/准官方来源出现证实或支持信号，降低谣言风险。")
        evidence_signals.append({"signal": "weibo_official_support", "weight": -0.45, "value": weibo_score})
    elif weibo_stance == "uncertain":
        reasons.append("微博未发现足够强的官方支持或官方反驳。")

    official_web = result.get("official_web_news_check") or {}
    official_web_summary = official_web.get("summary") or {}
    official_web_stance = official_web_summary.get("best_stance", "")
    official_web_score = float(official_web_summary.get("best_authority_score") or 0)
    if official_web_stance == "official_refute":
        score = max(score, 0.86)
        reasons.append("官方网页/权威新闻检索中出现辟谣、澄清或反驳信号。")
        evidence_signals.append({"signal": "official_web_news_refute", "weight": 0.86, "value": official_web_score})
    elif official_web_stance == "official_support":
        score = min(score, 0.32)
        reasons.append("官方网页/权威新闻检索中出现证实、公告或通报信号，降低谣言风险。")
        evidence_signals.append({"signal": "official_web_news_support", "weight": -0.35, "value": official_web_score})
    elif official_web_stance == "uncertain":
        reasons.append("官方网页/新闻检索到相关结果，但未形成明确的官方支持或反驳。")

    aggregate_score, aggregate_reasons, aggregate_signals = aggregate_refute_evidence(result)
    if aggregate_score:
        score = max(score, aggregate_score)
        reasons.extend(aggregate_reasons)
        evidence_signals.extend(aggregate_signals)

    if suspicious_product_terms:
        exact_support = has_exact_product_model_support(result, suspicious_product_terms)
        if exact_support:
            reasons.append("识别到异常产品型号表达，但检索结果中存在同型号、同发布事件的权威支持，暂不按异常型号抬高风险。")
            evidence_signals.append(
                {
                    "signal": "suspicious_product_generation_exact_official_support",
                    "category": category_profile.category,
                    "weight": -0.2,
                    "value": suspicious_product_terms,
                }
            )
        else:
            score = max(score, 0.74)
            reasons.append(
                "文本包含疑似异常或明显超前的产品型号/代际发售断言，且未检索到同型号、同事件的权威发布或官方支持；"
                "该类公司/产品传闻应按高可核验未证实信息提高风险。"
            )
            evidence_signals.append(
                {
                    "signal": "suspicious_product_generation_without_exact_official_support",
                    "category": category_profile.category,
                    "weight": 0.74,
                    "value": suspicious_product_terms,
                }
            )

    no_clear_authority = (
        weibo_stance not in {"official_support", "official_refute"}
        and official_web_stance not in {"official_support", "official_refute"}
    )
    critical_category_claim = is_critical_unconfirmed_claim(text) or has_category_critical_claim(text, category_profile)
    if no_clear_authority:
        if critical_category_claim:
            floor = adjusted_absence_floor(text, result, category_profile) or 0.72
            score = max(score, floor)
            reasons.append(
                f"文本属于“{category_profile.label}”，并包含该类别中的强可核验断言；在已检索微博和官方网页后仍未发现权威确认，因此按类别阈值提高风险。"
            )
            evidence_signals.append(
                {
                    "signal": "category_critical_claim_without_authority_confirmation",
                    "category": category_profile.category,
                    "weight": floor,
                    "value": 1,
                }
            )
        elif routine_product_claim:
            score = min(score, 0.34)
            reasons.append("文本属于公司/产品类的普通发售、发布或上市事实陈述，未包含倒闭、召回、事故、处罚、伪造或冒充等高风险断言；在缺少强权威反驳时不按高风险处理。")
            evidence_signals.append({"signal": "routine_company_product_claim", "category": category_profile.category, "weight": -0.2, "value": 1})
        elif has_any(text, HIGH_IMPACT_WORDS):
            weight = category_profile.authority_missing_weight or 0.12
            score += weight
            reasons.append(f"文本属于“{category_profile.label}”且包含高影响断言，但尚未获得强权威来源确认。")
            evidence_signals.append({"signal": "category_high_impact_without_authority", "category": category_profile.category, "weight": weight, "value": 1})

    has_time_sensitive_claim = has_any(text, TIME_SENSITIVE_EVENT_WORDS) or critical_category_claim
    has_recent_or_future_time = bool(time_context.get("has_recent_or_current") or time_context.get("has_future"))
    has_past_time = bool(time_context.get("has_past"))
    if no_clear_authority and has_recent_or_future_time and has_time_sensitive_claim:
        floor = max(float(category_profile.authority_absence_floor or 0.68), 0.70)
        if category_profile.category in {"public_health", "public_safety_disaster", "policy_education_law", "finance", "ai_generated_deepfake"}:
            floor = max(floor, 0.76)
        if is_local_school_or_institution_schedule_claim(text, category_profile):
            floor = min(floor, 0.62)
        score = max(score, min(floor + 0.04, 0.86))
        reasons.append(
            "文本包含近期/未来/当前年份等时间节点，并与疫情、灾害、政策、金融、公众事件或AI伪造等高可核验事件相关；在未发现权威确认时按时间敏感断言提高风险。"
        )
        evidence_signals.append(
            {
                "signal": "time_sensitive_claim_without_authority_confirmation",
                "category": category_profile.category,
                "weight": round(min(floor + 0.04, 0.86), 4),
                "value": time_context.get("raw_times") or [],
            }
        )
    elif has_past_time and has_time_sensitive_claim:
        reasons.append("文本包含过去时间或疑似旧闻时间节点，检索和判断时应优先核对事件发生年份，避免把旧事件当作最新消息传播。")
        evidence_signals.append(
            {
                "signal": "past_time_context_for_fact_checking",
                "category": category_profile.category,
                "weight": 0.0,
                "value": time_context.get("raw_times") or [],
            }
        )

    evidence_volume_boost, evidence_volume_reasons, evidence_volume_signals = evidence_volume_adjustment(result, category_profile)
    if evidence_volume_boost and routine_product_claim:
        original_evidence_volume_boost = evidence_volume_boost
        evidence_volume_boost = min(evidence_volume_boost, 0.04)
        if original_evidence_volume_boost > evidence_volume_boost:
            evidence_volume_reasons = ["检索到若干与产品发布/发售相关的网页或社交讨论，但该类普通产品事实不因传播量本身升高为高风险，仅作为弱参考计入。"]
            for signal in evidence_volume_signals:
                if float(signal.get("weight") or 0) > 0:
                    signal["weight"] = min(float(signal.get("weight") or 0), evidence_volume_boost)
                    signal["capped_for_routine_product_claim"] = True
    if evidence_volume_boost:
        score += evidence_volume_boost
        reasons.extend(evidence_volume_reasons)
        evidence_signals.extend(evidence_volume_signals)

    support_volume = 0
    for signal in evidence_volume_signals:
        if signal.get("signal") == "related_authoritative_support_volume":
            support_volume = int(signal.get("value") or 0)
            break
    if (
        category_profile.category in {"policy_education_law", "finance", "ai_generated_deepfake"}
        and support_volume >= 1
        and weibo_stance != "official_refute"
        and official_web_stance != "official_refute"
    ):
        cap = 0.30 if support_volume >= 2 else 0.36
        score = min(score, cap)
        reasons.append("政策/政务类检索结果中已有相关权威支持线索，且未发现强权威反驳；按证据优先原则降低为低风险或中低风险。")
        evidence_signals.append(
            {
                "signal": "regulated_category_authoritative_support_cap",
                "category": category_profile.category,
                "weight": -0.35,
                "value": support_volume,
                "cap": cap,
            }
        )

    ai_score, ai_reasons = ai_generation_risk(text)
    if ai_score >= 0.35:
        ai_weight = max(0.08, category_profile.ai_aux_weight) if category_profile.ai_aux_weight else 0.08
        score += min(ai_weight, ai_score * ai_weight)
        reasons.extend(ai_reasons)
        evidence_signals.append({"signal": "category_ai_or_template_risk", "category": category_profile.category, "weight": min(ai_weight, ai_score * ai_weight), "value": ai_score})

    blocked_platforms = [
        platform
        for platform, info in platform_status.items()
        if info.get("best_stance") in {"login_required", "platform_blocked"} or info.get("status") in {"login_required", "blocked_or_risk_control", "blocked_or_captcha"}
    ]
    if blocked_platforms:
        reasons.append("部分平台受登录或风控限制，不能据此判断为真或假，只作为信息缺口记录。")

    if (
        has_official_support_pattern(text)
        and not has_absence_of_official_confirmation(text)
        and (has_negating_official_support(text) or not has_any(text, RUMOR_INTENT_WORDS))
    ):
        cap = official_support_cap(text, category_profile)
        score = min(score, cap)
        reasons.append("文本呈现官方发布、通报、公告或澄清语义，离线阶段先降低谣言风险；仍建议核验原始官方链接。")
        evidence_signals.append({"signal": "official_support_text_pattern", "weight": -0.25, "value": 1, "cap": cap})

    if is_neutral_past_time_statement(text, time_context) and weibo_stance != "official_refute" and official_web_stance != "official_refute":
        score = min(score, 0.36)
        reasons.append("文本包含明确过去时间，且表达更接近中性历史事实陈述；为避免把旧事件或历史事实误判为最新谣言，离线阶段设置低风险上限。")
        evidence_signals.append({"signal": "neutral_past_time_statement_cap", "category": category_profile.category, "weight": -0.3, "value": time_context.get("raw_times") or []})

    if (
        not suspicious_product_terms
        and is_generic_company_claim(text, result, category_profile)
        and not critical_category_claim
        and weibo_stance != "official_refute"
        and official_web_stance != "official_refute"
    ):
        score = min(score, 0.68)
        reasons.append("公司/产品类文本使用泛化主体，离线阶段缺少可核验对象；按中等偏高风险处理，不直接等同具体公司的高风险断言。")
        evidence_signals.append({"signal": "generic_company_claim_cap", "category": category_profile.category, "weight": -0.12, "value": 1})

    if (
        category_profile.category == "general"
        and not has_any(text, HIGH_IMPACT_WORDS)
        and not critical_category_claim
        and ai_score < 0.35
        and weibo_stance not in {"official_refute"}
        and official_web_stance not in {"official_refute"}
    ):
        score = min(score, 0.32)
        reasons.append("文本被归为一般信息类，且不含重大断言、AI伪造或明确辟谣信号；为避免历史相似误伤，按低风险上限处理。")
        evidence_signals.append({"signal": "general_benign_cap", "category": category_profile.category, "weight": -0.22, "value": 1})

    final_score = round(clamp(score), 4)
    return {
        "claim_category": category_info,
        "category_scoring_profile": category_profile.to_public(),
        "final_rumor_score": final_score,
        "final_rumor_risk": risk_label(final_score),
        "ai_generation_risk_score": ai_score,
        "platform_status": platform_status,
        "evidence_signals": evidence_signals,
        "risk_reasons": reasons,
        "decision_rule": "先按文献归并的事件类别进行分类，再采用类别专属权威来源、历史相似、传播异常和AI辅助权重；官方辟谣会显著抬高风险，官方证实会降低风险，强可核验断言缺少权威确认会按类别阈值提高风险。",
    }
