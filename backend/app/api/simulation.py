from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.ml.data_generator import GeneratorConfig, generate_baseline_stream
from app.schemas.api import SimulationRequestIn, SimulationResponseOut
from app.services.data_access import latest_transaction_timestamp
from app.services.detection_service import ingest_transactions, run_detection
from app.workers.tasks import simulate_fraud_burst_task, simulate_legit_spike_task

router = APIRouter(prefix="/api/simulation", tags=["simulation"])
settings = get_settings()


@router.post("/start")
def start_ambient_traffic(merchant_id: str = Query(default=settings.default_merchant_id), db: Session = Depends(get_db)):
    """Advance the demo clock forward by one hour of ordinary baseline
    traffic, continuing from the merchant's latest transaction. Meant to be
    called periodically by the frontend (e.g. every few seconds) to keep the
    live feed moving without a persistent scheduler process."""
    latest = latest_transaction_timestamp(db, merchant_id) or datetime.now()
    start = latest + timedelta(minutes=1)
    cfg = GeneratorConfig(start=start, days=1 / 24, seed=int(start.timestamp()) % 1_000_000)
    df = generate_baseline_stream(cfg)
    df["transaction_id"] = [f"amb_{merchant_id}_{start.timestamp():.0f}_{i}" for i in range(len(df))]
    inserted = ingest_transactions(db, merchant_id, df)
    run_detection(db, merchant_id)
    return {"transactions_generated": inserted, "advanced_to": start + timedelta(hours=1)}


@router.post("/legitimate-spike", response_model=SimulationResponseOut)
def trigger_legitimate_spike(body: SimulationRequestIn, merchant_id: str = Query(default=settings.default_merchant_id)):
    result = simulate_legit_spike_task.delay(merchant_id, body.duration_minutes, body.rate_multiplier).get(timeout=120)
    return result


@router.post("/fraud-spike", response_model=SimulationResponseOut)
def trigger_fraud_spike(body: SimulationRequestIn, merchant_id: str = Query(default=settings.default_merchant_id)):
    result = simulate_fraud_burst_task.delay(merchant_id, body.duration_minutes, body.rate_multiplier).get(timeout=120)
    return result
