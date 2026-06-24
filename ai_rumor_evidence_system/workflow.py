from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_rumor_evidence_system.douyin_authority_search import run_douyin_search
from ai_rumor_evidence_system.evidence_service import evaluate_claim
from ai_rumor_evidence_system.export_claim_evidence_summary import (
    summarize_report,
    write_csv as write_evidence_summary_csv,
)
from ai_rumor_evidence_system.official_web_news_search import run_official_web_news_search
from ai_rumor_evidence_system.risk_assessment import assess_rumor_risk
from ai_rumor_evidence_system.weibo_authority_search import run_weibo_search
from ai_rumor_evidence_system.xiaohongshu_authority_search import run_xhs_search


OUT_DIR = Path(__file__).resolve().parent / "output"


@dataclass
class EvidenceWorkflowOptions:
    limit: int = 8
    weibo_check: bool = False
    official_web_check: bool = False
    xhs_check: bool = False
    douyin_check: bool = False
    all_platform_check: bool = False
    all_evidence_check: bool = False
    headed: bool = False
    max_weibo_queries: int = 6
    max_weibo_results_per_query: int = 8
    max_official_web_queries: int = 6
    max_official_web_results_per_query: int = 8
    official_web_search_types: list[str] | None = None
    official_web_timeout: int = 12
    official_web_delay: float = 0.8
    max_xhs_queries: int = 3
    max_xhs_results_per_query: int = 5
    max_douyin_queries: int = 3
    max_douyin_results_per_query: int = 5
    save_weibo_debug: bool = False
    save_xhs_debug: bool = False
    save_douyin_debug: bool = False
    load_weibo_media: bool = False
    load_xhs_media: bool = False
    load_douyin_media: bool = False
    weibo_timeout_ms: int = 25_000
    xhs_timeout_ms: int = 30_000
    douyin_timeout_ms: int = 35_000
    write_outputs: bool = True


