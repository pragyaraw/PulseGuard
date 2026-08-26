#!/usr/bin/env python
"""
Seed the demo: generate ~21 days of transaction history (with a handful of
legitimate demand spikes and fraud bursts scattered through it), ingest it,
run detection, and run the evaluation harness once so the dashboard and
/evaluation page have real numbers the moment the app starts.

Usage:
    python scripts/seed_demo.py
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

# Finds the directory that actually contains the `app` package, checking
# both plausible layouts rather than assuming one: local dev has
# <project_root>/scripts/seed_demo.py needing <project_root>/backend, while
# the Docker container mounts this file at /app/scripts/seed_demo.py, where
# the `app` package sits directly at /app (one level shallower -- backend/'s
# own contents become the container's /app, not a subdirectory of it). A
# fixed parents[N] hop breaks the moment it's run in the layout it wasn't
# written for, which is exactly what happened here once scripts/ started
# being mounted into the container instead of living only on the host.
_here = Path(__file__).resolve().parent
for _candidate in (_here.parent / "backend", _here.parent):
    if (_candidate / "app" / "__init__.py").exists():
        sys.path.insert(0, str(_candidate))
        break
else:
    raise RuntimeError(
        f"Could not find the 'app' package from {_here} in either "
        f"{_here.parent / 'backend'} or {_here.parent} -- layout assumption broken."
    )

from app.config import get_settings
from app.database.session import Base, SessionLocal, engine
from app.ml.data_generator import GeneratorConfig, generate_full_demo_dataset
from app.models.orm import Merchant
from app.services.detection_service import ingest_transactions, run_detection
from app.services import model_registry

settings = get_settings()


def main():
    print(f"[1/6] Creating tables...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print(f"[2/6] Ensuring merchant '{settings.default_merchant_id}' exists...")
        if not db.get(Merchant, settings.default_merchant_id):
            db.add(Merchant(id=settings.default_merchant_id, name=settings.default_merchant_name))
            db.commit()

        from app.services.data_access import transaction_count
        existing = transaction_count(db, settings.default_merchant_id)
        if existing > 0:
            print(
                f"\n{settings.default_merchant_id} already has {existing} transactions -- "
                "seeding again would crash on duplicate transaction IDs (they're generated "
                "starting from 0 each run). Nothing changed."
            )
            print(
                "To reseed from scratch: truncate transactions, incidents, detection_results, "
                "evaluation_runs, and audit_logs for this merchant, then rerun this script."
            )
            return

        model_registry.delete_model(settings.default_merchant_id)  # force a clean refit on fresh demo data

        print("[3/6] Generating ~21 days of transaction history (baseline + legit spikes + fraud bursts)...")
        cfg = GeneratorConfig(start=datetime(2026, 7, 1), days=21, seed=7)
        df, events = generate_full_demo_dataset(cfg, n_legit_spikes=3, n_fraud_bursts=4)
        print(f"      {len(df)} transactions, {len(events)} scenario events:")
        for e in events:
            print(f"        {e.event_type.value:12s} {e.start} -> {e.end}  ({e.label}, {e.rate_multiplier:.1f}x)")

        print("[4/6] Ingesting transactions...")
        inserted = ingest_transactions(db, settings.default_merchant_id, df)
        print(f"      inserted {inserted} rows")

        print("[5/6] Running detection (fits seasonality baseline, scores every window)...")
        result = run_detection(db, settings.default_merchant_id)
        print(f"      {result['windows_scored']} windows scored, {result['new_incidents']} incidents created")

        print("[6/6] Running evaluation harness (synthetic stress track)...")
        from app.services.evaluation_service import compute_and_persist_evaluation
        eval_result = compute_and_persist_evaluation(db, settings.default_merchant_id, force=True)
        m = eval_result["synthetic_stress"]["metrics"]
        print(f"      precision={m['precision']} recall={m['recall']} f1={m['f1']} fpr={m['false_positive_rate']}")
        print(f"      saved as an EvaluationRun row -- dashboard precision/FPR will be populated")

    finally:
        db.close()

    print()
    print("Demo seeded. Start the API (uvicorn app.main:app) and frontend (npm run dev), then open the dashboard.")


if __name__ == "__main__":
    main()
