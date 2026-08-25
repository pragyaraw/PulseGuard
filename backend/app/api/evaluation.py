from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.services.evaluation_service import compute_and_persist_evaluation

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])
settings = get_settings()


@router.get("")
def get_evaluation(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    return compute_and_persist_evaluation(db, merchant_id)


@router.get("/metrics")
def get_evaluation_metrics(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    full = compute_and_persist_evaluation(db, merchant_id)
    return {
        "synthetic_stress": full["synthetic_stress"]["metrics"],
        "real_label": full["real_label"].get("metrics") if full["real_label"].get("metrics") else full["real_label"],
    }


@router.get("/pr-curve")
def get_pr_curve(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    full = compute_and_persist_evaluation(db, merchant_id)
    return {"synthetic_stress": full["synthetic_stress"]["metrics"]["pr_curve"]}
