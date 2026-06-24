from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests


# The module name is kept for compatibility with app.py. The implementation now
# uses Tencent Cloud IMS IMAGE_AIGC by default, with Sightengine as an optional fallback.
SIGHTENGINE_ENDPOINT = "https://api.sightengine.com/1.0/check.json"
TENCENT_IMS_ENDPOINT = "https://ims.tencentcloudapi.com"
TENCENT_IMS_HOST = "ims.tencentcloudapi.com"
TENCENT_IMS_SERVICE = "ims"
TENCENT_IMS_ACTION = "ImageModeration"
TENCENT_IMS_VERSION = "2020-12-29"
BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class ImageAiDetection:
    url: str
    ai_generated: float
    real: float
    status: str
    error: str = ""
    raw: dict[str, Any] | None = None
    provider: str = "tencent_ims"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["raw"] = self.raw or {}
        return data


def detect_ai_generated_images(image_urls: list[str], timeout: int = 20) -> dict[str, Any]:
    env_values = load_local_env()
    provider = get_env("IMAGE_AI_PROVIDER", env_values, "tencent").lower()

    cleaned_urls = dedupe_urls(image_urls)
    if not cleaned_urls:
        raise ValueError("没有可检测的图片 URL。请先抓取包含图片的网页，或手动填写图片 URL。")

    if provider in {"tencent", "tencent_ims", "zhuque", "zhuque_ims"}:
        credentials = get_tencent_credentials(env_values)
        results = [
            detect_one_tencent_url(url, credentials, env_values, timeout=timeout).to_dict()
            for url in cleaned_urls[:8]
        ]
    elif provider == "sightengine":
        api_user, api_secret = get_sightengine_credentials(env_values)
        results = [
            detect_one_sightengine_url(url, api_user, api_secret, timeout=timeout).to_dict()
            for url in cleaned_urls[:8]
        ]
    else:
        raise ValueError("未知图片 AI 检测服务，请将 IMAGE_AI_PROVIDER 设置为 tencent 或 sightengine。")

    valid_scores = [item["ai_generated"] for item in results if not item.get("error")]
    max_ai = max(valid_scores) if valid_scores else 0.0
    return {
        "count": len(results),
        "max_ai_generated": max_ai,
        "summary": risk_label(max_ai),
        "results": results,
        "provider": provider,
    }


def detect_ai_generated_upload(filename: str, content: bytes, content_type: str = "image/jpeg", timeout: int = 20) -> dict[str, Any]:
    env_values = load_local_env()
    provider = get_env("IMAGE_AI_PROVIDER", env_values, "tencent").lower()
    if not content:
        raise ValueError("上传图片为空。")

    if provider in {"tencent", "tencent_ims", "zhuque", "zhuque_ims"}:
        credentials = get_tencent_credentials(env_values)
        result = detect_one_tencent_upload(filename, content, credentials, env_values, timeout=timeout)
    elif provider == "sightengine":
        api_user, api_secret = get_sightengine_credentials(env_values)
        result = detect_one_sightengine_upload(filename, content, content_type, api_user, api_secret, timeout=timeout)
    else:
        raise ValueError("未知图片 AI 检测服务，请将 IMAGE_AI_PROVIDER 设置为 tencent 或 sightengine。")

    return {
        "count": 1,
        "max_ai_generated": result.ai_generated if not result.error else 0.0,
        "summary": risk_label(result.ai_generated if not result.error else 0.0),
        "results": [result.to_dict()],
        "provider": provider,
    }


def detect_one_tencent_url(
    url: str,
    credentials: tuple[str, str, str],
    env_values: dict[str, str],
    timeout: int = 20,
) -> ImageAiDetection:
    payload = build_tencent_image_payload(env_values)
    payload["FileUrl"] = url
    return send_tencent_image_request(url, payload, credentials, timeout=timeout)


def detect_one_tencent_upload(
    filename: str,
    content: bytes,
    credentials: tuple[str, str, str],
    env_values: dict[str, str],
    timeout: int = 20,
) -> ImageAiDetection:
    payload = build_tencent_image_payload(env_values)
    payload["FileContent"] = base64.b64encode(content).decode("ascii")
    return send_tencent_image_request(filename or "uploaded-image", payload, credentials, timeout=timeout)


def build_tencent_image_payload(env_values: dict[str, str]) -> dict[str, Any]:
    payload: dict[str, Any] = {"Type": "IMAGE_AIGC"}
    biz_type = get_env("TENCENT_IMS_BIZ_TYPE", env_values) or get_env("TENCENTCLOUD_IMS_BIZ_TYPE", env_values)
    if biz_type:
        payload["BizType"] = biz_type
    return payload


