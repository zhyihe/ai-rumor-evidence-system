# 谣言识别系统 MVP

这是基于当前 MCFEND 复现模型封装的前后端最小可用系统。

## 功能

- 输入新闻标题、正文、话题、平台、评论和互动统计
- 调用本地 `mcfend_checkpoints/` 中的深度模型 checkpoint 推理
- 返回事实/谣言概率、预测标签和置信度
- 检测后可对标题/正文进行传播查询，检索支持平台上是否存在相似页面
- 使用 SQLite 保存检测历史
- 前端分为面向用户的页面：首页、谣言检测、个人信息
- 首页提供谣言情报门户：左侧按 `hashtag` 分类，右侧滚动展示 CSV 中已有谣言样本

## 页面结构

- 首页：按类别浏览已有核查样本，并提供进入检测页的入口；分类列表和具体信息列表都支持上下滑动，信息流支持每页条数和分页切换，点击卡片可查看完整详情
- 谣言检测：只负责输入新闻并提交检测；检测结果只在模型推理完成后展示
- 个人信息：集中展示本地用户检测历史和检测记录概览

## 安装依赖

```powershell
pip install -r requirements-system.txt
```

## 启动

### 方式一：后端内置静态页面

```powershell
uvicorn rumor_system.app:app --reload --host 127.0.0.1 --port 8001
```

浏览器打开：

```text
http://127.0.0.1:8001
```

### 方式二：React/Vite 前端工程

需要先安装 Node.js。

后端：

```powershell
uvicorn rumor_system.app:app --reload --host 127.0.0.1 --port 8001
```

前端：

```powershell
cd frontend
npm install
npm run dev
```

浏览器打开：

```text
http://127.0.0.1:5173
```

Vite 会把 `/api` 和 `/health` 请求代理到 `http://127.0.0.1:8001`。

## 可选环境变量

```powershell
$env:RUMOR_CHECKPOINT="mcfend_checkpoints/bert_emo_bert-base-chinese_multi_source_seed42_ml256_cml128_mc20.pt"
$env:RUMOR_TEXT_CHECKPOINT="mcfend_checkpoints/bert_bert-base-chinese_multi_source_seed42_ml256_cml128_mc20.pt"
$env:RUMOR_CHECKPOINT_DIR="mcfend_checkpoints"
$env:RUMOR_MODEL="bert_emo"
$env:RUMOR_DEVICE="cpu"
$env:RUMOR_DB="rumor_system/rumor_detection.db"
$env:RUMOR_SCRAPE_TIMEOUT="6"
$env:RUMOR_FALLBACK_SCRAPE_TIMEOUT="4"
$env:RUMOR_EXTRACT_CACHE_TTL="600"
$env:SIGHTENGINE_API_USER="你的 Sightengine API 用户"
$env:SIGHTENGINE_API_SECRET="你的 Sightengine API 秘密"
$env:SAPLING_API_KEY="你的 Sapling API Key"
```

如果有 CUDA 版 PyTorch，可以设置：

```powershell
$env:RUMOR_DEVICE="cuda"
```

## API

### 健康检查

```text
GET /health
```

### 单条检测

```text
POST /api/predict
```

请求示例：

```json
{
  "title": "网传某地自来水含致癌物",
  "content": "近日网上流传一则消息，称某地自来水存在安全风险。",
  "hashtag": "民生",
  "platform": "manual",
  "comments": ["是真的吗？求证", "感觉像假的"],
  "social_stats": {
    "comments_count": 2,
    "like_sum": 10,
    "repost_sum": 3
  }
}
```

### 图片 AI 生成检测

```text
POST /api/detect-images
```

该接口调用 Sightengine 的 AI-generated image detection API。需要先配置：

```powershell
$env:SIGHTENGINE_API_USER="你的 Sightengine API 用户"
$env:SIGHTENGINE_API_SECRET="你的 Sightengine API 秘密"
```

请求示例：

```json
{
  "image_urls": ["https://example.com/image.jpg"]
}
```

返回中 `max_ai_generated` 表示本次图片列表里的最高 AI 生成概率。

### 文本 AI 生成检测

```text
POST /api/detect-text-ai
```

该接口调用 Sapling AI Detector API。需要配置：

```powershell
$env:SAPLING_API_KEY="你的 Sapling API Key"
```

也可以写入项目根目录 `.env`：

```text
SAPLING_API_KEY=你的 Sapling API Key
```

请求示例：

```json
{
  "title": "新闻标题",
  "content": "新闻正文"
}
```

返回中 `ai_generated` 表示文本疑似 AI 生成概率。该结果只表示写作风格风险，不代表内容真假。

### 从网页 URL 提取标题和正文

```text
POST /api/extract-url
```

请求示例：

```json
{
  "url": "https://example.com/news"
}
```

检测页可输入网页 URL 并点击“抓取网页”，系统会尝试自动提取网页标题和正文并填入检测表单。

当前提取逻辑包含两层能力：

- 在线抓取：针对首页来源中常见站点做正文容器识别，包括微博移动端、新浪、澎湃新闻、腾讯新闻/较真、搜狐、网易、凤凰、人民网、新华网、央视网、中国新闻网、观察者网、政府网、界面新闻、BBC 中文、B 站专栏等。
- 事实核查站点：补充支持 MyGoPen、Taiwan FactCheck Center、AFP Fact Check、HKU Annie Lab、Factcheck Lab、浸大事实查核等站点的正文容器规则。
- 结构化解析：优先读取网页中的 JSON-LD / Next.js / Nuxt 初始数据，能减少正文选择器失效的问题。
- 反爬提示：知乎、百度百科、百家号等站点可能返回 403、验证码或安全验证页；接口会返回明确错误，不再使用 CSV 内容伪装成实时抓取结果。

