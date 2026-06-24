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


SAPLING_ENDPOINT = "https://api.sapling.ai/api/v1/aidetect"
TENCENT_TMS_ENDPOINT = "https://tms.tencentcloudapi.com"
TENCENT_TMS_HOST = "tms.tencentcloudapi.com"
TENCENT_TMS_SERVICE = "tms"
TENCENT_TMS_ACTION = "TextModeration"
TENCENT_TMS_VERSION = "2020-12-29"
BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class TextAiDetection:
    ai_generated: float
    human: float
    summary: str
    sentences: list[dict[str, Any]]
    raw: dict[str, Any]
    provider: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_ai_generated_text(text: str, timeout: int = 20) -> dict[str, Any]:
    clean_text = str(text or "").strip()
    if len(clean_text) < 50:
        raise ValueError("文本过短，建议至少输入 50 个字符后再检测。")

    env_values = load_local_env()
    provider = get_env("TEXT_AI_PROVIDER", env_values, "tencent").strip().lower()
    if provider in {"tencent", "tencent_tms", "zhuque", "zhuque_tms"}:
        return detect_with_tencent_tms(clean_text, env_values, timeout=timeout)
    if provider == "sapling":
        return detect_with_sapling(clean_text, env_values, timeout=timeout)
    if provider == "auto":
        if has_tencent_config(env_values):
            return detect_with_tencent_tms(clean_text, env_values, timeout=timeout)
        return detect_with_sapling(clean_text, env_values, timeout=timeout)
    raise ValueError("未知文本 AI 检测服务，请将 TEXT_AI_PROVIDER 设置为 tencent、sapling 或 auto。")


def detect_with_tencent_tms(text: str, env_values: dict[str, str], timeout: int = 20) -> dict[str, Any]:
    secret_id = get_env("TENCENTCLOUD_SECRET_ID", env_values)
    secret_key = get_env("TENCENTCLOUD_SECRET_KEY", env_values)
    if not secret_id or not secret_key:
        raise ValueError(
            "未配置腾讯云文本检测密钥。请在 .env 中设置 TENCENTCLOUD_SECRET_ID 和 TENCENTCLOUD_SECRET_KEY。"
        )

    region = get_env("TENCENTCLOUD_REGION", env_values, "ap-guangzhou")
    biz_type = get_env("TENCENT_TMS_BIZ_TYPE", env_values) or get_env("TENCENTCLOUD_TMS_BIZ_TYPE", env_values)
    source_language = get_env("TENCENT_TMS_SOURCE_LANGUAGE", env_values, "zh")

    payload: dict[str, Any] = {
        "Content": base64.b64encode(text[:20_000].encode("utf-8")).decode("ascii"),
        "Type": "TEXT_AIGC",
        "SourceLanguage": source_language,
    }
    if biz_type:
        payload["BizType"] = biz_type

    payload_text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    headers = build_tencent_headers(payload_text, secret_id, secret_key, region)
    response = requests.post(TENCENT_TMS_ENDPOINT, headers=headers, data=payload_text.encode("utf-8"), timeout=timeout)
    data = response.json()
    if response.status_code >= 400 or data.get("Response", {}).get("Error"):
        error = data.get("Response", {}).get("Error") or {}
        message = error.get("Message") or response.text[:300]
        raise ValueError(f"腾讯云 TMS 检测失败：{message}")

    result = data.get("Response") or {}
    score = extract_tencent_ai_score(result)
    detection = TextAiDetection(
        ai_generated=score,
        human=max(0.0, 1.0 - score),
        summary=risk_label(score),
        sentences=[],
        raw=minimal_tencent_raw(result),
        provider="tencent_tms",
    )
    return detection.to_dict()


def build_tencent_headers(payload_text: str, secret_id: str, secret_key: str, region: str) -> dict[str, str]:
    timestamp = int(dt.datetime.now(dt.timezone.utc).timestamp())
    date = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).strftime("%Y-%m-%d")
    hashed_payload = hashlib.sha256(payload_text.encode("utf-8")).hexdigest()

    canonical_request = "\n".join(
        [
            "POST",
            "/",
            "",
            f"content-type:application/json; charset=utf-8\nhost:{TENCENT_TMS_HOST}\nx-tc-action:{TENCENT_TMS_ACTION.lower()}\n",
            "content-type;host;x-tc-action",
            hashed_payload,
        ]
    )
    credential_scope = f"{date}/{TENCENT_TMS_SERVICE}/tc3_request"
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
        "Host": TENCENT_TMS_HOST,
        "X-TC-Action": TENCENT_TMS_ACTION,
        "X-TC-Timestamp": str(timestamp),
        "X-TC-Version": TENCENT_TMS_VERSION,
        "X-TC-Region": region,
    }


