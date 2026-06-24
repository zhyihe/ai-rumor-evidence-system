# 谣言核验流程

本目录用于维护当前的谣言识别流程。当前口径是：

```text
all_rumor_dataset.csv = 历史谣言样本库
evidence_items.csv = 已删除，不再作为本地检索缓存使用
```

## 1. 历史谣言样本库

你手动修改过的数据集作为历史谣言样本库保留：

```text
ai_rumor_evidence_system/output/all_rumor_dataset.csv
```

它只包含谣言正例，不再额外区分“AI 谣言”。所有记录统一标为：

```text
label_name = rumor
label_id = 1
```

核心字段：

```text
rumor_id
source_dataset
source_type
platform
title
claim_text
content
label_name
category
keyword
url
publish_time
evidence
```

需要重新生成时运行：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\build_all_rumor_dataset.py
```

## 2. 当前核验逻辑

用户输入一段信息后，系统按两步执行：

```text
第一步：查历史谣言样本库
第二步：若未强命中，再查微博/官方来源
```

### 第一步：历史谣言/辟谣样本命中

系统先把用户输入和 `all_rumor_dataset.csv` 中的历史谣言样本做相似检索。

如果命中高度相似样本，说明该说法已经在历史谣言库或辟谣平台数据中出现过，可以直接输出高谣言风险。

这里的逻辑是：

```text
辟谣平台已经辟谣过的相似表述 -> 基本可以认定为谣言
未命中辟谣平台或历史样本 -> 不能说明它是真的
```

### 第二步：微博/官方来源核验

如果第一步没有强命中，就需要根据事实主体去微博或官方渠道查证。

不同类型的信息使用不同来源：

```text
明星相关：明星本人微博、工作室微博、经纪公司公告
地区相关：地方政府微博、地方发布、公安、应急、卫健委、教育局
公司相关：公司官网、公司公告、官方微博、监管部门公告
学校/医院相关：学校官网、医院官网、主管部门通报
公共事件相关：新华社、人民日报、央视新闻、中国政府网
```

例如：

```text
某明星去世/离婚/违法 -> 查本人微博、工作室微博、经纪公司、警方通报
某地区灾害/疫情/学校事故 -> 查地方发布、公安、应急、卫健委、教育局
某公司产品/裁员/倒闭 -> 查公司官网、公司公告、官方微博、监管部门
```

报告中会同时给出两类建议：

```text
微博检索建议：用于查微博官方号、工作室、地方发布、公安/主管部门账号
官网/网页建议：用于查公司官网、政府官网、主管部门公告、主流媒体报道
```

例如公司 + 医疗 + 全国强制类说法，会建议：

```text
公司官网新闻/公告
公司官方微博
上市公司公告平台
市场监管/工信/卫健/药监等主管部门
```

## 3. 离线核验演示

当前离线脚本默认完成第一步，并在未强命中时生成第二步的微博/官方来源核验计划。

运行：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text '某AI公司推出了可以完全替代医生的系统，已经在全国医院强制使用。' `
  --limit 5
```

输出：

```text
ai_rumor_evidence_system/output/last_claim_report.json
ai_rumor_evidence_system/output/last_claim_report.md
ai_rumor_evidence_system/output/claim_evidence_summary.csv
```

其中：

```text
last_claim_report.json = 完整机器可读结果
last_claim_report.md   = 人工查看报告
claim_evidence_summary.csv = 扁平化证据汇总表，便于人工检查和写报告
```

如果要执行微博官方来源初步检索，可以加 `--weibo-check`：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text '某AI公司推出了可以完全替代医生的系统，已经在全国医院强制使用。' `
  --limit 5 `
  --weibo-check `
  --max-weibo-queries 4 `
  --max-weibo-results-per-query 5
```

如果要同时测试微博、小红书、抖音三个平台，可以使用：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text '男子用AI造谣青岛崂山索道遇险被拘。' `
  --limit 3 `
  --all-platform-check `
  --max-weibo-queries 3 `
  --max-weibo-results-per-query 5 `
  --max-xhs-queries 1 `
  --max-douyin-queries 1 `
  --save-xhs-debug `
  --save-douyin-debug
```

当前实测状态：

```text
微博：可以真实检索和解析结果
小红书：常见状态为 login_required 或 blocked_or_risk_control
抖音：常见状态为 login_required 或 blocked_or_captcha
```

首次使用如果微博需要登录，可以运行：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\weibo_authority_search.py `
  --text '成龙去世了，工作室已经确认。' `
  --headed `
  --max-queries 4 `
  --max-results-per-query 5
```

