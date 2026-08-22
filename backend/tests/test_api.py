from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base, get_db
from app.main import app
from app.models.orm import Merchant
from app.ml.data_generator import GeneratorConfig, generate_baseline_stream
from app.workers.celery_app import celery_app

# Isolated in-memory DB so these tests never touch the dev Postgres instance.
engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)

# Run Celery tasks synchronously in-process; no live Redis broker/worker needed for tests.
celery_app.conf.task_always_eager = True
celery_app.conf.task_eager_propagates = True

# Celery tasks open their own session via app.database.session.SessionLocal
# (see the comment in app/workers/tasks.py) rather than FastAPI's DI, so
# redirecting them to the test DB needs a monkeypatch of the module
# attribute itself, not just app.dependency_overrides.
import app.database.session as _db_session_module
_db_session_module.SessionLocal = TestSessionLocal


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def seed_merchant_and_transactions():
    db = TestSessionLocal()
    db.add(Merchant(id="test-merchant", name="Test Merchant"))
    db.commit()

    cfg = GeneratorConfig(start=datetime(2026, 6, 1), days=10, seed=3)
    df = generate_baseline_stream(cfg)
    from app.services.data_access import bulk_insert_transactions
    bulk_insert_transactions(db, "test-merchant", df)
    db.close()
    yield


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_dashboard_summary_reflects_seeded_transactions():
    resp = client.get("/api/dashboard/summary", params={"merchant_id": "test-merchant"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["transactions_monitored"] > 0
    assert body["merchant_name"] == "Test Merchant"


def test_transactions_list():
    resp = client.get("/api/transactions", params={"merchant_id": "test-merchant", "limit": 10})
    assert resp.status_code == 200
    assert len(resp.json()) == 10


def test_detection_run_creates_results_and_is_idempotent_on_rerun():
    resp = client.post("/api/detection/run", params={"merchant_id": "test-merchant"})
    assert resp.status_code == 200
    first = resp.json()
    assert first["windows_scored"] > 0

    # re-running immediately should score zero NEW windows (nothing new since last run)
    resp2 = client.post("/api/detection/run", params={"merchant_id": "test-merchant"})
    assert resp2.json()["windows_scored"] == 0


def test_fraud_burst_simulation_creates_critical_incident():
    resp = client.post(
        "/api/simulation/fraud-spike",
        params={"merchant_id": "test-merchant"},
        json={"duration_minutes": 20, "rate_multiplier": 8.0},
    )
    assert resp.status_code == 200
    assert resp.json()["transactions_generated"] > 0

    incidents = client.get("/api/incidents", params={"merchant_id": "test-merchant", "status": "NEW"}).json()
    assert any(i["severity"] in ("HIGH", "CRITICAL") for i in incidents)


def test_incident_detail_status_update_and_audit_trail():
    incidents = client.get("/api/incidents", params={"merchant_id": "test-merchant"}).json()
    assert len(incidents) > 0
    incident_id = incidents[0]["id"]

    detail = client.get(f"/api/incidents/{incident_id}").json()
    assert detail["gates"]["count_anomaly"] is True
    assert detail["gates"]["value_shift"] is True
    assert len(detail["audit_trail"]) >= 1
    assert detail["audit_trail"][0]["action"] == "Alert created"

    patch_resp = client.patch(f"/api/incidents/{incident_id}", json={"status": "RESOLVED"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "RESOLVED"

    detail2 = client.get(f"/api/incidents/{incident_id}").json()
    actions = [a["action"] for a in detail2["audit_trail"]]
    assert "Resolved" in actions


def test_explanation_endpoint_returns_deterministic_when_no_llm_key():
    incidents = client.get("/api/incidents", params={"merchant_id": "test-merchant"}).json()
    incident_id = incidents[0]["id"]
    resp = client.get(f"/api/incidents/{incident_id}/explanation")
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "deterministic"
    assert str(incidents[0]["observed_count"]) in body["explanation"]


def test_incident_not_found_returns_404():
    resp = client.get("/api/incidents/PG-DOESNOTEXIST")
    assert resp.status_code == 404


def test_evaluation_endpoint_returns_both_tracks_shape():
    resp = client.get("/api/evaluation", params={"merchant_id": "test-merchant"})
    assert resp.status_code == 200
    body = resp.json()
    assert "SYNTHETIC" in body["synthetic_stress"]["metrics"]["track"].upper()
    assert "real_label" in body
