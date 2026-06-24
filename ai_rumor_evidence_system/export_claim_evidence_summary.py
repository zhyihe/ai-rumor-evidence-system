from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


DEFAULT_REPORT = Path(__file__).resolve().parent / "output" / "last_claim_report.json"
DEFAULT_OUT = Path(__file__).resolve().parent / "output" / "claim_evidence_summary.csv"


def add_row(rows: list[dict[str, Any]], **kwargs: Any) -> None:
    rows.append(
        {
            "claim": kwargs.get("claim", ""),
            "source_layer": kwargs.get("source_layer", ""),
            "platform": kwargs.get("platform", ""),
            "source_name": kwargs.get("source_name", ""),
            "stance": kwargs.get("stance", ""),
            "credibility": kwargs.get("credibility", ""),
            "similarity": kwargs.get("similarity", ""),
            "authority_score": kwargs.get("authority_score", ""),
            "url": kwargs.get("url", ""),
            "summary": kwargs.get("summary", ""),
            "status": kwargs.get("status", ""),
        }
    )


def summarize_report(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    claim = report.get("query", "")
    risk = report.get("risk_assessment") or {}

    add_row(
        rows,
        claim=claim,
        source_layer="final_risk",
        platform="system",
        source_name="risk_assessment",
        stance=risk.get("final_rumor_risk", report.get("rumor_risk", "")),
        credibility="derived",
        authority_score=risk.get("final_rumor_score", report.get("rumor_score", "")),
        summary="；".join(risk.get("risk_reasons") or report.get("reasons") or []),
        status=report.get("decision_path", ""),
    )

    for item in report.get("matched_historical_rumors") or []:
        add_row(
            rows,
            claim=claim,
            source_layer="historical_rumor",
            platform=item.get("platform", ""),
            source_name=item.get("source_dataset", ""),
            stance="historical_rumor_match",
            credibility="high" if float(item.get("similarity") or 0) >= 0.35 else "medium",
            similarity=item.get("similarity", ""),
            url=item.get("url", ""),
            summary=item.get("title") or item.get("claim_text") or item.get("snippet", ""),
            status=item.get("source_type", ""),
        )

    for item in report.get("matched_vector_rumors") or []:
        add_row(
            rows,
            claim=claim,
            source_layer="historical_vector_rumor",
            platform=item.get("platform", ""),
            source_name=item.get("source_dataset", ""),
            stance="historical_vector_match",
            credibility="high" if float(item.get("vector_similarity") or 0) >= 0.35 else "medium",
            similarity=item.get("vector_similarity", ""),
            url=item.get("url", ""),
            summary=item.get("title") or item.get("claim_text") or "",
            status=item.get("retrieval_method", ""),
        )

    platform_keys = [
        ("weibo_authority_check", "weibo"),
        ("official_web_news_check", "official_web_news"),
        ("xiaohongshu_authority_check", "xiaohongshu"),
        ("douyin_authority_check", "douyin"),
    ]
    for key, platform in platform_keys:
        check = report.get(key) or {}
        if not check:
            continue
        summary = check.get("summary") or {}
        add_row(
            rows,
            claim=claim,
            source_layer="platform_summary",
            platform=platform,
            source_name=platform,
            stance=summary.get("best_stance", ""),
            credibility="platform_status",
            authority_score=summary.get("best_authority_score", ""),
            summary=summary.get("message", ""),
            status=(check.get("query_statuses") or [{}])[0].get("status", ""),
        )
        for item in check.get("results") or []:
            add_row(
                rows,
                claim=claim,
                source_layer="platform_result",
                platform=platform,
                source_name=item.get("author", "") or item.get("title", "") or item.get("domain", ""),
                stance=item.get("stance", ""),
                credibility="official_like" if float(item.get("official_likelihood") or 0) >= 0.6 else "ordinary",
                similarity=item.get("similarity", ""),
                authority_score=item.get("authority_score", ""),
                url=item.get("url", ""),
                summary=item.get("title") or item.get("snippet") or item.get("content", "")[:180],
                status=f"subject_match={item.get('subject_match', '')},event_match={item.get('event_match', '')}",
            )
        for item in check.get("failures") or []:
            add_row(
                rows,
                claim=claim,
                source_layer="platform_failure",
                platform=platform,
                source_name=platform,
                stance="unknown",
                credibility="unavailable",
                summary=item.get("body_head", "")[:180],
                status=item.get("reason", ""),
                url=item.get("debug_screenshot", ""),
            )
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "claim",
        "source_layer",
        "platform",
        "source_name",
        "stance",
        "credibility",
        "similarity",
        "authority_score",
        "url",
        "summary",
        "status",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a flat evidence summary from last_claim_report.json.")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8-sig"))
    rows = summarize_report(report)
    write_csv(args.out, rows)
    print(json.dumps({"rows": len(rows), "out": str(args.out)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