def send_tencent_image_request(
    label: str,
    payload: dict[str, Any],
    credentials: tuple[str, str, str],
    timeout: int = 20,
) -> ImageAiDetection:
    secret_id, secret_key, region = credentials
    try:
        payload_text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        headers = build_tencent_headers(payload_text, secret_id, secret_key, region)
        response = requests.post(
            TENCENT_IMS_ENDPOINT,
            headers=headers,
            data=payload_text.encode("utf-8"),
            timeout=timeout,
        )
        data = response.json()
        result = data.get("Response") or {}
        if response.status_code >= 400 or result.get("Error"):
            error = result.get("Error") or {}
            return ImageAiDetection(
                url=label,
                ai_generated=0.0,
                real=0.0,
                status="failure",
                error=str(error.get("Message") or response.text[:300]),
                raw=minimal_tencent_raw(result),
            )
        ai_score = extract_tencent_ai_score(result)
        return ImageAiDetection(
            url=label,
            ai_generated=ai_score,
            real=max(0.0, 1.0 - ai_score),
            status="success",
            raw=minimal_tencent_raw(result),
            provider="tencent_ims",
        )
    except Exception as exc:
        return ImageAiDetection(url=label, ai_generated=0.0, real=0.0, status="failure", error=str(exc))


def build_tencent_headers(payload_text: str, secret_id: str, secret_key: str, region: str) -> dict[str, str]:
    timestamp = int(dt.datetime.now(dt.timezone.utc).timestamp())
    date = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).strftime("%Y-%m-%d")
    hashed_payload = hashlib.sha256(payload_text.encode("utf-8")).hexdigest()
    canonical_request = "\n".join(
        [
            "POST",
            "/",
            "",
            f"content-type:application/json; charset=utf-8\nhost:{TENCENT_IMS_HOST}\nx-tc-action:{TENCENT_IMS_ACTION.lower()}\n",
            "content-type;host;x-tc-action",
            hashed_payload,
        ]
    )
    credential_scope = f"{date}/{TENCENT_IMS_SERVICE}/tc3_request"
    string_to_sign = "\n".join(
        [
            "TC3-HMAC-SHA256",
            str(timestamp),
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )
    signature = hmac.new(
        get_tencent_signature_key(secret_key, date),
        string_to_sign.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    authorization = (
        "TC3-HMAC-SHA256 "
        f"Credential={secret_id}/{credential_scope}, "
        "SignedHeaders=content-type;host;x-tc-action, "
        f"Signature={signature}"
    )
    return {
        "Authorization": authorization,
        "Content-Type": "application/json; charset=utf-8",
        "Host": TENCENT_IMS_HOST,
        "X-TC-Action": TENCENT_IMS_ACTION,
        "X-TC-Timestamp": str(timestamp),
        "X-TC-Version": TENCENT_IMS_VERSION,
        "X-TC-Region": region,
    }


def get_tencent_signature_key(secret_key: str, date: str) -> bytes:
    secret_date = hmac.new(("TC3" + secret_key).encode("utf-8"), date.encode("utf-8"), hashlib.sha256).digest()
    secret_service = hmac.new(secret_date, TENCENT_IMS_SERVICE.encode("utf-8"), hashlib.sha256).digest()
    return hmac.new(secret_service, b"tc3_request", hashlib.sha256).digest()


def extract_tencent_ai_score(result: dict[str, Any]) -> float:
    label = str(result.get("Label") or "").lower()
    suggestion = str(result.get("Suggestion") or "").lower()
    score = first_score(result)

    if any(key in label for key in ["aigc", "ai", "generated", "machine", "synthetic"]):
        return score if score is not None else 0.9
    if any(key in label for key in ["normal", "human", "real"]):
        return score if score is not None else 0.0
    if suggestion == "block":
        return score if score is not None else 0.9
    if suggestion == "review":
        return score if score is not None else 0.6
    if suggestion == "pass":
        return score if score is not None else 0.0
    return score if score is not None else 0.0


def first_score(result: dict[str, Any]) -> float | None:
    candidates: list[Any] = [
        result.get("Score"),
        result.get("AiDetectScore"),
        result.get("AigcScore"),
        result.get("AIProbability"),
    ]
    for detail_key in ["LabelResults", "RiskDetails", "DetailResults", "ObjectResults"]:
        details = result.get(detail_key)
        if isinstance(details, list):
            for item in details:
                if isinstance(item, dict):
                    candidates.extend([item.get("Score"), item.get("AiDetectScore"), item.get("Probability")])
    for value in candidates:
        parsed = parse_score(value)
        if parsed is not None:
            return parsed
    return None


def parse_score(value: Any) -> float | None:
    if value is None:
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if score > 1:
        score = score / 100.0
    return max(0.0, min(1.0, score))


def get_tencent_credentials(env_values: dict[str, str]) -> tuple[str, str, str]:
    secret_id = get_env("TENCENTCLOUD_SECRET_ID", env_values)
    secret_key = get_env("TENCENTCLOUD_SECRET_KEY", env_values)
    region = get_env("TENCENTCLOUD_REGION", env_values, "ap-guangzhou")
    if not secret_id or not secret_key:
        raise ValueError("未配置腾讯云密钥。请在 .env 中设置 TENCENTCLOUD_SECRET_ID 和 TENCENTCLOUD_SECRET_KEY。")
    return secret_id, secret_key, region


def get_sightengine_credentials(env_values: dict[str, str]) -> tuple[str, str]:
    api_user = get_env("SIGHTENGINE_API_USER", env_values)
    api_secret = get_env("SIGHTENGINE_API_SECRET", env_values)
    if not api_user or not api_secret:
        raise ValueError("未配置 Sightengine API。请设置 SIGHTENGINE_API_USER 和 SIGHTENGINE_API_SECRET。")
    return api_user, api_secret


def load_local_env() -> dict[str, str]:
    path = BASE_DIR / ".env"
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def get_env(key: str, env_values: dict[str, str], default: str = "") -> str:
    return os.getenv(key, env_values.get(key, default)).strip()


def detect_one_sightengine_url(url: str, api_user: str, api_secret: str, timeout: int = 20) -> ImageAiDetection:
    try:
        response = requests.get(
            SIGHTENGINE_ENDPOINT,
            params={"models": "genai", "url": url, "api_user": api_user, "api_secret": api_secret},
            timeout=timeout,
        )
        data = response.json()
        if response.status_code >= 400 or str(data.get("status", "")).lower() == "failure":
            return ImageAiDetection(
                url=url,
                ai_generated=0.0,
                real=0.0,
                status=str(data.get("status") or "failure"),
                error=str(data.get("error", {}).get("message") or data.get("message") or response.text[:300]),
                raw=minimal_sightengine_raw(data),
                provider="sightengine",
            )
        ai_score = parse_sightengine_ai_score(data)
        return ImageAiDetection(
            url=url,
            ai_generated=ai_score,
            real=max(0.0, 1.0 - ai_score),
            status=str(data.get("status") or "success"),
            raw=minimal_sightengine_raw(data),
            provider="sightengine",
        )
    except Exception as exc:
        return ImageAiDetection(url=url, ai_generated=0.0, real=0.0, status="failure", error=str(exc), provider="sightengine")


def detect_one_sightengine_upload(
    filename: str,
    content: bytes,
    content_type: str,
    api_user: str,
    api_secret: str,
    timeout: int = 20,
) -> ImageAiDetection:
    try:
        response = requests.post(
            SIGHTENGINE_ENDPOINT,
            data={"models": "genai", "api_user": api_user, "api_secret": api_secret},
            files={"media": (filename or "image.jpg", content, content_type or "application/octet-stream")},
            timeout=timeout,
        )
        data = response.json()
        if response.status_code >= 400 or str(data.get("status", "")).lower() == "failure":
            return ImageAiDetection(
                url=filename or "uploaded-image",
                ai_generated=0.0,
                real=0.0,
                status=str(data.get("status") or "failure"),
                error=str(data.get("error", {}).get("message") or data.get("message") or response.text[:300]),
                raw=minimal_sightengine_raw(data),
                provider="sightengine",
            )
        ai_score = parse_sightengine_ai_score(data)
        return ImageAiDetection(
            url=filename or "uploaded-image",
            ai_generated=ai_score,
            real=max(0.0, 1.0 - ai_score),
            status=str(data.get("status") or "success"),
            raw=minimal_sightengine_raw(data),
            provider="sightengine",
        )
    except Exception as exc:
        return ImageAiDetection(
            url=filename or "uploaded-image",
            ai_generated=0.0,
            real=0.0,
            status="failure",
            error=str(exc),
            provider="sightengine",
        )


def parse_sightengine_ai_score(data: dict[str, Any]) -> float:
    candidates = [
        data.get("type", {}).get("ai_generated") if isinstance(data.get("type"), dict) else None,
        data.get("ai_generated"),
        data.get("genai", {}).get("ai_generated") if isinstance(data.get("genai"), dict) else None,
    ]
    for value in candidates:
        parsed = parse_score(value)
        if parsed is not None:
            return parsed
    return 0.0


def minimal_tencent_raw(data: dict[str, Any]) -> dict[str, Any]:
    keep = {}
    for key in ["Suggestion", "Label", "Score", "RequestId", "LabelResults", "RiskDetails", "DetailResults"]:
        if key in data:
            keep[key] = data[key]
    return keep


def minimal_sightengine_raw(data: dict[str, Any]) -> dict[str, Any]:
    keep = {}
    for key in ["status", "request", "media", "type", "genai"]:
        if key in data:
            keep[key] = data[key]
    return keep


def risk_label(score: float) -> str:
    if score >= 0.8:
        return "高风险：图片疑似 AI 生成"
    if score >= 0.5:
        return "中风险：图片可能含 AI 生成特征"
    return "低风险：暂未发现明显 AI 生成特征"


def dedupe_urls(urls: list[str]) -> list[str]:
    seen = set()
    cleaned = []
    for url in urls:
        clean = str(url or "").strip()
        if not clean.startswith(("http://", "https://")) or clean in seen:
            continue
        seen.add(clean)
        cleaned.append(clean)
    return cleaned
