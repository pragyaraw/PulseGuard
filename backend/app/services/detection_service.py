from __future__ import annotations

import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.redis_client import increment_rolling_counter, publish_event
from app.ml.detector import DualGateDetector, DetectionResult
from app.ml.evaluation import chronological_split
from app.ml.seasonality import SeasonalityBaseline
from app.ml.windowing import to_windows
from app.models.orm import AuditLog, DetectionResultRow, Incident
from app.services import model_registry
from app.services.data_access import transactions_df

logger = logging.getLogger(__name__)
settings = get_settings()


def get_or_fit_model(db: Session, merchant_id: str, force_refit: bool = False) -> SeasonalityBaseline:
    if not force_refit:
        cached = model_registry.load_model(merchant_id)
        if cached is not None:
            return cached

    df = transactions_df(db, merchant_id)
    if len(df) < 200:
        raise ValueError(f"Not enough transaction history for {merchant_id} to fit a baseline yet ({len(df)} rows)")

    split = chronological_split(df, train_frac=0.6, val_frac=0.2)
    train_windows = to_windows(split.train, window_minutes=settings.window_minutes)
    model = SeasonalityBaseline()
    model.fit(train_windows)
    model_registry.save_model(merchant_id, model)
    return model


def _persist_result(db: Session, merchant_id: str, r: DetectionResult) -> DetectionResultRow:
    row = DetectionResultRow(
        merchant_id=merchant_id,
        window_start=r.window_start.to_pydatetime() if hasattr(r.window_start, "to_pydatetime") else r.window_start,
        window_end=r.window_end.to_pydatetime() if hasattr(r.window_end, "to_pydatetime") else r.window_end,
        expected_count=r.expected_count,
        observed_count=r.observed_count,
        count_ratio=r.count_ratio,
        tail_probability=r.tail_probability,
        ks_statistic=r.ks_statistic,
        ks_p_value=r.ks_p_value,
        baseline_median=r.baseline_median,
        current_median=r.current_median,
        count_anomaly=r.count_anomaly,
        value_shift=r.value_shift,
        is_fraud_spike=r.is_fraud_spike,
        risk_score=r.risk_score,
        severity=r.severity,
        model_family=r.model_family,
    )
    db.add(row)
    db.flush()
    return row


def run_detection(db: Session, merchant_id: str) -> dict:
    model = get_or_fit_model(db, merchant_id)
    df = transactions_df(db, merchant_id)
    windows = to_windows(df, window_minutes=settings.window_minutes)

    last_scored = db.query(func.max(DetectionResultRow.window_start)).filter(
        DetectionResultRow.merchant_id == merchant_id
    ).scalar()
    if last_scored is not None:
        windows = windows[windows["window_start"] > last_scored]

    if len(windows) == 0:
        return {"windows_scored": 0, "new_incidents": 0, "merchant_id": merchant_id}

    detector = DualGateDetector(model)
    results = detector.score_all(windows, df)

    new_incidents = 0
    for r in results:
        row = _persist_result(db, merchant_id, r)
        if r.is_fraud_spike:
            incident = Incident(
                merchant_id=merchant_id,
                detection_result_id=row.id,
                window_start=row.window_start,
                window_end=row.window_end,
                risk_score=r.risk_score,
                severity=r.severity,
                observed_count=r.observed_count,
                expected_count=r.expected_count,
                count_ratio=r.count_ratio,
                tail_probability=r.tail_probability,
                ks_statistic=r.ks_statistic,
                baseline_median=r.baseline_median,
                current_median=r.current_median,
                status="NEW",
            )
            db.add(incident)
            db.flush()
            db.add(AuditLog(incident_id=incident.id, action="Alert created"))
            new_incidents += 1
            publish_event(merchant_id, "incident_created", {
                "id": incident.id, "severity": incident.severity, "risk_score": incident.risk_score,
                "window_start": str(incident.window_start),
            })

    db.commit()
    publish_event(merchant_id, "detection_run_complete", {
        "windows_scored": len(results), "new_incidents": new_incidents,
    })
    logger.info("detection run for %s: %d windows scored, %d new incidents", merchant_id, len(results), new_incidents)
    return {"windows_scored": len(results), "new_incidents": new_incidents, "merchant_id": merchant_id}


def ingest_transactions(db: Session, merchant_id: str, df) -> int:
    """Insert transactions and bump the live Redis rolling counter for each window bucket touched."""
    from app.services.data_access import bulk_insert_transactions
    import pandas as pd

    inserted = bulk_insert_transactions(db, merchant_id, df)
    if inserted:
        freq = f"{settings.window_minutes}min"
        buckets = pd.to_datetime(df["timestamp"]).dt.floor(freq)
        for bucket, count in buckets.value_counts().items():
            increment_rolling_counter(merchant_id, bucket.isoformat(), by=int(count))
    return inserted
