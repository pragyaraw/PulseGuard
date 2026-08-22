from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.redis_client import publish_event
from app.database.session import get_db
from app.models.orm import AuditLog, Incident
from app.schemas.api import (
    ExplanationOut, IncidentDetailOut, IncidentOut, IncidentUpdateIn, GatesOut,
)
from app.services.explainer_service import generate_explanation

router = APIRouter(prefix="/api/incidents", tags=["incidents"])
settings = get_settings()


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    merchant_id: str = Query(default=settings.default_merchant_id),
    status: str | None = None,
    limit: int = Query(default=100, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(Incident).filter(Incident.merchant_id == merchant_id)
    if status:
        q = q.filter(Incident.status == status)
    return q.order_by(Incident.window_start.desc()).limit(limit).all()


@router.get("/{incident_id}", response_model=IncidentDetailOut)
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")
    return IncidentDetailOut(
        **IncidentOut.model_validate(incident).model_dump(),
        gates=GatesOut(count_anomaly=True, value_shift=True),  # incidents only exist when both gates passed
        audit_trail=list(incident.audit_logs),
    )


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(incident_id: str, body: IncidentUpdateIn, db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")

    action_map = {
        "ACKNOWLEDGED": "Acknowledged",
        "RESOLVED": "Resolved",
        "FALSE_POSITIVE": "Marked false positive",
        "NEW": "Reopened",
    }
    incident.status = body.status
    db.add(AuditLog(incident_id=incident.id, action=action_map.get(body.status, f"Status set to {body.status}")))
    db.commit()
    db.refresh(incident)
    publish_event(incident.merchant_id, "incident_updated", {"id": incident.id, "status": incident.status})
    return incident


@router.get("/{incident_id}/explanation", response_model=ExplanationOut)
def get_explanation(incident_id: str, db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")

    if incident.explanation:
        return ExplanationOut(incident_id=incident.id, explanation=incident.explanation, source=incident.explanation_source or "deterministic")

    text, source = generate_explanation(incident)
    incident.explanation = text
    incident.explanation_source = source
    db.commit()
    return ExplanationOut(incident_id=incident.id, explanation=text, source=source)
