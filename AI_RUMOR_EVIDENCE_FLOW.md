# 谣言核验流程说明

## 1. 当前数据口径

当前主数据集是：

```text
ai_rumor_evidence_system/output/all_rumor_dataset.csv
```

该文件作为“历史谣言样本库”使用，包含旧谣言数据和此前整理过的构造样本。现在不再区分“普通谣言”和“AI 谣言”，所有记录统一作为历史谣言样本参与相似检索。

注意：

```text
ai_rumor_evidence_system/output/all_rumor_dataset.csv
```

已经被用户手动修改过，后续不要随意覆盖。

此前生成的：

```text
ai_rumor_evidence_system/output/evidence_items.csv
```

已经删除，不再作为本地检索缓存或高可信证据库使用。新的单条核验证据摘要输出为：

```text
ai_rumor_evidence_system/output/claim_evidence_summary.csv
```

## 2. 当前核验思路

用户输入一段信息后，系统按“历史命中优先、外部证据补充、风险分数解释”的方式处理：

```text
用户输入文本
-> 核心事实抽取
-> 主体识别/官方账号表匹配
-> 历史谣言样本相似检索
-> 历史谣言向量检索
-> 若未强命中，则生成微博/官方来源核验计划
-> 可选执行官方网页/新闻检索
-> 可选执行微博实际检索
-> 可选记录小红书、抖音访问状态
-> 综合风险评分与原因输出
```

当前系统不再依赖小规模人工标注样本训练一个黑箱分类器，而是把历史谣言库、辟谣命中、微博官方来源、平台访问状态、文本风险特征融合成一个可解释的风险评估流程。

## 3. 第一步：历史谣言样本检索

系统会从 `all_rumor_dataset.csv` 中加载历史谣言文本，对用户输入做相似检索。

判断逻辑：

```text
如果输入内容与历史谣言样本高度相似，则输出高谣言风险。
如果只有中等相似，则作为风险加分项。
如果没有命中，不能说明信息为真，只表示需要进入外部来源核验。
```

历史样本库的作用是识别旧谣翻新、同义改写、AI 改写后的相似谣言，不再承担“权威证据库”的角色。

当前已新增本地向量检索模块：

```text
ai_rumor_evidence_system/historical_vector_retrieval.py
```

构建索引：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\historical_vector_retrieval.py --build
```

当前索引输出：

```text
ai_rumor_evidence_system/output/historical_vector_index.pkl.gz
```

向量检索结果会写入：

```text
vector_max_similarity
matched_vector_rumors
```

注意：向量检索只作为旧谣改写风险信号，不单独决定强命中。

## 4. 第二步：微博与官方来源核验

当前已新增官方主体表：

```text
ai_rumor_evidence_system/authority_subject_registry.csv
```

它记录主体名称、别名、官方微博、官网、主管部门、可信等级和推荐查询词。

单独测试：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\subject_registry.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。"
```

主体匹配结果会写入：

```text
core_facts.authority_subject_matches
authority_check_plan.registry_matches
```

当历史样本库没有强命中时，系统会根据文本中的主体、事件、地点、机构等信息生成核验计划。

不同主体对应不同来源：

```text
明星/公众人物：本人微博、工作室微博、经纪公司公告、警方/法院通报
地区/灾害/公共安全：地方政府发布、公安、应急、卫健、教育等官方账号
公司/产品/商业事件：公司官网、公司官方微博、上市公司公告、监管部门、财经媒体
学校/医院/机构：机构官网、官方微博、主管部门通报
政策/法律/全国公共事件：中国政府网、主管部委、新华社、人民日报、央视新闻
公共卫生/医保：国家疾控局、中国疾控中心、国家卫健委、国家医保局
交通/物流：铁路12306、中国民航局、交通运输部、国家邮政局
金融/司法/消费：央行、金融监管总局、证监会、最高法、最高检、中国消费者协会
```

微博检索已经实现为可运行脚本：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\weibo_authority_search.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。" `
  --max-queries 3 `
  --max-results-per-query 5
```

微博检索使用 Playwright 持久化登录目录：

```text
weibo_ai_topic_crawler/user_data
```

如果微博要求登录，需要先使用 `--headed --login-check` 手动完成一次登录。

## 5. 官方网页/新闻证据链

微博之外，系统已经新增第二条证据链：

```text
ai_rumor_evidence_system/official_web_news_search.py
```

该模块会根据输入文本生成查询词，例如：

```text
完整事实短句 + 辟谣
完整事实短句 + 官方 通报
完整事实短句 + 权威 发布
完整事实短句 + 新闻
完整事实短句 + 公告
```

并记录标题、摘要、URL、域名、来源类型、相似度、立场、官方可能性和权威分。

来源类型包括：

