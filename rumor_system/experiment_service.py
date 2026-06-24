from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pandas as pd


RESULT_FILES = {
    "fusion_nb": "mcfend_results.csv",
    "text_nb": "quick_text_results.csv",
    "bert_emo": "bert_emo_results.csv",
}


@dataclass(frozen=True)
class ExperimentRow:
    source_file: str
    model: str
    mode: str
    test_data: str
    n: int
    train_n: int
    accuracy_mean: float
    accuracy_std: float
    macro_f1_mean: float
    macro_f1_std: float
    best_val_macro_f1: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def list_result_files(base_dir: Path) -> list[dict[str, Any]]:
    files = []
    for model_name, filename in RESULT_FILES.items():
        path = base_dir / filename
        files.append(
            {
                "model": model_name,
                "filename": filename,
                "exists": path.exists(),
                "size": path.stat().st_size if path.exists() else 0,
            }
        )
    return files


def load_experiment_results(base_dir: Path) -> list[ExperimentRow]:
    rows: list[ExperimentRow] = []
    for default_model, filename in RESULT_FILES.items():
        path = base_dir / filename
        if not path.exists():
            continue
        frame = pd.read_csv(path)
        if "model" not in frame.columns:
            frame["model"] = default_model
        for record in frame.to_dict(orient="records"):
            rows.append(
                ExperimentRow(
                    source_file=filename,
                    model=str(record.get("model") or default_model),
                    mode=str(record.get("mode") or ""),
                    test_data=str(record.get("test_data") or ""),
                    n=int(record.get("n") or 0),
                    train_n=int(record.get("train_n") or 0),
                    accuracy_mean=float(record.get("accuracy_mean") or 0.0),
                    accuracy_std=float(record.get("accuracy_std") or 0.0),
                    macro_f1_mean=float(record.get("macro_f1_mean") or 0.0),
                    macro_f1_std=float(record.get("macro_f1_std") or 0.0),
                    best_val_macro_f1=_optional_float(record.get("best_val_macro_f1")),
                )
            )
    return rows


def summarize_experiments(rows: list[ExperimentRow]) -> dict[str, Any]:
    if not rows:
        return {"best_overall": None, "models": [], "modes": [], "test_data": []}
    best_overall = max(
        (row for row in rows if row.test_data == "overall"),
        key=lambda row: row.macro_f1_mean,
        default=max(rows, key=lambda row: row.macro_f1_mean),
    )
    return {
        "best_overall": best_overall.to_dict(),
        "models": sorted({row.model for row in rows}),
        "modes": sorted({row.mode for row in rows}),
        "test_data": sorted({row.test_data for row in rows}),
    }


def _optional_float(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)