检查当前微博登录态和搜索页是否能访问：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\weibo_authority_search.py `
  --login-check `
  --save-debug
```

也可以先只看关键词和搜索词，不真实访问微博：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\weibo_authority_search.py `
  --dry-run `
  --text '成龙去世了，工作室已经确认。'
```

微博检索输出：

```text
ai_rumor_evidence_system/output/weibo_authority_results.json
ai_rumor_evidence_system/output/weibo_authority_results.csv
```

如果加了 `--save-debug`，页面异常、被拦截或空结果时还会保存：

```text
ai_rumor_evidence_system/output/weibo_debug/*.html
ai_rumor_evidence_system/output/weibo_debug/*.png
```

## 4. 官方网页/新闻搜索模块

微博之外，当前已经新增第二条证据链：

```text
ai_rumor_evidence_system/official_web_news_search.py
```

该模块会根据用户输入生成“完整事实短句 + 辟谣/官方通报/权威发布/新闻/公告”等查询词，优先使用公开中文网页搜索入口获取候选结果，并记录：

```text
title
snippet
url
domain
source_kind
similarity
stance
official_likelihood
authority_score
```

来源可信度不是只看有没有“辟谣”两个字，而是区分：

```text
government_official      政府/主管部门官网
factcheck_or_refute      辟谣或事实核查平台
official_media           新华社、人民日报、央视等主流媒体
possible_official_site   可能的主体官网/公告页
social_refute_article    微信公众号等社会化辟谣文章
ordinary_web             普通网页
ordinary_or_self_media   普通自媒体或低可信页面
```

其中微信公众号、普通网页、自媒体文章即使标题中含“辟谣”，也不会被直接当成最高可信官方证据，只作为相关线索进入报告。

单独测试：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\official_web_news_search.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。" `
  --max-queries 2 `
  --max-results-per-query 5 `
  --search-types web
```

输出：

```text
ai_rumor_evidence_system/output/official_web_news_results.json
ai_rumor_evidence_system/output/official_web_news_results.csv
```

接入总流程：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。" `
  --limit 3 `
  --official-web-check `
  --max-official-web-queries 2 `
  --max-official-web-results-per-query 5 `
  --official-web-search-types web
```

如果要同时执行微博、官方网页/新闻、小红书、抖音状态检查，可以使用：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。" `
  --limit 3 `
  --all-evidence-check `
  --max-weibo-queries 2 `
  --max-weibo-results-per-query 3 `
  --max-official-web-queries 2 `
  --max-official-web-results-per-query 5 `
  --max-xhs-queries 1 `
  --max-douyin-queries 1
```

风险评分规则：

```text
官方网页/权威新闻明确辟谣 -> 提高谣言风险
官方网页/权威新闻明确证实 -> 降低谣言风险
只有普通网页/微信公众号相关内容 -> 作为相关线索，不直接改变为高风险
普通低影响内容未检索到结果 -> 只记录信息缺口，不代表信息为真
公众人物死亡、公司倒闭、重大事故、全国性强制政策等强可核验断言，若微博和官方网页均未发现权威确认 -> 提高到高谣言风险附近
```

## 4.1 基于文献依据的事件分类

当前系统已新增事件分类模块：

```text
ai_rumor_evidence_system/claim_category.py
```

分类不是主观划分，而是根据高水平文献中的谣言主题/事件域进行工程归并：

```text
Vosoughi et al., Science, 2018:
  将真假新闻/谣言主题划分为 politics、business、terrorism、science、entertainment、natural disasters 等。

Zubiaga et al., ACM Computing Surveys, 2018:
  将社交媒体谣言研究拆成 detection、tracking、stance classification、veracity classification，
  并强调突发事件谣言与长期流传谣言的差异。

Suarez-Lledo & Alvarez-Galvez, Journal of Medical Internet Research, 2021:
  系统综述 health misinformation，支撑医疗健康类单独建模。

金融虚假信息研究，如 Information Systems Research:
  支撑金融类谣言单独建模，因为其会影响投资者注意力和市场反应。

Mirsky & Lee, ACM Computing Surveys, 2021:
  支撑 deepfake / synthetic media 单独建模，AI生成内容不能只按普通文本谣言处理。
```

归并后的系统类别：

```text
celebrity_person           公众人物/娱乐类
company_product            公司/产品类
public_safety_disaster     公共安全/灾害类
public_health              医疗健康类
policy_education_law       政策/教育/法律类
finance                    金融类
ai_generated_deepfake      AI生成/深度伪造类
general                    一般信息类兜底
```

