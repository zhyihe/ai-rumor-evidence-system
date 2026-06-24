from __future__ import annotations

import os
import random
import re
import smtplib
import time
import hashlib
import json
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ai_rumor_evidence_system.workflow import EvidenceWorkflowOptions, run_evidence_workflow
from rumor_system.database import delete_detection, get_detection, insert_detection, list_detections
from rumor_system.experiment_service import list_result_files, load_experiment_results, summarize_experiments
from rumor_system.model_registry import find_checkpoint, list_checkpoints
from rumor_system.model_service import ModelConfig, RumorModelService
from rumor_system.news_service import count_rumors, list_rumor_categories, load_rumors, load_trending_rumors
from rumor_system.sightengine_service import detect_ai_generated_images, detect_ai_generated_upload
from rumor_system.spread_search import search_spread
from rumor_system.text_ai_service import detect_ai_generated_text
from rumor_system.web_scraper import scrape_article
from rumor_system.web_scraper import ARTICLE_SELECTORS
from rumor_system.webpage_extractor import extract_url


CHECKPOINT_DIR = Path(os.getenv("RUMOR_CHECKPOINT_DIR", "mcfend_checkpoints"))
DEFAULT_SOCIAL_CHECKPOINT = Path(
    os.getenv(
        "RUMOR_SOCIAL_CHECKPOINT",
        os.getenv(
            "RUMOR_CHECKPOINT",
            str(CHECKPOINT_DIR / "bert_emo_bert-base-chinese_multi_source_seed42_ml256_cml128_mc20.pt"),
        ),
    )
)
DEFAULT_TEXT_CHECKPOINT = Path(
    os.getenv(
        "RUMOR_TEXT_CHECKPOINT",
        str(CHECKPOINT_DIR / "bert_bert-base-chinese_multi_source_seed42_ml256_cml128_mc20.pt"),
    )
)
DEFAULT_CHECKPOINT = Path(
    os.getenv(
        "RUMOR_CHECKPOINT",
        str(CHECKPOINT_DIR / "bert_emo_bert-base-chinese_multi_source_seed42_ml256_cml128_mc20.pt"),
    )
)
DB_PATH = Path(os.getenv("RUMOR_DB", "rumor_system/rumor_detection.db"))
STATIC_DIR = Path(__file__).resolve().parent / "static"
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("RUMOR_DATA_DIR", "mcfend"))
EXTRACT_CACHE_TTL_SECONDS = int(os.getenv("RUMOR_EXTRACT_CACHE_TTL", "600"))
EXTRACT_CACHE_MAX_SIZE = int(os.getenv("RUMOR_EXTRACT_CACHE_SIZE", "128"))
SCRAPE_TIMEOUT_SECONDS = float(os.getenv("RUMOR_SCRAPE_TIMEOUT", "6"))
FALLBACK_SCRAPE_TIMEOUT_SECONDS = float(os.getenv("RUMOR_FALLBACK_SCRAPE_TIMEOUT", "4"))
EXTRACT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
EVIDENCE_OUTPUT_DIR = BASE_DIR / "ai_rumor_evidence_system" / "output"


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class PredictRequest(BaseModel):
    title: str = Field(..., min_length=1)
    content: str = ""
    hashtag: str = ""
    comments: list[str] = Field(default_factory=list)
    social_stats: dict[str, float] = Field(default_factory=dict)
    pic_url: str = ""
    platform: str = "manual"
    user_account: str = ""


class PredictResponse(BaseModel):
    id: int
    prediction: str
    probabilities: dict[str, float]
    confidence: float
    checkpoint: str
    model: str
    inference_ms: float
    input_hash: str
    input_chars: int
    input_comments_count: int
    warnings: list[str] = Field(default_factory=list)


class SelectModelRequest(BaseModel):
    checkpoint_id: str = Field(..., min_length=1)


class ExtractUrlRequest(BaseModel):
    url: str = Field(..., min_length=8)


class SpreadSearchRequest(BaseModel):
    title: str = Field(..., min_length=1)
    content: str = ""
    platforms: list[str] = Field(default_factory=list)
    limit: int = 10


class ImageDetectionRequest(BaseModel):
    image_urls: list[str] = Field(default_factory=list)
    image_url: str = ""
    source_url: str = ""


class TextAiDetectionRequest(BaseModel):
    title: str = ""
    content: str = ""
    text: str = ""


