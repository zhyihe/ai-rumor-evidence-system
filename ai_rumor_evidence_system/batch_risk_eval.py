from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_rumor_evidence_system.evidence_service import evaluate_claim  # noqa: E402
from ai_rumor_evidence_system.risk_assessment import assess_rumor_risk  # noqa: E402


DEFAULT_OUTPUT_DIR = ROOT / "ai_rumor_evidence_system" / "output"


def read_input_rows(path: Path, text_column: str) -> list[dict[str, str]]:
    if path.suffix.lower() in {".txt", ".md"}:
        rows = []
        for index, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
            text = line.strip()
            if text:
                rows.append({"row_id": str(index), text_column: text})
        return rows

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [dict(row) for row in reader]


def evaluate_row(row: dict[str, str], text_column: str, title_column: str, limit: int) -> dict[str, Any]:
    text = (row.get(text_column) or "").strip()
    title = (row.get(title_column) or "").strip() if title_column else ""
    result = evaluate_claim(title=title, content=text, limit=limit)
    risk = assess_rumor_risk(result)
    top_match = (result.get("matched_historical_rumors") or [{}])[0]
    return {
        "row_id": row.get("row_id") or row.get("id") or "",
        "input_text": text,
        "title": title,
        "final_rumor_risk": risk["final_rumor_risk"],
        "final_rumor_score": risk["final_rumor_score"],
        "base_rumor_risk": result.get("rumor_risk", ""),
        "base_rumor_score": result.get("rumor_score", ""),
        "decision_path": result.get("decision_path", ""),
        "history_max_similarity": result.get("history_max_similarity", ""),
        "ai_generation_risk_score": risk.get("ai_generation_risk_score", ""),
        "top_history_title": top_match.get("title") or top_match.get("claim_text") or "",
        "top_history_platform": top_match.get("platform", ""),
        "top_history_similarity": top_match.get("similarity", ""),
        "risk_reasons": "；".join(risk.get("risk_reasons") or []),
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "row_id",
        "input_text",
        "title",
        "final_rumor_risk",
        "final_rumor_score",
        "base_rumor_risk",
        "base_rumor_score",
        "decision_path",
        "history_max_similarity",
        "ai_generation_risk_score",
        "top_history_title",
        "top_history_platform",
        "top_history_similarity",
        "risk_reasons",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch evaluate rumor risk with the offline evidence workflow.")
    parser.add_argument("--input", type=Path, required=True, help="CSV/TXT/MD input file.")
    parser.add_argument("--text-column", default="text", help="Text column for CSV input.")
    parser.add_argument("--title-column", default="", help="Optional title column for CSV input.")
    parser.add_argument("--limit", type=int, default=5, help="Historical rumor match limit.")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUTPUT_DIR / "batch_risk_eval.csv")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUTPUT_DIR / "batch_risk_eval.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = read_input_rows(args.input, args.text_column)
    evaluated = [
        evaluate_row(row, text_column=args.text_column, title_column=args.title_column, limit=args.limit)
        for row in rows
        if (row.get(args.text_column) or "").strip()
    ]
    write_csv(args.out_csv, evaluated)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(evaluated, ensure_ascii=False, indent=2), encoding="utf-8-sig")

    counts: dict[str, int] = {}
    for row in evaluated:
        counts[row["final_rumor_risk"]] = counts.get(row["final_rumor_risk"], 0) + 1
    print(
        json.dumps(
            {
                "input_rows": len(rows),
                "evaluated_rows": len(evaluated),
                "risk_counts": counts,
                "out_csv": str(args.out_csv),
                "out_json": str(args.out_json),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