def get_tencent_signature_key(secret_key: str, date: str) -> bytes:
    secret_date = hmac.new(("TC3" + secret_key).encode("utf-8"), date.encode("utf-8"), hashlib.sha256).digest()
    secret_service = hmac.new(secret_date, TENCENT_TMS_SERVICE.encode("utf-8"), hashlib.sha256).digest()
    return hmac.new(secret_service, b"tc3_request", hashlib.sha256).digest()


def extract_tencent_ai_score(result: dict[str, Any]) -> float:
    candidates: list[Any] = [
        result.get("Score"),
        result.get("AiDetectScore"),
        result.get("AigcScore"),
        result.get("AIProbability"),
    ]
    for detail_key in ["DetailResults", "RiskDetails", "LabelResults"]:
        details = result.get(detail_key)
        if isinstance(details, list):
            for item in details:
                if isinstance(item, dict):
                    candidates.extend([item.get("Score"), item.get("AiDetectScore"), item.get("Probability")])

    for value in candidates:
        score = parse_score(value)
        if score is not None:
            return score

    suggestion = str(result.get("Suggestion") or "").lower()
    label = str(result.get("Label") or "").lower()
    if suggestion == "block" or "aigc" in label or "ai" in label:
        return 0.9
    if suggestion == "review":
        return 0.6
    if suggestion == "pass":
        return 0.1
    return 0.0


def parse_score(value: Any) -> float | None:
    if value is None:
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if score > 1:
        score = score / 100.0
    return clamp01(score)


def detect_with_sapling(text: str, env_values: dict[str, str], timeout: int = 20) -> dict[str, Any]:
    api_key = get_env("SAPLING_API_KEY", env_values)
    if not api_key:
        raise ValueError("未配置 Sapling API。请设置环境变量 SAPLING_API_KEY，或在项目根目录 .env 中配置。")
    response = requests.post(
        SAPLING_ENDPOINT,
        json={
            "key": api_key,
            "text": text[:200_000],
            "sent_scores": True,
            "score_string": False,
        },
        timeout=timeout,
    )
    data = response.json()
    if response.status_code >= 400:
        raise ValueError(str(data.get("msg") or data.get("error") or response.text[:300]))
    score = clamp01(data.get("score", 0.0))
    result = TextAiDetection(
        ai_generated=score,
        human=max(0.0, 1.0 - score),
        summary=risk_label(score),
        sentences=normalize_sentence_scores(data.get("sentence_scores") or []),
        raw=minimal_sapling_raw(data),
        provider="sapling",
    )
    return result.to_dict()


def has_tencent_config(env_values: dict[str, str]) -> bool:
    return bool(get_env("TENCENTCLOUD_SECRET_ID", env_values) and get_env("TENCENTCLOUD_SECRET_KEY", env_values))


def get_env(key: str, env_values: dict[str, str], default: str = "") -> str:
    return os.getenv(key, env_values.get(key, default)).strip()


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


def normalize_sentence_scores(items: list[Any]) -> list[dict[str, Any]]:
    rows = []
    for item in items[:20]:
        if not isinstance(item, dict):
            continue
        sentence = str(item.get("sentence") or "").strip()
        if not sentence:
            continue
        score = clamp01(item.get("score", 0.0))
        rows.append({"sentence": sentence, "score": score, "label": risk_label(score)})
    return rows


def minimal_tencent_raw(data: dict[str, Any]) -> dict[str, Any]:
    keep = {}
    for key in ["Suggestion", "Label", "Score", "RequestId", "DetailResults", "RiskDetails", "LabelResults"]:
        if key in data:
            keep[key] = data[key]
    return keep


def minimal_sapling_raw(data: dict[str, Any]) -> dict[str, Any]:
    keep = {}
    for key in ["score", "text"]:
        if key in data:
            keep[key] = data[key]
    return keep


def clamp01(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def risk_label(score: float) -> str:
    if score >= 0.8:
        return "高风险：文本疑似 AI 生成"
    if score >= 0.5:
        return "中风险：文本可能含 AI 生成特征"
    return "低风险：暂未发现明显 AI 生成特征"