class EvidenceEvaluateRequest(BaseModel):
    title: str = ""
    content: str = ""
    text: str = ""
    limit: int = 8
    weibo_check: bool = True
    official_web_check: bool = True
    xhs_check: bool = False
    douyin_check: bool = False
    all_platform_check: bool = False
    all_evidence_check: bool = False
    max_weibo_queries: int = 2
    max_weibo_results_per_query: int = 3
    max_official_web_queries: int = 2
    max_official_web_results_per_query: int = 5
    official_web_search_types: str = "web"
    max_xhs_queries: int = 1
    max_xhs_results_per_query: int = 3
    max_douyin_queries: int = 1
    max_douyin_results_per_query: int = 3


class LoginCodeRequest(BaseModel):
    account: str = Field(..., min_length=5)


class VerifyLoginCodeRequest(BaseModel):
    account: str = Field(..., min_length=5)
    code: str = Field(..., min_length=4, max_length=8)


AUTH_CODES: dict[str, dict[str, Any]] = {}
CODE_TTL_SECONDS = 600


def model_to_dict(model: BaseModel) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


def get_extract_cache(url: str) -> dict[str, Any] | None:
    item = EXTRACT_CACHE.get(url)
    if not item:
        return None
    expires_at, data = item
    if expires_at < time.time():
        EXTRACT_CACHE.pop(url, None)
        return None
    cached = dict(data)
    cached["cache_hit"] = True
    return cached


def set_extract_cache(url: str, data: dict[str, Any]) -> None:
    if len(EXTRACT_CACHE) >= EXTRACT_CACHE_MAX_SIZE:
        oldest_key = min(EXTRACT_CACHE, key=lambda key: EXTRACT_CACHE[key][0])
        EXTRACT_CACHE.pop(oldest_key, None)
    cached = dict(data)
    cached["cache_hit"] = False
    EXTRACT_CACHE[url] = (time.time() + EXTRACT_CACHE_TTL_SECONDS, cached)


def payload_fingerprint(payload: dict[str, Any]) -> tuple[str, int, int]:
    normalized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    input_chars = len(str(payload.get("title") or "")) + len(str(payload.get("content") or ""))
    comments = payload.get("comments") or []
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16], input_chars, len(comments)


SOCIAL_SIGNAL_KEYS = {
    "comments_count",
    "comment_sum",
    "like_sum",
    "repost_sum",
    "known_user_count",
    "verified_user_count",
    "follower_sum",
    "following_sum",
    "interaction_sum",
}


def has_social_context(payload: dict[str, Any]) -> bool:
    comments = [str(item).strip() for item in payload.get("comments") or [] if str(item).strip()]
    if comments:
        return True
    stats = payload.get("social_stats") or {}
    for key in SOCIAL_SIGNAL_KEYS:
        try:
            if float(stats.get(key, 0) or 0) > 0:
                return True
        except (TypeError, ValueError):
            continue
    return False


def routed_model_service(payload: dict[str, Any]) -> tuple[RumorModelService, str]:
    if has_social_context(payload):
        return social_model_service, "检测到评论/互动/账号等社交上下文，自动使用 BERT-EMO。"
    if text_model_service.config.checkpoint.exists():
        return text_model_service, "未检测到评论或社交上下文，自动使用 BERT 文本模型。"
    return social_model_service, "未检测到评论或社交上下文，但缺少 BERT 文本模型 checkpoint，回退使用 BERT-EMO。"


def input_quality_warnings(payload: dict[str, Any], input_chars: int, comments_count: int, routed_model: str) -> list[str]:
    warnings: list[str] = []
    content = str(payload.get("content") or "").strip()
    title = str(payload.get("title") or "").strip()
    text = f"{title} {content}".strip()
    if input_chars < 30:
        warnings.append("当前正文过短，缺少可核查新闻语义，模型结果仅供参考。")
    if comments_count == 0 and routed_model == "bert_emo":
        warnings.append("当前输入没有评论/社交上下文，BERT-EMO 的社交特征未充分发挥。")
    if comments_count == 0 and routed_model == "bert":
        warnings.append("当前输入没有评论/社交上下文，系统已自动切换为 BERT 文本模型。")
    if text and not re.search(r"(网传|传言|消息|报道|官方|辟谣|证实|回应|发布|通知|警方|医院|学校|政府|专家|研究|称|表示)", text):
        warnings.append("当前内容更像普通观点或短帖，不一定适合直接做事实/谣言二分类。")
    return warnings


