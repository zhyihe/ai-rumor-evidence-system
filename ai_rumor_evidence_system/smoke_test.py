from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable


def run(cmd: list[str]) -> None:
    print("RUN", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> None:
    modules = [
        "ai_rumor_evidence_system/evidence_service.py",
        "ai_rumor_evidence_system/risk_assessment.py",
        "ai_rumor_evidence_system/subject_registry.py",
        "ai_rumor_evidence_system/historical_vector_retrieval.py",
        "ai_rumor_evidence_system/official_web_news_search.py",
        "ai_rumor_evidence_system/weibo_authority_search.py",
        "ai_rumor_evidence_system/xiaohongshu_authority_search.py",
        "ai_rumor_evidence_system/douyin_authority_search.py",
        "ai_rumor_evidence_system/run_offline_flow.py",
        "ai_rumor_evidence_system/batch_risk_eval.py",
        "ai_rumor_evidence_system/export_claim_evidence_summary.py",
        "ai_rumor_evidence_system/evaluate_standard_tests.py",
    ]
    run([PYTHON, "-m", "py_compile", *modules])

    run(
        [
            PYTHON,
            "ai_rumor_evidence_system/run_offline_flow.py",
            "--text",
            "某AI公司推出了可以完全替代医生的系统，已经在全国医院强制使用。",
            "--limit",
            "3",
        ]
    )
    report_path = ROOT / "ai_rumor_evidence_system" / "output" / "last_claim_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8-sig"))
    assert "risk_assessment" in report, "missing risk_assessment"
    assert report["risk_assessment"]["final_rumor_risk"], "missing final risk"

    run(
        [
            PYTHON,
            "ai_rumor_evidence_system/batch_risk_eval.py",
            "--input",
            "ai_rumor_evidence_system/sample_claims.txt",
            "--limit",
            "3",
        ]
    )
    batch_csv = ROOT / "ai_rumor_evidence_system" / "output" / "batch_risk_eval.csv"
    assert batch_csv.exists() and batch_csv.stat().st_size > 100, "batch output missing"
    evidence_csv = ROOT / "ai_rumor_evidence_system" / "output" / "claim_evidence_summary.csv"
    assert evidence_csv.exists() and evidence_csv.stat().st_size > 100, "evidence summary missing"
    print("SMOKE_TEST_OK")


if __name__ == "__main__":
    main()
