from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models.orm import Transaction
from app.schemas.api import TransactionOut

router = APIRouter(prefix="/api/transactions", tags=["transactions"])
settings = get_settings()


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    merchant_id: str = Query(default=settings.default_merchant_id),
    since: datetime | None = None,
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db),
):
    q = db.query(Transaction).filter(Transaction.merchant_id == merchant_id)
    if since:
        q = q.filter(Transaction.timestamp >= since)
    rows = q.order_by(Transaction.timestamp.desc()).limit(limit).all()
    return list(reversed(rows))