def model_payload_from_page(data: dict[str, Any], fallback_url: str) -> dict[str, Any]:
    images = data.get("images") or []
    pic_url = images[0] if isinstance(images, list) and images else data.get("pic_url", "")
    social_stats = data.get("social_stats") or {}
    default_stats = {
        "posts_count": 0,
        "comments_count": 0,
        "like_sum": 0,
        "comment_sum": 0,
        "repost_sum": 0,
        "known_user_count": 0,
        "verified_user_count": 0,
        "follower_sum": 0,
        "following_sum": 0,
        "interaction_sum": 0,
    }
    default_stats.update({key: float(value or 0) for key, value in social_stats.items() if key in default_stats})
    comments = data.get("comments") or []
    if isinstance(comments, str):
        comments = [comments]
    return {
        "title": str(data.get("title") or ""),
        "content": str(data.get("content") or data.get("description") or ""),
        "hashtag": str(data.get("hashtag") or ""),
        "platform": str(data.get("site") or data.get("platform") or "web"),
        "pic_url": str(pic_url or ""),
        "image_urls": [str(item) for item in images if str(item).strip()][:8] if isinstance(images, list) else [],
        "comments": [str(item) for item in comments if str(item).strip()],
        "social_stats": default_stats,
        "source_url": str(data.get("url") or fallback_url),
        "author": str(data.get("author") or ""),
    }


def normalize_account(account: str) -> str:
    return account.strip().lower()