返回字段除 `url`、`title`、`content` 外，还可能包含 `site`、`source`、`hashtag`、`comments`、`social_stats`、`images` 等辅助信息。

### 查询疑似传播页面

```text
POST /api/search-spread
```

请求示例：

```json
{
  "title": "网传某地自来水含致癌物",
  "content": "近日相关消息在社交平台传播，引发居民恐慌",
  "limit": 10
}
```

系统会使用标题和正文关键词，在当前支持抓取的平台域名中进行聚合搜索，并返回疑似传播页面、平台、摘要、相似度和是否属于可抓取域名。该功能依赖公开搜索结果，遇到搜索引擎限制、平台登录页或内容未被索引时，可能返回空结果。

### 邮箱验证码登录

```text
POST /api/auth/request-code
POST /api/auth/verify-code
```

请求验证码：

```json
{
  "account": "name@example.com"
}
```

校验验证码：

```json
{
  "account": "name@example.com",
  "code": "123456"
}
```

如需真实发送邮件，请配置 SMTP 环境变量：

```powershell
$env:RUMOR_SMTP_HOST="smtp.example.com"
$env:RUMOR_SMTP_PORT="587"
$env:RUMOR_SMTP_USERNAME="name@example.com"
$env:RUMOR_SMTP_PASSWORD="your-smtp-auth-code"
$env:RUMOR_SMTP_FROM="name@example.com"
$env:RUMOR_SMTP_TLS="1"
```

如需使用图片拖拽上传检测，需要安装 FastAPI 的文件上传依赖：

```powershell
pip install python-multipart
```

### 检测历史

```text
GET /api/history?limit=30
```

### 模型信息

```text
GET /api/model-info
```

### 可用 checkpoint

```text
GET /api/checkpoints
```

### 切换模型

```text
POST /api/model/select
```

请求示例：

```json
{
  "checkpoint_id": "bert_emo_bert-base-chinese_multi_source_seed42_ml256_cml128_mc20.pt"
}
```

### 历史详情

```text
GET /api/history/{id}
```

### 删除历史

```text
DELETE /api/history/{id}
```

### 实验结果对比

```text
GET /api/experiments
```

该接口会读取当前项目目录下的：

- `mcfend_results.csv`
- `quick_text_results.csv`
- `bert_emo_results.csv`

并返回实验文件状态、汇总信息和逐行指标。

### 谣言分类

```text
GET /api/rumor-categories
```

### 谣言列表

```text
GET /api/rumors?category=社会生活&limit=10&page=1
```

该接口从 `mcfend/news.csv` 中读取 `label=谣言` 的样本，按 `hashtag` 分类展示。
其中原始空 `hashtag` 会在系统中展示为 `综合热议`。

## 目录结构

```text
rumor_system/
  app.py              FastAPI 入口
  database.py         SQLite 检测历史
  experiment_service.py 实验结果 CSV 读取
  model_registry.py   checkpoint 扫描与元数据解析
  model_service.py    checkpoint 加载与推理
  news_service.py     谣言样本分类与列表
  static/             后端内置静态 MVP 页面

frontend/
  src/api/            前端 API client
  src/components/     检测表单、结果面板、历史表格
  src/pages/          页面组合
```
## 腾讯朱雀文本 AI 检测配置

当前 `/api/detect-text-ai` 已默认切到腾讯云文本内容安全 TMS 的 `TEXT_AIGC` 检测能力，效果上对应腾讯朱雀一类的 AI 文本识别能力。朱雀网页端有登录、验证码和动态会话，不适合后端硬模拟；项目使用腾讯云正式 API 更稳定。

在项目根目录 `.env` 中配置：

```text
TEXT_AI_PROVIDER=tencent
TENCENTCLOUD_SECRET_ID=你的腾讯云 SecretId
TENCENTCLOUD_SECRET_KEY=你的腾讯云 SecretKey
TENCENTCLOUD_REGION=ap-guangzhou
TENCENT_TMS_BIZ_TYPE=你的文本安全 BizType
```

如果腾讯云控制台没有单独创建业务类型，可以先不填 `TENCENT_TMS_BIZ_TYPE` 试运行；如果接口提示业务类型不存在或未开通，需要去腾讯云内容安全控制台创建文本检测策略，并把对应 BizType 写入 `.env`。

如需临时切回 Sapling：

```text
TEXT_AI_PROVIDER=sapling
SAPLING_API_KEY=你的 Sapling API Key
```

## 腾讯图片 AI 检测配置

当前 `/api/detect-images` 和 `/api/detect-image-upload` 已默认切到腾讯云图片内容安全 IMS 的 `IMAGE_AIGC` 检测能力。图片 URL 会使用 `FileUrl`，本地拖拽上传会使用 `FileContent`。

`.env` 示例：

```text
IMAGE_AI_PROVIDER=tencent
TENCENTCLOUD_SECRET_ID=你的腾讯云 SecretId
TENCENTCLOUD_SECRET_KEY=你的腾讯云 SecretKey
TENCENTCLOUD_REGION=ap-guangzhou
TENCENT_IMS_BIZ_TYPE=你的图片安全 BizType
```

如需临时切回 Sightengine，可设置：

```text
IMAGE_AI_PROVIDER=sightengine
SIGHTENGINE_API_USER=你的 Sightengine API 用户
SIGHTENGINE_API_SECRET=你的 Sightengine API 密钥
```
