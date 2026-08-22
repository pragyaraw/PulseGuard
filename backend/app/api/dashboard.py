from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.redis_client import get_rolling_counter
from app.database.session import get_db
from app.models.orm import DetectionResultRow, EvaluationRun, Incident, Merchant, Transaction
from app.schemas.api import DashboardSummaryOut

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
settings = get_settings()


@router.get("/summary", response_model=DashboardSummaryOut)
def dashboard_summary(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    merchant = db.get(Merchant, merchant_id)
    merchant_name = merchant.name if merchant else merchant_id

    transactions_monitored = db.query(func.count(Transaction.id)).filter(Transaction.merchant_id == merchant_id).scalar() or 0
    active_incidents = db.query(func.count(Incident.id)).filter(
        Incident.merchant_id == merchant_id, Incident.status.in_(["NEW", "ACKNOWLEDGED"])
    ).scalar() or 0

    latest_eval = (
        db.query(EvaluationRun)
        .filter(EvaluationRun.merchant_id == merchant_id)
        .order_by(EvaluationRun.created_at.desc())
        .first()
    )
    precision = latest_eval.metrics_json.get("precision") if latest_eval else None
    fpr = latest_eval.metrics_json.get("false_positive_rate") if latest_eval else None

    last_run = db.query(func.max(DetectionResultRow.created_at)).filter(DetectionResultRow.merchant_id == merchant_id).scalar()

    latest_txn_ts = db.query(func.max(Transaction.timestamp)).filter(Transaction.merchant_id == merchant_id).scalar()
    current_window_count = 0
    if latest_txn_ts:
        bucket = latest_txn_ts.replace(
            minute=(latest_txn_ts.minute // settings.window_minutes) * settings.window_minutes, second=0, microsecond=0
        )
        current_window_count = get_rolling_counter(merchant_id, bucket.isoformat())

    return DashboardSummaryOut(
        merchant_id=merchant_id,
        merchant_name=merchant_name,
        transactions_monitored=transactions_monitored,
        active_incidents=active_incidents,
        precision=precision,
        false_positive_rate=fpr,
        last_detection_run_at=last_run,
        current_window_count=current_window_count,
    )