```text
government_official
factcheck_or_refute
official_media
possible_official_site
social_refute_article
ordinary_web
ordinary_or_self_media
```

注意：微信公众号、普通网页、自媒体文章即使命中“辟谣”，也只作为相关线索，不等同于政府官网、主流媒体或辟谣平台的强证据。

单独运行：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\official_web_news_search.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。" `
  --max-queries 2 `
  --max-results-per-query 5 `
  --search-types web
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

## 6. 小红书与抖音当前状态

小红书和抖音已经加入流程，但当前只作为辅助平台访问状态记录，不作为核心真假判断依据。

原因是：

```text
小红书搜索目前容易触发登录或风控。
抖音搜索目前常进入登录或验证中间页。
```

系统会记录这些平台的状态，例如：

```text
login_required
blocked_or_risk_control
blocked_or_captcha
no_result
ok
```

如果平台受限，系统只把它解释为“信息缺口”，不会因为没搜到就判定为真或假。

## 7. 综合风险评分

统一风险评估由以下脚本完成：

```text
ai_rumor_evidence_system/risk_assessment.py
```

主要信号包括：

```text
历史谣言强命中
历史谣言中等相似
微博官方辟谣命中
微博官方支持命中
官方网页/权威新闻辟谣命中
官方网页/权威新闻支持命中
重大说法但缺少权威来源
文本中存在 AI/模板化/夸张化风险表达
小红书、抖音等平台访问受限造成的信息缺口
```

风险输出包括：

```text
final_rumor_score
final_rumor_risk
ai_generation_risk_score
evidence_signals
risk_reasons
decision_rule
platform_status
```

当前风险等级：

```text
0.00 - 0.39：低风险
0.40 - 0.69：中等风险
0.70 - 1.00：高风险
```

## 8. 单条核验命令

只跑离线流程：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text "某AI公司推出了可以完全替代医生的系统，已经在全国医院强制使用。" `
  --limit 5
```

同时执行微博、小红书、抖音平台检查：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\run_offline_flow.py `
  --text "男子用AI造谣青岛崂山索道遇险被拘。" `
  --limit 3 `
  --all-platform-check `
  --max-weibo-queries 3 `
  --max-weibo-results-per-query 5 `
  --max-xhs-queries 1 `
  --max-douyin-queries 1
```

同时执行微博、官方网页/新闻、小红书、抖音证据检查：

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

输出文件：

```text
ai_rumor_evidence_system/output/last_claim_report.json
ai_rumor_evidence_system/output/last_claim_report.md
ai_rumor_evidence_system/output/claim_evidence_summary.csv
```

## 9. 批量离线评估

对多条待判断文本进行批量风险评估：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\batch_risk_eval.py `
  --input .\ai_rumor_evidence_system\sample_claims.txt `
  --limit 3
```

输出文件：

```text
ai_rumor_evidence_system/output/batch_risk_eval.csv
ai_rumor_evidence_system/output/batch_risk_eval.json
```

批量评估默认不访问微博、小红书、抖音，适合先做离线样例测试和系统演示。

## 10. 标准测试样例集

当前已新增 30 条标准测试样例：

```text
ai_rumor_evidence_system/standard_test_claims.csv
```

运行：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\evaluate_standard_tests.py --limit 3
```

输出：

```text
ai_rumor_evidence_system/output/standard_test_eval.csv
```

当前离线基线：

```text
total = 30
matched_expected = 13
rough_accuracy = 0.4333
```

该结果用于后续调参对比，不代表接入微博和官方网页/新闻后的最终效果。

## 11. 冒烟测试

当前流程可以用下面命令检查核心脚本是否能跑通：

```powershell
$env:PYTHONIOENCODING='utf-8'
python .\ai_rumor_evidence_system\smoke_test.py
```

如果成功，会输出：

```text
SMOKE_TEST_OK
```

该测试会检查：

```text
核心脚本语法编译
单条离线核验
批量风险评估
风险评分字段
证据摘要导出
```

## 12. 后续优先级

下一步建议按下面顺序继续：

```text
1. 扩充 `authority_subject_registry.csv`，尤其是明星、地方发布、公安、卫健、教育、市场监管、公司官网。
2. 将向量检索从 TF-IDF 字符 ngram 升级为 bge/text2vec，并保留当前 TF-IDF 作为无外部依赖 fallback。
3. 把标准测试分成“离线规则测试”和“联网证据测试”两套，并记录每次调参的基线变化。
4. 继续给官方网页/新闻模块增加更多稳定公开入口和域名白名单。
5. 将小红书、抖音保留为受限平台信号，除非有稳定公开入口或用户授权登录。
6. 后续再把本流程接入前后端，不要在前端只输出“是/否”，要展示证据、原因和风险分数。
```
