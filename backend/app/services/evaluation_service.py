from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.evaluation import run_real_label_evaluation, run_synthetic_stress_evaluation
from app.models.orm import EvaluationRun

_CACHE_TTL_SECONDS = 300
_cache: dict[str, tuple[float, dict]] = {}


def kaggle_csv_path() -> str:
    return str(get_settings().resolved_data_dir() / "raw" / "creditcard.csv")


def compute_and_persist_evaluation(db: Session, merchant_id: str, force: bool = False) -> dict:
    """
    Run the synthetic-stress (and, if available, real-label) evaluation and
    persist an EvaluationRun row for it. This is the ONLY place that writes
    EvaluationRun -- both the /api/evaluation router and scripts/seed_demo.py
    call this, specifically so the dashboard's precision/false-positive-rate
    KPIs (which read the latest EvaluationRun row) are populated by seeding
    alone, without requiring a separate call to /api/evaluation first.

    An earlier version had the seed script call run_synthetic_stress_evaluation()
    directly and only print the result -- correct numbers, never saved -- so a
    fresh seed followed immediately by opening the dashboard showed real
    transaction and incident counts but null precision/FPR. Found by
    reproducing a clean deploy end to end rather than assuming.
    """
    cached = _cache.get(merchant_id)
    if not force and cached and (time.time() - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    synthetic = run_synthetic_stress_evaluation()
    real = run_real_label_evaluation(kaggle_csv_path())

    synthetic_json = {**synthetic, "metrics": asdict(synthetic["metrics"])}
    row = EvaluationRun(
        merchant_id=merchant_id,
        track="synthetic_stress",
        metrics_json=synthetic_json["metrics"],
        ablation_json={"rows": synthetic_json["ablation"]},
        cost_json=synthetic_json["cost_of_being_wrong"],
    )
    db.add(row)
    db.commit()

    result = {"synthetic_stress": synthetic_json}
    if real:
        result["real_label"] = {**real, "metrics": asdict(real["metrics"])}
    else:
        result["real_label"] = {
            "available": False,
            "note": "Drop the Kaggle Credit Card Fraud CSV at data/raw/creditcard.csv to enable this track.",
        }

    _cache[merchant_id] = (time.time(), result)
    return result
