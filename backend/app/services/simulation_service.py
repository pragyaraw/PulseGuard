from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.database.redis_client import publish_event
from app.ml.data_generator import GeneratorConfig, inject_fraud_burst, inject_legitimate_spike
from app.services.data_access import latest_transaction_timestamp
from app.services.detection_service import ingest_transactions, run_detection

DEFAULT_LEGIT_DURATION = 120
DEFAULT_LEGIT_MULTIPLIER = 6.0
DEFAULT_FRAUD_DURATION = 20
DEFAULT_FRAUD_MULTIPLIER = 8.0

EMPTY_TXN_DF = pd.DataFrame(columns=["transaction_id", "timestamp", "amount", "event_type"])


def _base_config(start: datetime) -> GeneratorConfig:
    # seed doesn't matter for reproducibility of a one-off live simulation,
    # but does need to vary run to run, otherwise repeated demo clicks would
    # inject identical-looking bursts.
    return GeneratorConfig(start=start, days=1, seed=int(np.random.default_rng().integers(0, 1_000_000)))


def simulate_legitimate_spike(
    db: Session, merchant_id: str, duration_minutes: int | None = None, rate_multiplier: float | None = None,
) -> dict:
    latest = latest_transaction_timestamp(db, merchant_id)
    start = (latest or datetime.now()) + timedelta(minutes=1)
    cfg = _base_config(start)
    df, event = inject_legitimate_spike(
        EMPTY_TXN_DF.copy(), cfg, start,
        duration_minutes=duration_minutes or DEFAULT_LEGIT_DURATION,
        rate_multiplier=rate_multiplier or DEFAULT_LEGIT_MULTIPLIER,
        label="live_demo_flash_sale",
    )
    df["transaction_id"] = [f"sim_{merchant_id}_{start.timestamp():.0f}_{i}" for i in range(len(df))]

    inserted = ingest_transactions(db, merchant_id, df)
    publish_event(merchant_id, "simulation_started", {"event_type": "legit_spike", "count": inserted})
    run_detection(db, merchant_id)

    return {
        "event_type": "legit_spike", "start": event.start, "end": event.end,
        "rate_multiplier": event.rate_multiplier, "transactions_generated": inserted,
    }


def simulate_fraud_burst(
    db: Session, merchant_id: str, duration_minutes: int | None = None, rate_multiplier: float | None = None,
) -> dict:
    latest = latest_transaction_timestamp(db, merchant_id)
    start = (latest or datetime.now()) + timedelta(minutes=1)
    cfg = _base_config(start)
    df, event = inject_fraud_burst(
        EMPTY_TXN_DF.copy(), cfg, start,
        duration_minutes=duration_minutes or DEFAULT_FRAUD_DURATION,
        rate_multiplier=rate_multiplier or DEFAULT_FRAUD_MULTIPLIER,
        label="live_demo_card_testing",
    )
    df["transaction_id"] = [f"sim_{merchant_id}_{start.timestamp():.0f}_{i}" for i in range(len(df))]

    inserted = ingest_transactions(db, merchant_id, df)
    publish_event(merchant_id, "simulation_started", {"event_type": "fraud_burst", "count": inserted})
    run_detection(db, merchant_id)

    return {
        "event_type": "fraud_burst", "start": event.start, "end": event.end,
        "rate_multiplier": event.rate_multiplier, "transactions_generated": inserted,
    }