def is_email(account: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", account))


def is_http_url(url: str) -> bool:
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return False
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def make_login_code() -> str:
    return f"{random.SystemRandom().randint(0, 999999):06d}"


def send_login_email(to_email: str, code: str) -> tuple[bool, str | None]:
    # QQ 邮箱 SMTP 配置
    host = "smtp.qq.com"
    port = 587
    username = "1795651287@qq.com"  # 例如: 123456789@qq.com
    password = os.getenv("RUMOR_SMTP_PASSWORD", "")  # 请用环境变量提供邮箱授权码
    sender = username
    use_tls = True

    message = EmailMessage()
    message["Subject"] = "谣言识别系统登录验证码"
    message["From"] = sender
    message["To"] = to_email
    message.set_content(
        "\n".join(
            [
                "您好，",
                "",
                f"您的谣言识别系统登录验证码是：{code}",
                f"验证码 {CODE_TTL_SECONDS // 60} 分钟内有效。",
                "",
                "如果不是您本人操作，请忽略这封邮件。",
            ]
        )
    )

    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if use_tls:
                smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(message)
        return True, None
    except Exception as exc:
        return False, f"邮件发送失败：{exc}"


social_model_service = RumorModelService(
    ModelConfig(
        checkpoint=DEFAULT_SOCIAL_CHECKPOINT,
        model=os.getenv("RUMOR_SOCIAL_MODEL", os.getenv("RUMOR_MODEL", "bert_emo")),
        device=os.getenv("RUMOR_DEVICE", None),
        local_files_only=env_bool("RUMOR_LOCAL_FILES_ONLY", False),
    )
)
text_model_service = RumorModelService(
    ModelConfig(
        checkpoint=DEFAULT_TEXT_CHECKPOINT,
        model=os.getenv("RUMOR_TEXT_MODEL", "bert"),
        device=os.getenv("RUMOR_DEVICE", None),
        local_files_only=env_bool("RUMOR_LOCAL_FILES_ONLY", False),
    )
)

# Backwards compatibility for old code paths and UI labels: the social model is
# still the default interactive model, while /api/predict routes automatically.
model_service = social_model_service

app = FastAPI(title="Rumor Detection System", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "checkpoint_exists": social_model_service.config.checkpoint.exists() and text_model_service.config.checkpoint.exists(),
        "checkpoint": str(social_model_service.config.checkpoint),
        "model": social_model_service.config.model,
        "model_loaded": social_model_service.is_loaded or text_model_service.is_loaded,
        "routing": {
            "social": {
                "model": social_model_service.config.model,
                "checkpoint": str(social_model_service.config.checkpoint),
                "checkpoint_exists": social_model_service.config.checkpoint.exists(),
                "loaded": social_model_service.is_loaded,
            },
            "text": {
                "model": text_model_service.config.model,
                "checkpoint": str(text_model_service.config.checkpoint),
                "checkpoint_exists": text_model_service.config.checkpoint.exists(),
                "loaded": text_model_service.is_loaded,
            },
        },
    }


@app.post("/api/auth/request-code")
def request_login_code(request: LoginCodeRequest) -> dict[str, Any]:
    account = normalize_account(request.account)
    if not is_email(account):
        raise HTTPException(status_code=400, detail="请输入有效邮箱。")

    code = make_login_code()
    AUTH_CODES[account] = {
        "code": code,
        "expires_at": time.time() + CODE_TTL_SECONDS,
        "attempts": 0,
    }
    sent, warning = send_login_email(account, code)
    response: dict[str, Any] = {
        "account": account,
        "sent": sent,
        "expires_in": CODE_TTL_SECONDS,
    }
    if warning:
        response["warning"] = warning
    if not sent:
        response["dev_code"] = code
    return response


@app.post("/api/auth/verify-code")
def verify_login_code(request: VerifyLoginCodeRequest) -> dict[str, Any]:
    account = normalize_account(request.account)
    record = AUTH_CODES.get(account)
    if not record:
        raise HTTPException(status_code=400, detail="请先获取邮箱验证码。")
    if time.time() > float(record["expires_at"]):
        AUTH_CODES.pop(account, None)
        raise HTTPException(status_code=400, detail="验证码已过期，请重新获取。")
    record["attempts"] = int(record.get("attempts", 0)) + 1
    if record["attempts"] > 5:
        AUTH_CODES.pop(account, None)
        raise HTTPException(status_code=400, detail="验证码错误次数过多，请重新获取。")
    if str(record["code"]) != request.code.strip():
        raise HTTPException(status_code=400, detail="验证码不正确。")
    AUTH_CODES.pop(account, None)
    return {
        "ok": True,
        "account": account,
        "login_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


@app.post("/api/predict", response_model=PredictResponse)
def predict(request: PredictRequest) -> dict[str, Any]:
    try:
        payload = model_to_dict(request)
        input_hash, input_chars, input_comments_count = payload_fingerprint(payload)
        service, routing_reason = routed_model_service(payload)
        started = time.perf_counter()
        model_payload = {key: payload.get(key) for key in ["title", "content", "hashtag", "comments", "social_stats", "pic_url", "platform"]}
        result = service.predict(**model_payload)
        result.update(
            {
                "inference_ms": round((time.perf_counter() - started) * 1000, 2),
                "input_hash": input_hash,
                "input_chars": input_chars,
                "input_comments_count": input_comments_count,
                "warnings": [
                    routing_reason,
                    *input_quality_warnings(payload, input_chars, input_comments_count, result["model"]),
                ],
            }
        )
        detection_id = insert_detection(DB_PATH, payload, result)
        return {"id": detection_id, **result}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/history")
def history(limit: int = 50, account: str = "") -> list[dict[str, Any]]:
    safe_limit = max(1, min(limit, 200))
    return list_detections(DB_PATH, limit=safe_limit, account=account)


@app.get("/api/history/{detection_id}")
def history_detail(detection_id: int, account: str = "") -> dict[str, Any]:
    row = get_detection(DB_PATH, detection_id, account=account)
    if row is None:
        raise HTTPException(status_code=404, detail="Detection record not found.")
    return row


@app.delete("/api/history/{detection_id}")
def remove_history(detection_id: int, account: str = "") -> dict[str, bool]:
    deleted = delete_detection(DB_PATH, detection_id, account=account)
    if not deleted:
        raise HTTPException(status_code=404, detail="Detection record not found.")
    return {"ok": True}


@app.get("/api/model-info")
def model_info() -> dict[str, Any]:
    return {
        "model": social_model_service.config.model,
        "checkpoint": str(social_model_service.config.checkpoint),
        "checkpoint_id": social_model_service.config.checkpoint.name,
        "checkpoint_exists": social_model_service.config.checkpoint.exists() and text_model_service.config.checkpoint.exists(),
        "device": social_model_service.device_name or text_model_service.device_name,
        "loaded": social_model_service.is_loaded or text_model_service.is_loaded,
        "max_length": social_model_service.config.max_length,
        "max_comments": social_model_service.config.max_comments,
        "routing": {
            "social": {
                "model": social_model_service.config.model,
                "checkpoint": str(social_model_service.config.checkpoint),
                "checkpoint_id": social_model_service.config.checkpoint.name,
                "checkpoint_exists": social_model_service.config.checkpoint.exists(),
                "loaded": social_model_service.is_loaded,
            },
            "text": {
                "model": text_model_service.config.model,
                "checkpoint": str(text_model_service.config.checkpoint),
                "checkpoint_id": text_model_service.config.checkpoint.name,
                "checkpoint_exists": text_model_service.config.checkpoint.exists(),
                "loaded": text_model_service.is_loaded,
            },
        },
    }


@app.get("/api/checkpoints")
def checkpoints() -> list[dict[str, Any]]:
    return [item.to_dict() for item in list_checkpoints(CHECKPOINT_DIR)]


@app.post("/api/model/select")
def select_model(request: SelectModelRequest) -> dict[str, Any]:
    checkpoint = find_checkpoint(CHECKPOINT_DIR, request.checkpoint_id)
    if checkpoint is None:
        raise HTTPException(status_code=404, detail="Checkpoint not found.")
    target_service = text_model_service if checkpoint.model in {"bert", "roberta"} else social_model_service
    target_service.switch_checkpoint(
        Path(checkpoint.path),
        model=checkpoint.model if checkpoint.model != "unknown" else None,
        pretrained=checkpoint.pretrained if checkpoint.pretrained != "unknown" else None,
    )
    return model_info()


@app.get("/api/experiments")
def experiments() -> dict[str, Any]:
    rows = load_experiment_results(BASE_DIR)
    return {
        "files": list_result_files(BASE_DIR),
        "summary": summarize_experiments(rows),
        "rows": [row.to_dict() for row in rows],
    }


@app.get("/api/rumor-categories")
def rumor_categories() -> list[dict[str, Any]]:
    return list_rumor_categories(DATA_DIR)


@app.get("/api/trending-rumors")
def trending_rumors(limit: int = 28) -> list[dict[str, Any]]:
    safe_limit = max(6, min(limit, 80))
    return [item.to_dict() for item in load_trending_rumors(DATA_DIR, limit=safe_limit)]


@app.get("/api/rumors")
def rumors(category: str = "全部", limit: int = 30, page: int = 1) -> dict[str, Any]:
    safe_limit = max(1, min(limit, 100))
    safe_page = max(1, page)
    total = count_rumors(DATA_DIR, category=category)
    total_pages = max(1, (total + safe_limit - 1) // safe_limit)
    current_page = min(safe_page, total_pages)
    rows = load_rumors(DATA_DIR, category=category, limit=safe_limit, page=current_page)
    return {
        "category": category,
        "page": current_page,
        "page_size": safe_limit,
        "total": total,
        "total_pages": total_pages,
        "items": [item.to_dict() for item in rows],
    }


@app.post("/api/extract-url")
def extract_webpage(request: ExtractUrlRequest) -> dict[str, Any]:
    clean_url = request.url.strip()
    if not is_http_url(clean_url):
        raise HTTPException(status_code=400, detail="请输入有效的 http/https 网页 URL。")
    cached = get_extract_cache(clean_url)
    if cached:
        return cached
    started = time.perf_counter()
    scrape_errors = []
    try:
        try:
            data = scrape_article(clean_url, timeout=SCRAPE_TIMEOUT_SECONDS).to_dict()
        except Exception as first_exc:
            scrape_errors.append(str(first_exc))
            elapsed = time.perf_counter() - started
            if elapsed >= SCRAPE_TIMEOUT_SECONDS:
                raise first_exc
            try:
                data = extract_url(clean_url, timeout=FALLBACK_SCRAPE_TIMEOUT_SECONDS).to_dict()
            except Exception as second_exc:
                scrape_errors.append(str(second_exc))
                raise ValueError("；".join(error for error in scrape_errors if error)) from second_exc
        if not data.get("content") or len(str(data.get("content") or "")) < 80:
            raise ValueError("未能从该网页获取足够正文内容。")
        data["model_payload"] = model_payload_from_page(data, clean_url)
        data["extract_ms"] = round((time.perf_counter() - started) * 1000, 2)
        data["cache_hit"] = False
        set_extract_cache(clean_url, data)
        return data
    except Exception as exc:
        reason = str(exc).strip()
        message = "抓取失败，请尝试手动输入内容。"
        if reason:
            message = f"{message} 原因：{reason}"
        raise HTTPException(status_code=400, detail=message) from exc


@app.post("/api/search-spread")
def search_spread_endpoint(request: SpreadSearchRequest) -> dict[str, Any]:
    try:
        safe_limit = max(1, min(int(request.limit or 10), 20))
        return search_spread(
            title=request.title,
            content=request.content,
            platforms=request.platforms,
            limit=safe_limit,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"传播查询失败，请稍后重试或手动搜索。原因：{exc}") from exc


@app.post("/api/detect-images")
def detect_images_endpoint(request: ImageDetectionRequest) -> dict[str, Any]:
    try:
        urls = list(request.image_urls or [])
        if request.image_url:
            urls.append(request.image_url)
        if request.source_url and not urls:
            try:
                page = scrape_article(request.source_url, timeout=SCRAPE_TIMEOUT_SECONDS).to_dict()
                urls.extend(str(item) for item in page.get("images") or [])
            except Exception as exc:
                raise ValueError(f"网页图片抓取失败：{exc}") from exc
        return detect_ai_generated_images(urls)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"图片 AI 检测失败。原因：{exc}") from exc


@app.post("/api/detect-image-upload")
async def detect_image_upload_endpoint(file: UploadFile = File(...)) -> dict[str, Any]:
    try:
        if not str(file.content_type or "").startswith("image/"):
            raise ValueError("请上传图片文件。")
        content = await file.read()
        if len(content) > 8 * 1024 * 1024:
            raise ValueError("图片过大，请上传 8MB 以内的图片。")
        return detect_ai_generated_upload(file.filename or "uploaded-image", content, file.content_type or "image/jpeg")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"图片 AI 检测失败。原因：{exc}") from exc


@app.post("/api/detect-text-ai")
def detect_text_ai_endpoint(request: TextAiDetectionRequest) -> dict[str, Any]:
    try:
        text = request.text or f"{request.title}\n{request.content}".strip()
        return detect_ai_generated_text(text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"文本 AI 检测失败。原因：{exc}") from exc


@app.post("/api/evidence/evaluate")
def evaluate_evidence_endpoint(request: EvidenceEvaluateRequest) -> dict[str, Any]:
    try:
        text = request.text or f"{request.title}\n{request.content}".strip()
        if len(text) < 2:
            raise ValueError("请输入需要核验的文本。")
        return run_evidence_workflow(
            title=request.title,
            text=request.content or request.text,
            options=EvidenceWorkflowOptions(
                limit=request.limit,
                weibo_check=request.weibo_check,
                official_web_check=request.official_web_check,
                xhs_check=request.xhs_check,
                douyin_check=request.douyin_check,
                all_platform_check=request.all_platform_check,
                all_evidence_check=request.all_evidence_check,
                max_weibo_queries=request.max_weibo_queries,
                max_weibo_results_per_query=request.max_weibo_results_per_query,
                max_official_web_queries=request.max_official_web_queries,
                max_official_web_results_per_query=request.max_official_web_results_per_query,
                official_web_search_types=[
                    item.strip()
                    for item in request.official_web_search_types.split(",")
                    if item.strip()
                ],
                max_xhs_queries=request.max_xhs_queries,
                max_xhs_results_per_query=request.max_xhs_results_per_query,
                max_douyin_queries=request.max_douyin_queries,
                max_douyin_results_per_query=request.max_douyin_results_per_query,
            ),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"证据核验失败。原因：{exc}") from exc


@app.get("/api/evidence/report", response_class=PlainTextResponse)
def evidence_report(format: str = "markdown") -> PlainTextResponse:
    suffix = "json" if format.lower() == "json" else "md"
    path = (EVIDENCE_OUTPUT_DIR / f"last_claim_report.{suffix}").resolve()
    output_root = EVIDENCE_OUTPUT_DIR.resolve()
    if output_root not in path.parents:
        raise HTTPException(status_code=400, detail="非法报告路径。")
    if not path.exists():
        raise HTTPException(status_code=404, detail="完整报告尚未生成，请先完成一次检测。")
    media_type = "application/json; charset=utf-8" if suffix == "json" else "text/markdown; charset=utf-8"
    return PlainTextResponse(path.read_text(encoding="utf-8-sig"), media_type=media_type)


@app.get("/api/scraper/domains")
def scraper_domains() -> dict[str, Any]:
    return {
        "domain_count": len(ARTICLE_SELECTORS),
        "domains": sorted(ARTICLE_SELECTORS.keys()),
    }
