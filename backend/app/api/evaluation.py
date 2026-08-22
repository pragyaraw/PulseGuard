from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.ml.evaluation import run_real_label_evaluation, run_synthetic_stress_evaluation
from app.models.orm import EvaluationRun

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])
settings = get_settings()

KAGGLE_CSV_PATH = Path(__file__).resolve().parents[3] / "data" / "raw" / "creditcard.csv"

_CACHE_TTL_SECONDS = 300
_cache: dict[str, tuple[float, dict]] = {}


def _run_and_cache(db: Session, merchant_id: str, force: bool = False) -> dict:
    cached = _cache.get(merchant_id)
    if not force and cached and (time.time() - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    synthetic = run_synthetic_stress_evaluation()
    real = run_real_label_evaluation(str(KAGGLE_CSV_PATH))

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


@router.get("")
def get_evaluation(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    return _run_and_cache(db, merchant_id)


@router.get("/metrics")
def get_evaluation_metrics(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    full = _run_and_cache(db, merchant_id)
    return {
        "synthetic_stress": full["synthetic_stress"]["metrics"],
        "real_label": full["real_label"].get("metrics") if full["real_label"].get("metrics") else full["real_label"],
    }


@router.get("/pr-curve")
def get_pr_curve(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    full = _run_and_cache(db, merchant_id)
    return {"synthetic_stress": full["synthetic_stress"]["metrics"]["pr_curve"]}
