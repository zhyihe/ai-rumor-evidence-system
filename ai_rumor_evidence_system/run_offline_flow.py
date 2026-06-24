from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_rumor_evidence_system.evidence_service import evaluate_claim
from ai_rumor_evidence_system.douyin_authority_search import run_douyin_search
from ai_rumor_evidence_system.official_web_news_search import run_official_web_news_search
from ai_rumor_evidence_system.weibo_authority_search import run_weibo_search
from ai_rumor_evidence_system.xiaohongshu_authority_search import run_xhs_search
from ai_rumor_evidence_system.risk_assessment import assess_rumor_risk
from ai_rumor_evidence_system.export_claim_evidence_summary import summarize_report, write_csv as write_evidence_summary_csv
from ai_rumor_evidence_system.workflow import EvidenceWorkflowOptions, run_evidence_workflow


OUT_DIR = Path(__file__).resolve().parent / "output"


def write_markdown_report(result: dict, path: Path) -> None:
    risk = result.get("risk_assessment") or {}
    risk_lines = []
    if risk:
        category = risk.get("claim_category") or {}
        risk_lines.extend(
            [
                f"- 综合谣言风险：{risk.get('final_rumor_risk', '')}（{risk.get('final_rumor_score', '')}）",
                f"- 事件类别：{category.get('label', '')}（{category.get('category', '')}）",
                f"- AI/模板化生成风险：{risk.get('ai_generation_risk_score', '')}",
                f"- 规则：{risk.get('decision_rule', '')}",
                "",
                "- 证据信号：",
            ]
        )
        for item in risk.get("evidence_signals") or []:
            risk_lines.append(f"  - {item.get('signal', '')}：权重 {item.get('weight', '')}，值 {item.get('value', '')}")
        risk_lines.append("")
        risk_lines.append("- 风险原因：")
        for reason in risk.get("risk_reasons") or []:
            risk_lines.append(f"  - {reason}")
        platform_status = risk.get("platform_status") or {}
        if platform_status:
            risk_lines.append("")
            risk_lines.append("- 平台状态：")
            for platform, info in platform_status.items():
                risk_lines.append(
                    f"  - {platform}: {info.get('best_stance', '')}, status={info.get('status', '')}, results={info.get('result_count', '')}"
                )

    history_lines = []
    for index, item in enumerate(result.get("matched_historical_rumors", []), start=1):
        history_lines.append(
            "\n".join(
                [
                    f"{index}. {item.get('title') or item.get('claim_text') or '未命名证据'}",
                    f"   - 平台：{item.get('platform', '')}",
                    f"   - 来源数据：{item.get('source_dataset', '')}",
                    f"   - 来源类型：{item.get('source_type', '')}",
                    f"   - 相似度：{item.get('similarity', '')}",
                    f"   - 链接：{item.get('url', '')}",
                ]
            )
        )

    vector_lines = []
    for index, item in enumerate(result.get("matched_vector_rumors", []), start=1):
        vector_lines.append(
            "\n".join(
                [
                    f"{index}. {item.get('title') or item.get('claim_text') or '未知向量样本'}",
                    f"   - 平台：{item.get('platform', '')}",
                    f"   - 来源数据：{item.get('source_dataset', '')}",
                    f"   - 向量相似度：{item.get('vector_similarity', '')}",
                    f"   - 链接：{item.get('url', '')}",
                ]
            )
        )

    registry_lines = []
    for index, item in enumerate(result.get("core_facts", {}).get("authority_subject_matches") or [], start=1):
        registry_lines.extend(
            [
                f"{index}. {item.get('subject_name', '')}（{item.get('subject_type', '')}，可信等级 {item.get('trust_level', '')}）",
                f"   - 命中词：{item.get('matched_term', '')}",
                f"   - 官方微博/账号：{', '.join(item.get('official_weibo') or [])}",
                f"   - 官网：{item.get('official_website', '')}",
                f"   - 主管/权威来源：{', '.join(item.get('primary_authorities') or [])}",
            ]
        )

    plan_lines = []
    for plan in result.get("authority_check_plan", []):
        plan_lines.append(f"- 主体类型：{plan.get('subject_type', '')}")
        plan_lines.append(f"- 推荐来源：{', '.join(plan.get('recommended_sources') or [])}")
        if plan.get("official_web_sources"):
            plan_lines.append(f"- 非微博官方渠道：{', '.join(plan.get('official_web_sources') or [])}")
        plan_lines.append("- 推荐查询：")
        for query in plan.get("recommended_queries") or []:
            plan_lines.append(f"  - {query}")
        if plan.get("recommended_web_queries"):
            plan_lines.append("- 官网/网页检索建议：")
            for query in plan.get("recommended_web_queries") or []:
                plan_lines.append(f"  - {query}")
        plan_lines.append(f"- 规则：{plan.get('rule', '')}")

    weibo_lines = []
    weibo_check = result.get("weibo_authority_check") or {}
    if weibo_check:
        summary = weibo_check.get("summary") or {}
        weibo_lines.extend(
            [
                f"- 结论：{summary.get('best_stance', '')}",
                f"- 最高权威分：{summary.get('best_authority_score', '')}",
                f"- 官方反驳数：{summary.get('official_refute_count', '')}",
                f"- 官方支持数：{summary.get('official_support_count', '')}",
                f"- 说明：{summary.get('message', '')}",
                "",
            ]
        )
        for index, item in enumerate((weibo_check.get("results") or [])[:8], start=1):
            weibo_lines.extend(
                [
                    f"{index}. {item.get('author') or '未知账号'}",
                    f"   - 查询词：{item.get('search_query', '')}",
                    f"   - 立场：{item.get('stance', '')}",
                    f"   - 相似度：{item.get('similarity', '')}",
                    f"   - 官方可能性：{item.get('official_likelihood', '')}",
                    f"   - 权威分：{item.get('authority_score', '')}",
                    f"   - 链接：{item.get('url', '')}",
                    f"   - 内容：{item.get('content', '')[:160]}",
                ]
            )

    official_web_lines = []
    official_web_check = result.get("official_web_news_check") or {}
    if official_web_check:
        summary = official_web_check.get("summary") or {}
        official_web_lines.extend(
            [
                f"- 结论：{summary.get('best_stance', '')}",
                f"- 最高权威分：{summary.get('best_authority_score', '')}",
                f"- 官方反驳数：{summary.get('official_refute_count', '')}",
                f"- 官方支持数：{summary.get('official_support_count', '')}",
                f"- 说明：{summary.get('message', '')}",
                "",
            ]
        )
        for index, item in enumerate((official_web_check.get("results") or [])[:8], start=1):
            official_web_lines.extend(
                [
                    f"{index}. {item.get('title') or '未知标题'}",
                    f"   - 查询词：{item.get('search_query', '')}",
                    f"   - 搜索类型：{item.get('search_type', '')}",
                    f"   - 域名：{item.get('domain', '')}",
                    f"   - 来源类型：{item.get('source_kind', '')}",
                    f"   - 立场：{item.get('stance', '')}",
                    f"   - 相似度：{item.get('similarity', '')}",
                    f"   - 官方可能性：{item.get('official_likelihood', '')}",
                    f"   - 权威分：{item.get('authority_score', '')}",
                    f"   - 链接：{item.get('url', '')}",
                    f"   - 摘要：{item.get('snippet', '')[:160]}",
                ]
            )

    xhs_lines = []
    xhs_check = result.get("xiaohongshu_authority_check") or {}
    if xhs_check:
        summary = xhs_check.get("summary") or {}
        xhs_lines.extend(
            [
                f"- 结论：{summary.get('best_stance', '')}",
                f"- 最高权威分：{summary.get('best_authority_score', '')}",
                f"- 说明：{summary.get('message', '')}",
                "",
            ]
        )
        failures = xhs_check.get("failures") or []
        if failures:
            xhs_lines.append("- 失败/限制记录：")
            for item in failures[:5]:
                xhs_lines.append(f"  - 查询词：{item.get('query', '')}；原因：{item.get('reason', '')}")
                if item.get("debug_screenshot"):
                    xhs_lines.append(f"    - 截图：{item.get('debug_screenshot')}")
        for index, item in enumerate((xhs_check.get("results") or [])[:8], start=1):
            xhs_lines.extend(
                [
                    f"{index}. {item.get('author') or '未知账号'}",
                    f"   - 查询词：{item.get('search_query', '')}",
                    f"   - 标题：{item.get('title', '')}",
                    f"   - 立场：{item.get('stance', '')}",
                    f"   - 相似度：{item.get('similarity', '')}",
                    f"   - 主体匹配：{item.get('subject_match', '')}",
                    f"   - 权威分：{item.get('authority_score', '')}",
                    f"   - 链接：{item.get('url', '')}",
                ]
            )

    douyin_lines = []
    douyin_check = result.get("douyin_authority_check") or {}
    if douyin_check:
        summary = douyin_check.get("summary") or {}
        douyin_lines.extend(
            [
                f"- 结论：{summary.get('best_stance', '')}",
                f"- 最高权威分：{summary.get('best_authority_score', '')}",
                f"- 说明：{summary.get('message', '')}",
                "",
            ]
        )
        failures = douyin_check.get("failures") or []
        if failures:
            douyin_lines.append("- 失败/限制记录：")
            for item in failures[:5]:
                douyin_lines.append(f"  - 查询词：{item.get('query', '')}；原因：{item.get('reason', '')}")
                if item.get("debug_screenshot"):
                    douyin_lines.append(f"    - 截图：{item.get('debug_screenshot')}")
        for index, item in enumerate((douyin_check.get("results") or [])[:8], start=1):
            douyin_lines.extend(
                [
                    f"{index}. {item.get('author') or '未知账号'}",
                    f"   - 查询词：{item.get('search_query', '')}",
                    f"   - 标题：{item.get('title', '')}",
                    f"   - 立场：{item.get('stance', '')}",
                    f"   - 相似度：{item.get('similarity', '')}",
                    f"   - 主体匹配：{item.get('subject_match', '')}",
                    f"   - 权威分：{item.get('authority_score', '')}",
                    f"   - 链接：{item.get('url', '')}",
                ]
            )

    lines = [
        "# 谣言离线核验报告",
        "",
        "## 输入文本",
        "",
        result["query"],
        "",
        "## 判断结果",
        "",
        f"- 谣言风险：{result['rumor_risk']}（{result['rumor_score']}）",
        f"- 综合风险：{risk.get('final_rumor_risk', result['rumor_risk'])}（{risk.get('final_rumor_score', result['rumor_score'])}）",
        f"- 判断路径：{result['decision_path']}",
        f"- 历史谣言最大相似度：{result['history_max_similarity']}",
        "",
        "## 综合风险评估",
        "",
        *(risk_lines or ["未生成综合风险评估。"]),
        "",
        "## 核心事实抽取",
        "",
        f"- 主体：{', '.join(result['core_facts'].get('subjects') or []) or '未抽取到'}",
        f"- 时间：{', '.join(result['core_facts'].get('times') or []) or '未抽取到'}",
        f"- 地点/机构：{', '.join(result['core_facts'].get('locations') or []) or '未抽取到'}",
        f"- 事实句：{'；'.join(result['core_facts'].get('claim_sentences') or []) or '未抽取到'}",
        "",
        "## 官方主体识别",
        "",
        *(registry_lines or ["未命中官方主体表。"]),
        "",
        "## 判断依据",
        "",
        *[f"- {reason}" for reason in result.get("reasons", [])],
        "",
        "## 历史谣言样本匹配",
        "",
        *(history_lines or ["未匹配到相似历史谣言。"]),
        "",
        "## 历史谣言向量检索匹配",
        "",
        *(vector_lines or ["未命中历史谣言向量索引；如果尚未构建索引，请先运行 historical_vector_retrieval.py --build。"]),
        "",
        "## 微博/官方核验计划",
        "",
        *(plan_lines or ["已命中历史谣言样本，当前无需进入第二步。"]),
        "",
        "## 微博实际检索结果",
        "",
        *(weibo_lines or ["未执行微博实际检索。"]),
        "",
        "## 官方网页/新闻实际检索结果",
        "",
        *(official_web_lines or ["未执行官方网页/新闻实际检索。"]),
        "",
        "## 小红书实际检索结果",
        "",
        *(xhs_lines or ["未执行小红书实际检索。"]),
        "",
        "## 抖音实际检索结果",
        "",
        *(douyin_lines or ["未执行抖音实际检索。"]),
        "",
        "## 方法说明",
        "",
        result.get("method", ""),
    ]
    path.write_text("\n".join(lines), encoding="utf-8-sig")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the offline AI rumor evidence workflow.")
    parser.add_argument("--text", required=True, help="用户输入文本")
    parser.add_argument("--title", default="", help="可选标题")
    parser.add_argument("--limit", type=int, default=8, help="返回相似证据数量")
    parser.add_argument("--all-platform-check", action="store_true", help="依次执行微博、小红书、抖音平台检索测试")
    parser.add_argument("--all-evidence-check", action="store_true", help="执行微博、官方网页/新闻、小红书、抖音证据检查")
    parser.add_argument("--official-web-check", action="store_true", help="执行官方网页/新闻实际检索")
    parser.add_argument("--max-official-web-queries", type=int, default=6)
    parser.add_argument("--max-official-web-results-per-query", type=int, default=8)
    parser.add_argument("--official-web-search-types", default="web,news", help="逗号分隔：web,news")
    parser.add_argument("--official-web-timeout", type=int, default=12)
    parser.add_argument("--official-web-delay", type=float, default=0.8)
    parser.add_argument("--weibo-check", action="store_true", help="执行微博官方来源实际检索")
    parser.add_argument("--headed", action="store_true", help="微博检索时显示浏览器，便于登录/调试")
    parser.add_argument("--max-weibo-queries", type=int, default=6)
    parser.add_argument("--max-weibo-results-per-query", type=int, default=8)
    parser.add_argument("--save-weibo-debug", action="store_true", help="微博检索异常或空结果时保存截图和 HTML")
    parser.add_argument("--load-weibo-media", action="store_true", help="微博检索时不拦截图片/视频/字体资源")
    parser.add_argument("--weibo-timeout-ms", type=int, default=25_000)
    parser.add_argument("--xhs-check", action="store_true", help="执行小红书平台实际检索测试")
    parser.add_argument("--max-xhs-queries", type=int, default=3)
    parser.add_argument("--max-xhs-results-per-query", type=int, default=5)
    parser.add_argument("--save-xhs-debug", action="store_true", help="小红书检索异常或空结果时保存截图和 HTML")
    parser.add_argument("--load-xhs-media", action="store_true", help="小红书检索时不拦截图片/视频/字体资源")
    parser.add_argument("--xhs-timeout-ms", type=int, default=30_000)
    parser.add_argument("--douyin-check", action="store_true", help="执行抖音平台实际检索测试")
    parser.add_argument("--max-douyin-queries", type=int, default=3)
    parser.add_argument("--max-douyin-results-per-query", type=int, default=5)
    parser.add_argument("--save-douyin-debug", action="store_true", help="抖音检索异常或空结果时保存截图和 HTML")
    parser.add_argument("--load-douyin-media", action="store_true", help="抖音检索时不拦截图片/视频/字体资源")
    parser.add_argument("--douyin-timeout-ms", type=int, default=35_000)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = run_evidence_workflow(
        title=args.title,
        text=args.text,
        options=EvidenceWorkflowOptions(
            limit=args.limit,
            weibo_check=args.weibo_check,
            official_web_check=args.official_web_check,
            xhs_check=args.xhs_check,
            douyin_check=args.douyin_check,
            all_platform_check=args.all_platform_check,
            all_evidence_check=args.all_evidence_check,
            headed=args.headed,
            max_weibo_queries=args.max_weibo_queries,
            max_weibo_results_per_query=args.max_weibo_results_per_query,
            max_official_web_queries=args.max_official_web_queries,
            max_official_web_results_per_query=args.max_official_web_results_per_query,
            official_web_search_types=[item.strip() for item in args.official_web_search_types.split(",") if item.strip()],
            official_web_timeout=args.official_web_timeout,
            official_web_delay=args.official_web_delay,
            max_xhs_queries=args.max_xhs_queries,
            max_xhs_results_per_query=args.max_xhs_results_per_query,
            max_douyin_queries=args.max_douyin_queries,
            max_douyin_results_per_query=args.max_douyin_results_per_query,
            save_weibo_debug=args.save_weibo_debug,
            save_xhs_debug=args.save_xhs_debug,
            save_douyin_debug=args.save_douyin_debug,
            load_weibo_media=args.load_weibo_media,
            load_xhs_media=args.load_xhs_media,
            load_douyin_media=args.load_douyin_media,
            weibo_timeout_ms=args.weibo_timeout_ms,
            xhs_timeout_ms=args.xhs_timeout_ms,
            douyin_timeout_ms=args.douyin_timeout_ms,
            write_outputs=False,
        ),
    )
    json_path = OUT_DIR / "last_claim_report.json"
    md_path = OUT_DIR / "last_claim_report.md"
    evidence_summary_path = OUT_DIR / "claim_evidence_summary.csv"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    write_markdown_report(result, md_path)
    write_evidence_summary_csv(evidence_summary_path, summarize_report(result))

    print(
        json.dumps(
            {
                "rumor_risk": result["rumor_risk"],
                "rumor_score": result["rumor_score"],
                "final_rumor_risk": result["risk_assessment"]["final_rumor_risk"],
                "final_rumor_score": result["risk_assessment"]["final_rumor_score"],
                "claim_category": result["risk_assessment"].get("claim_category", {}).get("label", ""),
                "decision_path": result["decision_path"],
                "history_max_similarity": result["history_max_similarity"],
                "json_report": str(json_path),
                "markdown_report": str(md_path),
                "evidence_summary": str(evidence_summary_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
