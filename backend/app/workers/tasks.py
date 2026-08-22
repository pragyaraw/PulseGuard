from __future__ import annotations

from app.database import session as db_session
from app.services import detection_service, simulation_service
from app.workers.celery_app import celery_app

# Reference the session module (not `from ... import SessionLocal`) so tests
# can monkeypatch app.database.session.SessionLocal and have it actually take
# effect here. Celery tasks are their own entry point -- they don't go
# through FastAPI's dependency injection -- so this is the one place in the
# codebase that needs a live look-up instead of a plain import.


@celery_app.task(name="run_detection_task")
def run_detection_task(merchant_id: str) -> dict:
    db = db_session.SessionLocal()
    try:
        return detection_service.run_detection(db, merchant_id)
    finally:
        db.close()


@celery_app.task(name="simulate_legit_spike_task")
def simulate_legit_spike_task(merchant_id: str, duration_minutes: int | None = None, rate_multiplier: float | None = None) -> dict:
    db = db_session.SessionLocal()
    try:
        result = simulation_service.simulate_legitimate_spike(db, merchant_id, duration_minutes, rate_multiplier)
        return {**result, "start": str(result["start"]), "end": str(result["end"])}
    finally:
        db.close()


@celery_app.task(name="simulate_fraud_burst_task")
def simulate_fraud_burst_task(merchant_id: str, duration_minutes: int | None = None, rate_multiplier: float | None = None) -> dict:
    db = db_session.SessionLocal()
    try:
        result = simulation_service.simulate_fraud_burst(db, merchant_id, duration_minutes, rate_multiplier)
        return {**result, "start": str(result["start"]), "end": str(result["end"])}
    finally:
        db.close()
