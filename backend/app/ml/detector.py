"""
Dual-gate fraud-spike decision.

Combines the seasonality-model count anomaly with the value-distribution
shift into a single decision. The gate is deliberately strict: a window
only becomes a fraud-spike alert when BOTH signals independently clear
their significance threshold. This is what lets a legitimate demand spike
(volume anomaly, normal value distribution) pass through un-flagged while a
card-testing burst (volume anomaly + collapsed value distribution) fires.

The risk score is built the same way, continuously: it is the minimum of
the two normalized component scores, not their average or sum. A single
strong signal on only one axis is capped low; both signals need to be
strong for the score to climb, which mirrors the dual-gate logic instead of
just decorating it.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.ml.seasonality import SeasonalityBaseline
from app.ml.value_shift import ValueShiftResult, compare_distributions
from app.ml.windowing import raw_values_in_window


@dataclass
class DetectionThresholds:
    count_alpha: float = 0.01  # tail-probability significance level for count anomaly
    value_alpha: float = 0.05  # KS-test p-value significance level for value shift


SEVERITY_BANDS = [
    (0, 30, "LOW"),
    (30, 60, "MEDIUM"),
    (60, 80, "HIGH"),
    (80, 101, "CRITICAL"),
]


def severity_for(risk_score: float) -> str:
    for lo, hi, name in SEVERITY_BANDS:
        if lo <= risk_score < hi:
            return name
    return "CRITICAL"


@dataclass
class DetectionResult:
    window_start: pd.Timestamp
    window_end: pd.Timestamp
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

    def to_dict(self) -> dict:
        return {
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            "expected_count": self.expected_count,
            "observed_count": self.observed_count,
            "count_ratio": self.count_ratio,
            "tail_probability": self.tail_probability,
            "ks_statistic": self.ks_statistic,
            "ks_p_value": self.ks_p_value,
            "baseline_median": self.baseline_median,
            "current_median": self.current_median,
            "gates": {"count_anomaly": self.count_anomaly, "value_shift": self.value_shift},
            "is_fraud_spike": self.is_fraud_spike,
            "risk_score": self.risk_score,
            "severity": self.severity,
            "model_family": self.model_family,
        }


class DualGateDetector:
    def __init__(self, seasonality_model: SeasonalityBaseline, thresholds: DetectionThresholds | None = None):
        self.model = seasonality_model
        self.thresholds = thresholds or DetectionThresholds()

    def score_window(
        self,
        window_row: pd.Series,
        raw_df: pd.DataFrame,
        baseline_values: pd.Series,
    ) -> DetectionResult:
        """
        window_row: one row from windowing.to_windows() (has hour, day_of_week, transaction_count, window_start/end)
        raw_df: the full raw transaction dataframe (to pull this window's actual order values from)
        baseline_values: a trailing sample of order values to compare this window against
        """
        seasonality = self.model.score(
            hour=int(window_row["hour"]),
            day_of_week=int(window_row["day_of_week"]),
            observed_count=int(window_row["transaction_count"]),
        )
        current_values = raw_values_in_window(raw_df, window_row["window_start"], window_row["window_end"])
        shift: ValueShiftResult = compare_distributions(current_values, baseline_values)

        count_anomaly = seasonality["tail_probability"] < self.thresholds.count_alpha
        value_shift_flag = shift.p_value < self.thresholds.value_alpha
        is_fraud_spike = count_anomaly and value_shift_flag

        count_component = 1 - seasonality["tail_probability"]
        value_component = shift.distribution_shift_score
        risk_score = round(100 * min(count_component, value_component))
        risk_score = max(0, min(100, risk_score))

        return DetectionResult(
            window_start=window_row["window_start"],
            window_end=window_row["window_end"],
            expected_count=seasonality["expected_count"],
            observed_count=seasonality["observed_count"],
            count_ratio=seasonality["count_ratio"],
            tail_probability=seasonality["tail_probability"],
            ks_statistic=shift.ks_statistic,
            ks_p_value=shift.p_value,
            baseline_median=shift.baseline_median,
            current_median=shift.current_median,
            count_anomaly=count_anomaly,
            value_shift=value_shift_flag,
            is_fraud_spike=is_fraud_spike,
            risk_score=risk_score,
            severity=severity_for(risk_score),
            model_family=seasonality["model_family"],
        )

    def score_all(
        self,
        windows_df: pd.DataFrame,
        raw_df: pd.DataFrame,
        baseline_window_count: int = 2016,  # ~7 days of 5-min windows, trailing sample size cap
    ) -> list[DetectionResult]:
        """Score every window, using a trailing sample of raw values (from the
        start of the stream up to just before the window) as each window's
        baseline comparison set for the KS test."""
        results = []
        for _, row in windows_df.iterrows():
            trailing = raw_df[pd.to_datetime(raw_df["timestamp"]) < row["window_start"]]
            baseline_values = trailing["amount"].tail(baseline_window_count * 5)
            if len(baseline_values) < 30:
                # not enough history yet to compare against — use whatever exists
                baseline_values = trailing["amount"]
            results.append(self.score_window(row, raw_df, baseline_values))
        return results
