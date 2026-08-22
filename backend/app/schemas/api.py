from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TransactionOut(BaseModel):
    id: str
    timestamp: datetime
    amount: float
    event_type: str

    model_config = {"from_attributes": True}


class DetectionResultOut(BaseModel):
    window_start: datetime
    window_end: datetime
    expected_count: float
    observed_count: int
    count_ratio: float
    tail_probability: float
    ks_statistic: float
    ks_p_value: float
    baseline_median: float
    current_median: float
    count_anomaly: bool
    value_shift: bool
    is_fraud_spike: bool
    risk_score: int
    severity: str
    model_family: str

    model_config = {"from_attributes": True}


class GatesOut(BaseModel):
    count_anomaly: bool
    value_shift: bool


class IncidentOut(BaseModel):
    id: str
    merchant_id: str
    window_start: datetime
    window_end: datetime
    risk_score: int
    severity: str
    observed_count: int
    expected_count: float
    count_ratio: float
    tail_probability: float
    ks_statistic: float
    baseline_median: float
    current_median: float
    status: str
    explanation: str | None = None
    explanation_source: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    action: str
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentDetailOut(IncidentOut):
    gates: GatesOut
    audit_trail: list[AuditLogOut] = Field(default_factory=list)


class IncidentUpdateIn(BaseModel):
    status: Literal["NEW", "ACKNOWLEDGED", "RESOLVED", "FALSE_POSITIVE"]


class ExplanationOut(BaseModel):
    incident_id: str
    explanation: str
    source: Literal["llm", "deterministic"]


class DashboardSummaryOut(BaseModel):
    merchant_id: str
    merchant_name: str
    transactions_monitored: int
    active_incidents: int
    precision: float | None
    false_positive_rate: float | None
    last_detection_run_at: datetime | None
    current_window_count: int


class SimulationRequestIn(BaseModel):
    duration_minutes: int | None = None
    rate_multiplier: float | None = None


class SimulationResponseOut(BaseModel):
    event_type: str
    start: datetime
    end: datetime
    rate_multiplier: float
    transactions_generated: int


class DetectionRunResponseOut(BaseModel):
    windows_scored: int
    new_incidents: int
    merchant_id: str


class EvaluationMetricsOut(BaseModel):
    track: str
    n_windows: int
    n_positive: int
    precision: float | None
    recall: float | None
    f1: float | None
    pr_auc: float | None
    false_positive_rate: float | None
    alert_count: int
    true_positives: int
    false_positives: int
    false_negatives: int
    detection_latency_minutes: float | None


class EvaluationOut(BaseModel):
    fit_diagnostics: dict
    split: dict
    metrics: EvaluationMetricsOut
    ablation: list[dict]
    cost_of_being_wrong: dict


class PRCurvePointOut(BaseModel):
    precision: float
    recall: float