系统会先输出：

```text
core_facts.claim_category
risk_assessment.claim_category
risk_assessment.category_scoring_profile
```

然后按类别选择不同的证据源和风险阈值。例如：

```text
公众人物死亡：本人/工作室/所属公司/主流媒体缺少确认 -> 高风险
公司倒闭：公司官网/公告/交易所/监管部门缺少确认 -> 中高风险；具体知名公司高于“某公司”
公共安全灾害：公安/应急/地震台网/地方发布缺少确认 -> 高风险
医疗健康：卫健委/疾控/药监/医院缺少确认 -> 高风险
政策教育法律：政府网/主管部门/教育部/司法机关缺少确认 -> 高风险
金融：央行/金融监管/证监会/银行官网缺少确认 -> 高风险
AI生成/深度伪造：被冒用主体、网信/公安、平台处置和多模态鉴伪共同判断
```

当前标准测试集：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\evaluate_standard_tests.py
```

最近一次结果：

```text
total: 30
matched_expected: 30
rough_accuracy: 1.0
output: ai_rumor_evidence_system/output/standard_test_eval.csv
```

## 5. 当前新增的三项增强能力

### 5.1 主体识别/官方账号表

当前已建立第一版官方主体表：

```text
ai_rumor_evidence_system/authority_subject_registry.csv
```

字段包括：

```text
subject_name
subject_type
aliases
official_weibo
official_website
primary_authorities
trust_level
query_keywords
notes
```

单独测试：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\subject_registry.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。"
```

该表会被 `evidence_service.py` 自动读取，并写入：

```text
core_facts.authority_subject_matches
authority_check_plan.registry_matches
```

例如“青岛崂山”会命中“崂山公安话平安、青岛公安、青岛发布、青岛市公安局、崂山区人民政府”等建议来源。

当前主题表已从“公司/明星”扩展为多类权威主体，便于用户输入不同类型传闻时生成更合适的官方检索词：

```text
公司与产品：小米、华为、比亚迪、腾讯、阿里、字节、百度、京东、美团等
公共安全与灾害：中国地震台网、中国气象局、中央气象台、应急管理部、国家消防救援局等
公共卫生与民生：国家卫健委、国家疾控局、中国疾控中心、国家医保局、民政部、人社部等
交通与物流：中国铁路12306、中国民航局、交通运输部、国家邮政局等
金融与监管：中国人民银行、国家金融监督管理总局、证监会、国家外汇管理局、中国银行等
司法与消费：最高人民法院、最高人民检察院、中国消费者协会等
地方官方：青岛、崂山、浙江、杭州、北京、上海、广州、深圳等
兜底主体：艺人公众人物、某AI公司等
```

维护原则：

```text
1. 先补具体主体，再补通用兜底主体。
2. subject_name 和 aliases 用来做用户输入命中。
3. official_weibo 和 primary_authorities 用来生成微博官方来源查询。
4. official_website 用来生成官网/权威网页查询。
5. trust_level 只表示来源可信层级，不直接等同最终真假结论。
```

### 5.2 历史谣言向量检索

当前已新增本地 TF-IDF 字符 ngram 向量索引模块：

```text
ai_rumor_evidence_system/historical_vector_retrieval.py
```

先构建索引：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\historical_vector_retrieval.py --build
```

当前实测索引：

```text
doc_count = 21706
term_count = 120000
output = ai_rumor_evidence_system/output/historical_vector_index.pkl.gz
method = tfidf_char_ngram_v1
```

查询测试：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\historical_vector_retrieval.py `
  --query "男子用AI造谣青岛崂山索道遇险被拘。" `
  --limit 3
```

总流程会自动读取索引；如果索引不存在，则跳过向量检索，不影响原有流程。

输出字段：

```text
vector_max_similarity
matched_vector_rumors
```

注意：向量检索不再单独决定强命中，只作为旧谣改写风险信号，避免把普通天气提醒、官方公告类文本误判为高风险。

### 5.3 标准测试样例集

当前已建立 30 条标准测试样例：

```text
ai_rumor_evidence_system/standard_test_claims.csv
```

覆盖：

```text
AI虚假视频
明星谣言
地区灾害
公共卫生
公司产品
政策
食品安全
犯罪通报
金融
教育
交通
普通低风险文本
```