def _safe_limit(value: int, default: int, min_value: int, max_value: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(min_value, min(number, max_value))


def normalize_options(options: EvidenceWorkflowOptions | None = None) -> EvidenceWorkflowOptions:
    opts = options or EvidenceWorkflowOptions()
    opts.limit = _safe_limit(opts.limit, 8, 1, 30)
    opts.max_weibo_queries = _safe_limit(opts.max_weibo_queries, 6, 0, 12)
    opts.max_weibo_results_per_query = _safe_limit(opts.max_weibo_results_per_query, 8, 0, 20)
    opts.max_official_web_queries = _safe_limit(opts.max_official_web_queries, 6, 0, 12)
    opts.max_official_web_results_per_query = _safe_limit(opts.max_official_web_results_per_query, 8, 0, 20)
    opts.max_xhs_queries = _safe_limit(opts.max_xhs_queries, 3, 0, 8)
    opts.max_xhs_results_per_query = _safe_limit(opts.max_xhs_results_per_query, 5, 0, 12)
    opts.max_douyin_queries = _safe_limit(opts.max_douyin_queries, 3, 0, 8)
    opts.max_douyin_results_per_query = _safe_limit(opts.max_douyin_results_per_query, 5, 0, 12)
    opts.official_web_search_types = opts.official_web_search_types or ["web", "news"]
    return opts


def run_evidence_workflow(title: str = "", text: str = "", options: EvidenceWorkflowOptions | None = None) -> dict[str, Any]:
    opts = normalize_options(options)
    result = evaluate_claim(title=title, content=text, limit=opts.limit)
    should_continue = result.get("decision_path") == "step2_need_weibo_authority_check"

    run_weibo = opts.weibo_check or opts.all_platform_check or opts.all_evidence_check
    run_official_web = opts.official_web_check or opts.all_evidence_check
    run_xhs = opts.xhs_check or opts.all_platform_check or opts.all_evidence_check
    run_douyin = opts.douyin_check or opts.all_platform_check or opts.all_evidence_check

    if should_continue and run_weibo and opts.max_weibo_queries and opts.max_weibo_results_per_query:
        result["weibo_authority_check"] = run_weibo_search(
            result["query"],
            max_queries=opts.max_weibo_queries,
            max_pages=1,
            max_results_per_query=opts.max_weibo_results_per_query,
            headed=opts.headed,
            save_debug=opts.save_weibo_debug,
            load_media=opts.load_weibo_media,
            timeout_ms=opts.weibo_timeout_ms,
        )

    if should_continue and run_official_web and opts.max_official_web_queries and opts.max_official_web_results_per_query:
        result["official_web_news_check"] = run_official_web_news_search(
            result["query"],
            max_queries=opts.max_official_web_queries,
            max_results_per_query=opts.max_official_web_results_per_query,
            search_types=opts.official_web_search_types,
            delay=opts.official_web_delay,
            timeout=opts.official_web_timeout,
        )

    if should_continue and run_xhs and opts.max_xhs_queries and opts.max_xhs_results_per_query:
        result["xiaohongshu_authority_check"] = run_xhs_search(
            result["query"],
            max_queries=opts.max_xhs_queries,
            max_results_per_query=opts.max_xhs_results_per_query,
            headed=opts.headed,
            save_debug=opts.save_xhs_debug,
            load_media=opts.load_xhs_media,
            timeout_ms=opts.xhs_timeout_ms,
        )

    if should_continue and run_douyin and opts.max_douyin_queries and opts.max_douyin_results_per_query:
        result["douyin_authority_check"] = run_douyin_search(
            result["query"],
            max_queries=opts.max_douyin_queries,
            max_results_per_query=opts.max_douyin_results_per_query,
            headed=opts.headed,
            save_debug=opts.save_douyin_debug,
            load_media=opts.load_douyin_media,
            timeout_ms=opts.douyin_timeout_ms,
        )

    result["risk_assessment"] = assess_rumor_risk(result)
    if opts.write_outputs:
        attach_report_outputs(result)
    result["api_summary"] = build_api_summary(result)
    return result


def attach_report_outputs(result: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "last_claim_report.json"
    markdown_path = OUT_DIR / "last_claim_report.md"
    evidence_summary_path = OUT_DIR / "claim_evidence_summary.csv"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    markdown_path.write_text(build_markdown_report(result), encoding="utf-8-sig")
    write_evidence_summary_csv(evidence_summary_path, summarize_report(result))
    result["report_paths"] = {
        "json_report": str(json_path),
        "markdown_report": str(markdown_path),
        "evidence_summary": str(evidence_summary_path),
    }


def build_markdown_report(result: dict[str, Any]) -> str:
    risk = result.get("risk_assessment") or {}
    summary = result.get("api_summary") or build_api_summary(result)
    category = risk.get("claim_category") or result.get("core_facts", {}).get("claim_category") or {}
    facts = result.get("core_facts") or {}
    lines = [
        "# 谣言证据核验报告",
        "",
        "## 输入文本",
        "",
        result.get("query", ""),
        "",
        "## 综合判断",
        "",
        f"- 最终风险：{summary.get('final_rumor_risk', '')}（{summary.get('final_rumor_score', '')}）",
        f"- 基础风险：{result.get('rumor_risk', '')}（{result.get('rumor_score', '')}）",
        f"- 事件类别：{category.get('label', '') or summary.get('claim_category_label', '')}",
        f"- 判断路径：{result.get('decision_path', '')}",
        f"- 历史最大相似度：{result.get('history_max_similarity', '')}",
        f"- 向量最大相似度：{result.get('vector_max_similarity', '')}",
        "",
        "## 核心事实",
        "",
        f"- 主体：{', '.join(facts.get('subjects') or []) or '未抽取到'}",
        f"- 时间：{', '.join(facts.get('times') or []) or '未抽取到'}",
        f"- 地点/机构：{', '.join(facts.get('locations') or []) or '未抽取到'}",
        f"- 事实句：{'；'.join(facts.get('claim_sentences') or []) or '未抽取到'}",
        "",
        "## 风险原因",
        "",
    ]
    for reason in risk.get("risk_reasons") or result.get("reasons") or []:
        lines.append(f"- {reason}")
    lines.extend(["", "## 平台证据摘要", ""])
    for platform, info in (summary.get("platforms") or {}).items():
        if not info:
            continue
        lines.append(
            f"- {platform}: stance={info.get('best_stance', '')}, "
            f"authority={info.get('best_authority_score', '')}, "
            f"results={info.get('result_count', '')}, "
            f"message={info.get('message', '')}"
        )
    lines.extend(["", "## 历史谣言匹配", ""])
    for index, item in enumerate(result.get("matched_historical_rumors") or [], start=1):
        lines.append(
            f"{index}. {item.get('title') or item.get('claim_text') or '未命名样本'} "
            f"相似度={item.get('similarity', '')} 来源={item.get('platform', '')}"
        )
    if not result.get("matched_historical_rumors"):
        lines.append("未命中强相关历史谣言。")
    return "\n".join(lines)


def _platform_summary(result: dict[str, Any], key: str) -> dict[str, Any] | None:
    check = result.get(key) or {}
    if not check:
        return None
    summary = check.get("summary") or {}
    return {
        "best_stance": summary.get("best_stance", ""),
        "best_authority_score": summary.get("best_authority_score", 0),
        "official_refute_count": summary.get("official_refute_count", 0),
        "official_support_count": summary.get("official_support_count", 0),
        "result_count": len(check.get("results") or []),
        "message": summary.get("message", ""),
    }


def build_api_summary(result: dict[str, Any]) -> dict[str, Any]:
    risk = result.get("risk_assessment") or {}
    category = risk.get("claim_category") or result.get("core_facts", {}).get("claim_category") or {}
    return {
        "rumor_risk": result.get("rumor_risk", ""),
        "rumor_score": result.get("rumor_score", 0),
        "final_rumor_risk": risk.get("final_rumor_risk", result.get("rumor_risk", "")),
        "final_rumor_score": risk.get("final_rumor_score", result.get("rumor_score", 0)),
        "claim_category": category.get("category", ""),
        "claim_category_label": category.get("label", ""),
        "decision_path": result.get("decision_path", ""),
        "history_max_similarity": result.get("history_max_similarity", 0),
        "vector_max_similarity": result.get("vector_max_similarity", 0),
        "ai_generation_risk_score": risk.get("ai_generation_risk_score", 0),
        "risk_reasons": risk.get("risk_reasons", result.get("reasons", [])),
        "platforms": {
            "weibo": _platform_summary(result, "weibo_authority_check"),
            "official_web_news": _platform_summary(result, "official_web_news_check"),
            "xiaohongshu": _platform_summary(result, "xiaohongshu_authority_check"),
            "douyin": _platform_summary(result, "douyin_authority_check"),
        },
    }
