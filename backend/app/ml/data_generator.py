"""
Synthetic transaction stream generator.

Models a merchant's transaction arrival process as a non-homogeneous Poisson
process: rate(t) = base_rate * hour_of_day_multiplier * day_of_week_multiplier.
Order values are drawn from a lognormal distribution (typical for retail
basket sizes).

Two kinds of injected events are supported, and they are deliberately built
to be statistically different in shape, not just volume:

- Legitimate demand spike: rate multiplier goes up, order-value distribution
  stays the same shape (a flash sale — more people buying at normal prices).
- Fraud burst (card-testing pattern): rate multiplier goes up AND the
  order-value distribution collapses to small amounts (card testers probe
  stolen card numbers with minimal-value authorizations).

Ground-truth event windows are returned alongside the data so the evaluation
harness can score detections without the detector itself ever seeing labels.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

import numpy as np
import pandas as pd

# Relative intensity by hour of day (0-23), tuned for a retail/e-commerce shape:
# quiet overnight, ramps through the morning, peaks around lunch and evening.
DEFAULT_HOUR_PROFILE = [
    0.15, 0.10, 0.08, 0.07, 0.08, 0.12, 0.25, 0.40,
    0.55, 0.65, 0.75, 0.85, 1.00, 0.95, 0.80, 0.75,
    0.80, 0.90, 1.00, 1.10, 1.05, 0.85, 0.55, 0.30,
]

# Relative intensity by day of week, Monday=0 .. Sunday=6.
DEFAULT_DOW_PROFILE = [1.00, 1.00, 1.00, 1.00, 1.05, 1.25, 1.15]


class EventType(str, Enum):
    NORMAL = "normal"
    LEGIT_SPIKE = "legit_spike"
    FRAUD_BURST = "fraud_burst"


@dataclass
class GroundTruthEvent:
    event_type: EventType
    start: datetime
    end: datetime
    rate_multiplier: float
    label: str  # human-readable, e.g. "flash_sale" or "card_testing"


@dataclass
class GeneratorConfig:
    start: datetime
    days: float = 7.0
    base_rate_per_min: float = 3.0
    amount_mu: float = np.log(1500)  # lognormal location -> median ~1500
    amount_sigma: float = 0.6
    hour_profile: list = field(default_factory=lambda: list(DEFAULT_HOUR_PROFILE))
    dow_profile: list = field(default_factory=lambda: list(DEFAULT_DOW_PROFILE))
    seed: int = 42


def _rate_at(ts: datetime, cfg: GeneratorConfig) -> float:
    """Expected transactions/minute at a given timestamp under the baseline process."""
    hour_mult = cfg.hour_profile[ts.hour]
    dow_mult = cfg.dow_profile[ts.weekday()]
    return cfg.base_rate_per_min * hour_mult * dow_mult


def generate_baseline_stream(cfg: GeneratorConfig) -> pd.DataFrame:
    """
    Generate pure baseline traffic — a realization of the non-homogeneous
    Poisson process defined by cfg, with no injected spikes or bursts.
    Used both as "clean" training data for fitting the seasonality model
    and as the substrate that spikes/bursts get injected into.
    """
    rng = np.random.default_rng(cfg.seed)
    n_minutes = int(cfg.days * 24 * 60)
    rows = []
    txn_id = 0
    for m in range(n_minutes):
        ts = cfg.start + timedelta(minutes=m)
        rate = _rate_at(ts, cfg)
        count = rng.poisson(rate)
        if count == 0:
            continue
        # spread transactions uniformly within the minute for realistic timestamps
        offsets = rng.uniform(0, 60, size=count)
        amounts = rng.lognormal(mean=cfg.amount_mu, sigma=cfg.amount_sigma, size=count)
        for off, amt in zip(offsets, amounts):
            rows.append({
                "transaction_id": f"txn_{txn_id:08d}",
                "timestamp": ts + timedelta(seconds=float(off)),
                "amount": round(float(amt), 2),
                "event_type": EventType.NORMAL.value,
            })
            txn_id += 1
    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    return df


def _next_txn_id(df: pd.DataFrame) -> int:
    if len(df) == 0:
        return 0
    return int(df["transaction_id"].str.extract(r"(\d+)").astype(int).max().iloc[0]) + 1


def inject_legitimate_spike(
    df: pd.DataFrame,
    cfg: GeneratorConfig,
    start: datetime,
    duration_minutes: int,
    rate_multiplier: float,
    rng: Optional[np.random.Generator] = None,
    label: str = "flash_sale",
) -> tuple[pd.DataFrame, GroundTruthEvent]:
    """
    Inject a legitimate demand spike: elevated volume, SAME order-value
    distribution as baseline. This is the case the detector must learn
    NOT to flag on volume alone.
    """
    rng = rng or np.random.default_rng(cfg.seed + 1)
    end = start + timedelta(minutes=duration_minutes)
    next_id = _next_txn_id(df)
    rows = []
    for m in range(duration_minutes):
        ts = start + timedelta(minutes=m)
        base_rate = _rate_at(ts, cfg)
        count = rng.poisson(base_rate * rate_multiplier)
        offsets = rng.uniform(0, 60, size=count)
        amounts = rng.lognormal(mean=cfg.amount_mu, sigma=cfg.amount_sigma, size=count)
        for off, amt in zip(offsets, amounts):
            rows.append({
                "transaction_id": f"txn_{next_id:08d}",
                "timestamp": ts + timedelta(seconds=float(off)),
                "amount": round(float(amt), 2),
                "event_type": EventType.LEGIT_SPIKE.value,
            })
            next_id += 1
    spike_df = pd.DataFrame(rows)
    out = pd.concat([df, spike_df], ignore_index=True).sort_values("timestamp").reset_index(drop=True)
    event = GroundTruthEvent(EventType.LEGIT_SPIKE, start, end, rate_multiplier, label)
    return out, event


def inject_fraud_burst(
    df: pd.DataFrame,
    cfg: GeneratorConfig,
    start: datetime,
    duration_minutes: int,
    rate_multiplier: float,
    rng: Optional[np.random.Generator] = None,
    label: str = "card_testing",
    fraud_amount_low: float = 5.0,
    fraud_amount_high: float = 120.0,
) -> tuple[pd.DataFrame, GroundTruthEvent]:
    """
    Inject a fraud burst: elevated volume AND a collapsed low-value order
    distribution (card-testing signature — small authorizations to validate
    stolen card numbers before a real purchase attempt).
    """
    rng = rng or np.random.default_rng(cfg.seed + 2)
    end = start + timedelta(minutes=duration_minutes)
    next_id = _next_txn_id(df)
    rows = []
    for m in range(duration_minutes):
        ts = start + timedelta(minutes=m)
        base_rate = _rate_at(ts, cfg)
        count = rng.poisson(base_rate * rate_multiplier)
        offsets = rng.uniform(0, 60, size=count)
        amounts = rng.uniform(fraud_amount_low, fraud_amount_high, size=count)
        for off, amt in zip(offsets, amounts):
            rows.append({
                "transaction_id": f"txn_{next_id:08d}",
                "timestamp": ts + timedelta(seconds=float(off)),
                "amount": round(float(amt), 2),
                "event_type": EventType.FRAUD_BURST.value,
            })
            next_id += 1
    burst_df = pd.DataFrame(rows)
    out = pd.concat([df, burst_df], ignore_index=True).sort_values("timestamp").reset_index(drop=True)
    event = GroundTruthEvent(EventType.FRAUD_BURST, start, end, rate_multiplier, label)
    return out, event


def generate_full_demo_dataset(
    cfg: GeneratorConfig,
    n_legit_spikes: int = 3,
    n_fraud_bursts: int = 4,
) -> tuple[pd.DataFrame, list[GroundTruthEvent]]:
    """
    Convenience generator for the demo seed script: baseline traffic plus a
    handful of non-overlapping legitimate spikes and fraud bursts scattered
    through the period, avoiding the first/last 5% of the window so events
    have baseline context on both sides.
    """
    df = generate_baseline_stream(cfg)
    rng = np.random.default_rng(cfg.seed + 100)
    total_minutes = int(cfg.days * 24 * 60)
    margin = max(int(total_minutes * 0.05), 60)
    events: list[GroundTruthEvent] = []
    used_ranges: list[tuple[int, int]] = []

    def pick_start(duration: int) -> Optional[int]:
        for _ in range(200):
            m = int(rng.integers(margin, total_minutes - margin - duration))
            if all(m + duration < s or m > e for s, e in used_ranges):
                return m
        return None

    for i in range(n_legit_spikes):
        duration = int(rng.integers(120, 300))  # 2-5 hours
        m = pick_start(duration)
        if m is None:
            continue
        used_ranges.append((m, m + duration))
        start = cfg.start + timedelta(minutes=m)
        df, event = inject_legitimate_spike(
            df, cfg, start, duration,
            rate_multiplier=float(rng.uniform(4, 8)),
            rng=rng, label=f"flash_sale_{i}",
        )
        events.append(event)

    for i in range(n_fraud_bursts):
        duration = int(rng.integers(10, 45))  # short and sharp
        m = pick_start(duration)
        if m is None:
            continue
        used_ranges.append((m, m + duration))
        start = cfg.start + timedelta(minutes=m)
        df, event = inject_fraud_burst(
            df, cfg, start, duration,
            rate_multiplier=float(rng.uniform(3, 10)),
            rng=rng, label=f"card_testing_{i}",
        )
        events.append(event)

    df = df.sort_values("timestamp").reset_index(drop=True)
    events.sort(key=lambda e: e.start)
    return df, events


def load_kaggle_creditcard_csv(path: str) -> pd.DataFrame:
    """
    Loader for the Kaggle "Credit Card Fraud Detection" dataset
    (https://www.kaggle.com/mlg-ulb/creditcardfraud), which has `Time`
    (seconds since first transaction), `Amount`, and `Class` (1=fraud).
    Converts it into the same schema the rest of the pipeline expects, so it
    can be dropped into data/raw/creditcard.csv and used as a real-label
    evaluation source alongside (not instead of) the synthetic generator.
    """
    raw = pd.read_csv(path)
    base = datetime(2023, 1, 1)  # arbitrary anchor; only relative spacing matters
    df = pd.DataFrame({
        "transaction_id": [f"kaggle_{i:08d}" for i in range(len(raw))],
        "timestamp": [base + timedelta(seconds=float(s)) for s in raw["Time"]],
        "amount": raw["Amount"].astype(float),
        "event_type": np.where(raw["Class"] == 1, EventType.FRAUD_BURST.value, EventType.NORMAL.value),
    })
    return df.sort_values("timestamp").reset_index(drop=True)