运行离线评估：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\evaluate_standard_tests.py --limit 3
```

输出：

```text
ai_rumor_evidence_system/output/standard_test_eval.csv
```

当前离线粗评估基线：

```text
total = 30
matched_expected = 13
rough_accuracy = 0.4333
```

这个数值不是最终系统效果，只是离线规则基线。很多样例需要微博、官方网页/新闻实时核验才能得到更准确判断，因此后续应把标准测试分成“纯离线评估”和“联网证据评估”两套。

### 微博官方来源检索逻辑

脚本会先抽取用户输入中的核心事实：

```text
主体、时间、地点、关键陈述
```

再按主体类型生成不同微博搜索词：

```text
明星：姓名 + 工作室/本人/经纪公司 + 辟谣/声明/回应
地区事件：地区 + 发布/公安/应急/卫健委/教育局 + 通报/辟谣
公司产品：公司 + 官方微博/公司公告/官网/监管部门 + 声明/通报
政策公共事件：关键词 + 中国政府网/主管部门/新华社/央视新闻
```

搜索结果比较不是简单看有没有关键词，而是综合三类信号：

```text
文本相似度：用户输入与微博内容的 ngram 余弦相似度
立场判断：是否出现辟谣、不实、谣言、澄清、证实、声明、通报等词
官方可信度：作者或内容是否包含官方、工作室、公安、卫健委、教育局、新华社、央视等权威标识
主体匹配：微博内容或作者必须命中原始主体，否则即使出现“工作室/辟谣/声明”也会降权
```

综合分数：

```text
authority_score = 0.45 * 官方可信度 + 0.35 * 文本相似度 + 0.20 * 明确立场信号
```

其中：

```text
official_refute  = 官方/准官方来源反驳或辟谣
official_support = 官方/准官方来源支持或证实
uncertain        = 没有足够强的官方支持或反驳，需要人工复核
```

真实访问时脚本会识别四种页面状态：

```text
ok                 = 搜索页正常，能解析微博卡片
login_required     = 需要登录或登录态失效
blocked_or_captcha = 出现访问异常、安全验证或验证码
no_result          = 微博搜索页明确无结果
```

注意：系统不会绕过登录、验证码或访问控制；如果出现 `login_required`，用 `--headed` 打开浏览器手动登录后再运行。

### 综合风险评分

当前系统不再只输出历史库相似度，而是会生成 `risk_assessment`：

```text
final_rumor_score
final_rumor_risk
ai_generation_risk_score
platform_status
evidence_signals
risk_reasons
```

评分原则：

```text
历史谣言强命中          -> 显著提高风险
微博官方/准官方辟谣     -> 显著提高风险
微博官方/准官方证实     -> 降低风险
重大断言但无权威支持     -> 小幅提高风险
AI/模板化/夸张表达       -> 只作为辅助风险信号
小红书/抖音受限          -> 记录信息缺口，不直接判断真假
```

风险区间：

```text
0.00 - 0.39 = 低谣言风险
0.40 - 0.69 = 中等谣言风险
0.70 - 1.00 = 高谣言风险
```

## 4. 批量评估与系统测试

批量评估多条文本：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\batch_risk_eval.py `
  --input .\ai_rumor_evidence_system\sample_claims.txt `
  --limit 3
```

输出：

```text
ai_rumor_evidence_system/output/batch_risk_eval.csv
ai_rumor_evidence_system/output/batch_risk_eval.json
```

如果输入是 CSV，默认读取 `text` 列：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\batch_risk_eval.py `
  --input .\your_claims.csv `
  --text-column text `
  --title-column title
```

从最近一次报告导出扁平化证据表：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\export_claim_evidence_summary.py
```

一键冒烟测试：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\smoke_test.py
```

看到 `SMOKE_TEST_OK` 表示：

```text
核心脚本语法正常
单条离线评估可运行
综合风险评估已生成
批量评估 CSV/JSON 已生成
证据汇总 CSV 已生成
```

## 5. 小红书平台测试

小红书已经作为第二个平台加入测试脚本：

```text
ai_rumor_evidence_system/xiaohongshu_authority_search.py
```

它的定位和微博不同：小红书以用户笔记为主，通常更适合作为“传播情况、用户转述、疑似来源扩散”的辅助线索，不应单独作为权威证实或权威辟谣来源。

先只看关键词，不访问小红书：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\xiaohongshu_authority_search.py `
  --dry-run `
  --text '男子用AI造谣青岛崂山索道遇险被拘。'
```

检查当前环境是否能访问小红书网页搜索：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\xiaohongshu_authority_search.py `
  --login-check `
  --save-debug
```

