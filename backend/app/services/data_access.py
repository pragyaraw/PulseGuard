from __future__ import annotations

import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.orm import Transaction


def transactions_df(db: Session, merchant_id: str) -> pd.DataFrame:
    rows = (
        db.query(Transaction)
        .filter(Transaction.merchant_id == merchant_id)
        .order_by(Transaction.timestamp)
        .all()
    )
    if not rows:
        return pd.DataFrame(columns=["transaction_id", "timestamp", "amount", "event_type"])
    return pd.DataFrame(
        [{"transaction_id": t.id, "timestamp": t.timestamp, "amount": t.amount, "event_type": t.event_type} for t in rows]
    )


def bulk_insert_transactions(db: Session, merchant_id: str, df: pd.DataFrame) -> int:
    if len(df) == 0:
        return 0
    objs = [
        Transaction(
            id=row.transaction_id,
            merchant_id=merchant_id,
            timestamp=row.timestamp,
            amount=float(row.amount),
            event_type=row.event_type,
        )
        for row in df.itertuples(index=False)
    ]
    db.bulk_save_objects(objs)
    db.commit()
    return len(objs)


def latest_transaction_timestamp(db: Session, merchant_id: str):
    return db.query(func.max(Transaction.timestamp)).filter(Transaction.merchant_id == merchant_id).scalar()


def transaction_count(db: Session, merchant_id: str) -> int:
    return db.query(func.count(Transaction.id)).filter(Transaction.merchant_id == merchant_id).scalar() or 0
