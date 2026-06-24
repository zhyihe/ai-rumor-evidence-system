# AI谣言系统思维导图

> 使用方式：下面的 Mermaid 代码块是可编辑源码。支持 Mermaid 的 Markdown 编辑器、Typora、Obsidian、VS Code Mermaid 插件、GitHub 部分预览环境可以直接渲染为思维导图。

```mermaid
mindmap
  root((AI谣言系统))
    系统总思路
      任务定位
        基于跨平台证据核验的谣言风险识别
        不只判断文本像不像谣言
        综合判断外部证据、权威来源、历史样本、时间节点和AI生成风险
      核心流程
        用户输入文本
        核心事实抽取
        事件类别识别
        时间关键词解析
        历史谣言相似检索
        多平台证据检索
        权威来源核验
        类别化风险评分
      通用时间关键词
        今天/昨天/明天
        近日/最近/近期
        今年/去年/明年
        今年3月/下月/明年起
        2026年/2026年3月/3月15日
        旧闻/此前/多年前
      通用证据来源
        历史谣言库
        辟谣平台
        微博官方账号
        官方网站
        新闻搜索
        平台公告
        主流媒体

    公众人物/娱乐类
      分类依据
        Vosoughi et al. 2018 Science
          false news topics 包含 entertainment
        用于支撑明星、艺人、公众人物声誉类传闻
      典型事件
        去世/死亡/逝世
        离婚/出轨/隐婚/私生子
        被抓/被拘/违法/犯罪
        封杀/塌房/吸毒/偷税
      搜索关键词
        人名 + 工作室 + 声明
        人名 + 本人微博 + 回应
        人名 + 经纪公司 + 公告
        人名 + 辟谣/澄清/否认
        人名 + 公安/法院 + 通报
      权威来源
        本人认证账号
        工作室微博
        经纪公司公告
        公安/法院通报
        主流媒体采访或更正报道

    公司/产品类
      分类依据
        Vosoughi et al. 2018 Science
          false news topics 包含 business
        企业、品牌、商品、产品虚假信息可归入商业类谣言
      典型事件
        公司倒闭/破产/裁员
        产品召回/爆炸/质量问题
        新产品发布/上市/开售
        产品完全替代某行业
      搜索关键词
        公司名 + 官网 + 公告
        公司名 + 官方微博 + 声明
        产品名 + 发布/上市/开售
        产品名 + 召回/抽检/不合格
        公司名 + 市场监管 + 通报
      权威来源
        公司官网
        官方微博/公众号
        上市公司公告
        交易所披露
        市场监管部门
        权威财经媒体

    公共安全/灾害类
      分类依据
        Vosoughi et al. 2018 Science
          false news topics 包含 natural disasters 和 terrorism
        Zubiaga et al. 2018 ACM CSUR
          breaking-news rumours 强调突发事件中谣言快速传播
      典型事件
        地震/台风/暴雨/洪水
        火灾/爆炸/坍塌/燃气泄漏
        交通事故/列车停运/航班取消
        校园安全/景区事故/踩踏
        暴乱/恐袭/持刀伤人
      搜索关键词
        地点 + 事件 + 官方通报
        地点 + 应急管理 + 通报
        地点 + 公安 + 警情通报
        地点 + 消防 + 救援
        地点 + 地震台网/气象台 + 发布
        事件 + 昨天/今天/2026年 + 辟谣
      权威来源
        地方政府发布
        公安/消防/应急管理部门
        中国地震台网
        中国气象局/中央气象台
        交通运输部门
        景区官方账号
        新华社/央视新闻

    医疗健康类
      分类依据
        Suarez-Lledo and Alvarez-Galvez 2021 JMIR
          health misinformation 系统综述
        健康、疾病、药品、疫苗、治疗类谣言需要单独建模
      典型事件
        疫情/新冠/流感/传染病
        疫苗副作用/不孕/后遗症
        致癌/致死/有毒
        神药/偏方/根治/特效药
        药品停用/医保报销变化
      搜索关键词
        疾病名 + 国家疾控局 + 通报
        疾病名 + 中国疾控 + 辟谣
        药品名 + 国家药监局 + 公告
        医保政策 + 国家医保局 + 通知
        医院名 + 官方声明
        新冠 + 2026年 + 国家疾控局 + 通报
      权威来源
        国家卫健委
        国家疾控局/中国疾控中心
        国家药监局
        国家医保局
        医院官网/官方微博
        权威医学指南
        主流媒体健康报道

    政策/教育/法律类
      分类依据
        Vosoughi et al. 2018 Science
          false news topics 包含 politics
        政策、法律、教育考试、司法执法属于公共治理类谣言
      典型事件
        全国性新规/禁令/强制要求
        高考/中考/考研/公务员考试
        学籍/毕业/停课/延期开学
        身份证/户口本/护照/营业执照
        社保/养老金/公积金/个税
        判决/处罚/拘留/案件
      搜索关键词
        政策内容 + 中国政府网
        政策内容 + 主管部门 + 通知
        教育事件 + 教育部/考试院 + 公告
        证件业务 + 公安/移民管理局 + 通知
        社保养老金 + 人社部 + 政策
        法律案件 + 法院/检察院/公安 + 通报
        明天起/明年起 + 全国 + 政策关键词
      权威来源
        中国政府网
        国务院政策文件库
        教育部/考试院
        公安/法院/检察院
        人社/民政/住建/税务/网信等主管部门
        新华社/人民日报/央视新闻

    金融类
      分类依据
        金融虚假信息研究
          金融谣言会影响投资者、市场预期和金融稳定
        该类需要单独使用强监管权威来源
      典型事件
        银行倒闭/挤兑/存款无法取出
        理财爆雷/无法兑付/平台跑路
        非法集资/P2P/高收益保本
        股票暴涨暴跌/内幕消息/荐股
        征信黑名单/信用卡停用
        外汇管制/降息降准/虚拟货币
      搜索关键词
        银行名 + 官方公告
        银行名 + 金融监管总局 + 通报
        存款无法取出 + 中国人民银行
        理财爆雷 + 金融监管局 + 风险提示
        股票名 + 证监会/交易所 + 公告
        荐股 + 证监会 + 风险提示
        外汇政策 + 国家外汇管理局 + 通知
        比特币/虚拟货币 + 人民银行 + 风险提示
      权威来源
        中国人民银行
        国家金融监督管理总局
        证监会
        证券交易所
        国家外汇管理局
        银行/证券/基金/保险/支付机构官网
        公安/处非办风险提示
        权威财经媒体

    AI生成/深度伪造类
      分类依据
        Mirsky and Lee 2021 ACM Computing Surveys
          deepfake creation and detection 综述
        AI合成内容不同于普通文本谣言
        需要结合被冒用主体、平台处置和鉴伪证据
      典型事件
        AI换脸公众人物
        AI语音冒充亲友/客服/领导
        AI生成灾害现场视频
        AI伪造政府通报/截图/声明
        deepfake/合成视频/合成语音
        AI造谣账号被平台处置
      搜索关键词
        主体 + AI换脸 + 辟谣
        主体 + 深度伪造 + 澄清
        主体 + 工作室 + 声明
        AI语音诈骗 + 公安/反诈 + 通报
        AI生成视频 + 平台处置
        伪造通报截图 + 网信办/公安 + 辟谣
        AI造谣 + 中国互联网联合辟谣平台
      权威来源
        被冒用主体官方账号/工作室
        公安/反诈中心
        网信办
        平台治理公告
        中国互联网联合辟谣平台
        原始素材来源
        专业鉴伪或溯源结果
        新华社/央视/人民网
```

## 参考文献

1. Vosoughi, S., Roy, D., & Aral, S. (2018). The spread of true and false news online. Science.  
   https://www.science.org/doi/10.1126/science.aap9559

2. Zubiaga, A., Aker, A., Bontcheva, K., Liakata, M., & Procter, R. (2018). Detection and Resolution of Rumours in Social Media: A Survey. ACM Computing Surveys.  
   https://dl.acm.org/doi/10.1145/3161603

3. Suarez-Lledo, V., & Alvarez-Galvez, J. (2021). Prevalence of Health Misinformation on Social Media: Systematic Review. Journal of Medical Internet Research.  
   https://www.jmir.org/2021/1/e17187/

4. Mirsky, Y., & Lee, W. (2021). The Creation and Detection of Deepfakes: A Survey. ACM Computing Surveys.  
   https://dl.acm.org/doi/10.1145/3425780

5. Rangapur, A., Wang, H., & Shu, K. (2023). Investigating Online Financial Misinformation and Its Consequences: A Computational Perspective.  
   https://arxiv.org/abs/2309.12363