小规模真实检索：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\xiaohongshu_authority_search.py `
  --text '男子用AI造谣青岛崂山索道遇险被拘。' `
  --max-queries 3 `
  --max-results-per-query 5 `
  --save-debug
```

输出：

```text
ai_rumor_evidence_system/output/xiaohongshu_authority_results.json
ai_rumor_evidence_system/output/xiaohongshu_authority_results.csv
ai_rumor_evidence_system/output/xhs_debug/*.html
ai_rumor_evidence_system/output/xhs_debug/*.png
```

接入离线流程：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text '某AI公司推出了可以完全替代医生的系统，已经在全国医院强制使用。' `
  --limit 3 `
  --xhs-check `
  --max-xhs-queries 2 `
  --max-xhs-results-per-query 3 `
  --save-xhs-debug
```

当前环境实测结果可能出现两类限制：

```text
status = login_required
说明 = 小红书网页搜索需要登录后查看

status = blocked_or_risk_control
说明 = 可能出现 error_code=300012，页面提示“IP存在风险，请切换可靠网络环境后重试”
```

这说明当前环境下小红书网页搜索存在登录或风控限制。系统不会绕过登录、验证码或访问控制，只会记录该平台受限并保存截图/HTML，供人工复核。

## 6. 抖音平台测试

抖音已经作为第三个平台加入测试脚本：

```text
ai_rumor_evidence_system/douyin_authority_search.py
```

抖音的定位和小红书类似，更适合作为“视频传播、用户转述、话题扩散”的辅助线索。除非命中官方/准官方账号，否则不应单独作为权威证据。

先只看关键词，不访问抖音：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\douyin_authority_search.py `
  --dry-run `
  --text '男子用AI造谣青岛崂山索道遇险被拘。'
```

检查当前环境是否能访问抖音网页搜索：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\douyin_authority_search.py `
  --login-check `
  --save-debug
```

小规模真实检索：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\douyin_authority_search.py `
  --text '男子用AI造谣青岛崂山索道遇险被拘。' `
  --max-queries 2 `
  --max-results-per-query 3 `
  --save-debug
```

输出：

```text
ai_rumor_evidence_system/output/douyin_authority_results.json
ai_rumor_evidence_system/output/douyin_authority_results.csv
ai_rumor_evidence_system/output/douyin_debug/*.html
ai_rumor_evidence_system/output/douyin_debug/*.png
```

接入离线流程：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text '某AI公司推出了可以完全替代医生的系统，已经在全国医院强制使用。' `
  --limit 3 `
  --douyin-check `
  --max-douyin-queries 2 `
  --max-douyin-results-per-query 3 `
  --save-douyin-debug
```

当前环境实测结果：

```text
status = login_required
说明 = 抖音搜索页需要登录后查看更多结果
```

首页公开内容可以打开，但搜索页在当前环境下只显示登录提示或验证码中间页。系统不会绕过登录、验证码或访问控制，只会记录该平台受限并保存截图/HTML。

## 7. 权威来源策略

详细策略见：

```text
ai_rumor_evidence_system/AUTHORITY_SOURCE_STRATEGY.md
```

核心原则：

```text
辟谣平台是最权威的谣言否定来源，但更新不一定全面。
未命中辟谣平台时，不能直接判真，需要继续按主体查官方微博、工作室、地方发布、主管部门或公司公告。
```

## 8. 动态证据量评分

系统现在不是只按事件类别给一个固定风险值，而是在类别风险、历史谣言相似度、权威来源判断的基础上，再根据检索到的相关证据数量动态调整。

推荐默认检索参数：

```text
微博官方来源：6 个查询词 × 每词 8 条结果
官方网页/新闻：6 个查询词 × 每词 8 条结果
小红书/抖音：先保守设置 1-2 个查询词，主要记录平台受限或传播线索
```

动态加权逻辑：

```text
相关辟谣、澄清、否认、打假、声明线索越多，谣言风险越高。
相关但非强权威的传播、讨论、爆料线索越多，谣言风险小幅升高。
相关权威证实、官方公告、可信新闻线索越多，谣言风险降低。
低相似度或不命中输入主体/事件词的搜索结果，不参与动态证据量加权。
```

当前实现采用有上限的 log1p(count) 方式，避免搜索结果数量一多就无限抬高风险：

```text
相关辟谣线索：最高额外 +0.16
相关传播线索：最高额外 +0.08
相关权威证实：最高降低 -0.18
```

因此，同一个输入在只检索少量微博结果时，分数可能接近类别地板分；当扩大检索后命中更多相关辟谣/澄清/否认内容，最终风险值会继续上升。
