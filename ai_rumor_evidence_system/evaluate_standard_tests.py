from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_rumor_evidence_system.evidence_service import evaluate_claim
from ai_rumor_evidence_system.risk_assessment import assess_rumor_risk


DEFAULT_INPUT = ROOT / "ai_rumor_evidence_system" / "standard_test_claims.csv"
DEFAULT_OUT = ROOT / "ai_rumor_evidence_system" / "output" / "standard_test_eval.csv"


def coarse_label(risk: str) -> str:
    if "高" in risk:
        return "high"
    if "中" in risk:
        return "medium"
    return "low"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate standard claim cases with the offline workflow.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()

    rows: list[dict[str, str]] = []
    with args.input.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            result = evaluate_claim(content=row["input_text"], limit=args.limit)
            risk = assess_rumor_risk(result)
            predicted = coarse_label(risk["final_rumor_risk"])
            claim_category = risk.get("claim_category") or {}
            rows.append(
                {
                    **row,
                    "predicted_category": claim_category.get("category", ""),
                    "predicted_category_label": claim_category.get("label", ""),
                    "category_confidence": claim_category.get("confidence", ""),
                    "predicted_risk": predicted,
                    "predicted_risk_text": risk["final_rumor_risk"],
                    "final_rumor_score": risk["final_rumor_score"],
                    "history_max_similarity": result.get("history_max_similarity", ""),
                    "vector_max_similarity": result.get("vector_max_similarity", ""),
                    "decision_path": result.get("decision_path", ""),
                    "match_expected": str(predicted == row.get("expected_risk", "")).lower(),
                    "risk_reasons": "；".join(risk.get("risk_reasons") or []),
                }
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else []
    with args.out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    total = len(rows)
    matched = sum(1 for row in rows if row["match_expected"] == "true")
    print(
        json.dumps(
            {
                "total": total,
                "matched_expected": matched,
                "rough_accuracy": round(matched / total, 4) if total else 0,
                "out": str(args.out),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
