from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text, JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Merchant(Base):
    __tablename__ = "merchants"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    transactions: Mapped[list["Transaction"]] = relationship(back_populates="merchant")
    incidents: Mapped[list["Incident"]] = relationship(back_populates="merchant")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    amount: Mapped[float] = mapped_column(Float)
    event_type: Mapped[str] = mapped_column(String, default="normal")  # demo provenance only
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    merchant: Mapped["Merchant"] = relationship(back_populates="transactions")


class DetectionResultRow(Base):
    __tablename__ = "detection_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expected_count: Mapped[float] = mapped_column(Float)
    observed_count: Mapped[int] = mapped_column(Integer)
    count_ratio: Mapped[float] = mapped_column(Float)
    tail_probability: Mapped[float] = mapped_column(Float)
    ks_statistic: Mapped[float] = mapped_column(Float)
    ks_p_value: Mapped[float] = mapped_column(Float)
    baseline_median: Mapped[float] = mapped_column(Float)
    current_median: Mapped[float] = mapped_column(Float)
    count_anomaly: Mapped[bool] = mapped_column(Boolean)
    value_shift: Mapped[bool] = mapped_column(Boolean)
    is_fraud_spike: Mapped[bool] = mapped_column(Boolean)
    risk_score: Mapped[int] = mapped_column(Integer)
    severity: Mapped[str] = mapped_column(String)
    model_family: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: f"PG-{uuid.uuid4().hex[:6].upper()}")
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True)
    detection_result_id: Mapped[int | None] = mapped_column(ForeignKey("detection_results.id"), nullable=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    risk_score: Mapped[int] = mapped_column(Integer)
    severity: Mapped[str] = mapped_column(String)
    observed_count: Mapped[int] = mapped_column(Integer)
    expected_count: Mapped[float] = mapped_column(Float)
    count_ratio: Mapped[float] = mapped_column(Float)
    tail_probability: Mapped[float] = mapped_column(Float)
    ks_statistic: Mapped[float] = mapped_column(Float)
    baseline_median: Mapped[float] = mapped_column(Float)
    current_median: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String, default="NEW")  # NEW/ACKNOWLEDGED/RESOLVED/FALSE_POSITIVE
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_source: Mapped[str | None] = mapped_column(String, nullable=True)  # "llm" | "deterministic"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    merchant: Mapped["Merchant"] = relationship(back_populates="incidents")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="incident", order_by="AuditLog.created_at")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.id"), index=True)
    action: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    incident: Mapped["Incident"] = relationship(back_populates="audit_logs")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True)
    track: Mapped[str] = mapped_column(String)
    metrics_json: Mapped[dict] = mapped_column(JSON)
    ablation_json: Mapped[dict] = mapped_column(JSON)
    cost_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
