from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models.orm import DetectionResultRow
from app.schemas.api import DetectionResultOut

router = APIRouter(prefix="/api/detection-results", tags=["detection-results"])
settings = get_settings()


@router.get("", response_model=list[DetectionResultOut])
def list_detection_results(
    merchant_id: str = Query(default=settings.default_merchant_id),
    since: datetime | None = None,
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db),
):
    q = db.query(DetectionResultRow).filter(DetectionResultRow.merchant_id == merchant_id)
    if since:
        q = q.filter(DetectionResultRow.window_start >= since)
    rows = q.order_by(DetectionResultRow.window_start.desc()).limit(limit).all()
    return list(reversed(rows))
