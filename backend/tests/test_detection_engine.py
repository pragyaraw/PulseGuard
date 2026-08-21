from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from app.ml.data_generator import (
    GeneratorConfig,
    generate_baseline_stream,
    inject_fraud_burst,
    inject_legitimate_spike,
)
from app.ml.windowing import to_windows, raw_values_in_window
from app.ml.seasonality import SeasonalityBaseline
from app.ml.value_shift import compare_distributions
from app.ml.detector import DualGateDetector, severity_for


@pytest.fixture(scope="module")
def baseline_data():
    cfg = GeneratorConfig(start=datetime(2026, 7, 1), days=14, seed=7)
    df = generate_baseline_stream(cfg)
    return cfg, df


@pytest.fixture(scope="module")
def fitted_model(baseline_data):
    _, df = baseline_data
    windows = to_windows(df, window_minutes=5)
    model = SeasonalityBaseline()
    model.fit(windows)
    return model


# ---------- windowing ----------

def test_windowing_fills_gaps_with_zero(baseline_data):
    _, df = baseline_data
    windows = to_windows(df, window_minutes=5)
    # overnight windows should exist with count 0, not be missing entirely
    assert (windows["transaction_count"] == 0).any()
    assert windows["transaction_count"].min() >= 0


def test_windowing_rejects_bad_window_size(baseline_data):
    _, df = baseline_data
    with pytest.raises(ValueError):
        to_windows(df, window_minutes=7)


def test_raw_values_in_window_matches_window_count(baseline_data):
    _, df = baseline_data
    windows = to_windows(df, window_minutes=5)
    row = windows[windows["transaction_count"] > 0].iloc[10]
    vals = raw_values_in_window(df, row["window_start"], row["window_end"])
    assert len(vals) == row["transaction_count"]


# ---------- seasonality ----------

def test_seasonality_selects_negative_binomial_for_overdispersed_data(fitted_model):
    # real transaction-count data is essentially always overdispersed vs pure Poisson
    assert fitted_model.diagnostics.model_family == "negative_binomial"
    assert fitted_model.diagnostics.dispersion_ratio > 1.0


def test_seasonality_flags_extreme_count_as_low_tail_probability(fitted_model):
    result = fitted_model.score(hour=3, day_of_week=1, observed_count=500)  # 3am, absurd volume
    assert result["tail_probability"] < 0.001
    assert result["count_ratio"] > 5


def test_seasonality_unremarkable_count_has_high_tail_probability(fitted_model):
    expected = fitted_model._predict_mean(hour=12, day_of_week=2)
    result = fitted_model.score(hour=12, day_of_week=2, observed_count=int(round(expected)))
    assert result["tail_probability"] > 0.05


def test_seasonality_requires_minimum_data():
    model = SeasonalityBaseline()
    tiny = pd.DataFrame({"hour": [1, 2], "day_of_week": [0, 0], "transaction_count": [5, 6]})
    with pytest.raises(ValueError):
        model.fit(tiny)


# ---------- value shift ----------

def test_value_shift_same_distribution_gives_high_pvalue():
    rng = np.random.default_rng(0)
    baseline = rng.lognormal(mean=np.log(1500), sigma=0.6, size=500)
    current = rng.lognormal(mean=np.log(1500), sigma=0.6, size=100)
    result = compare_distributions(current, baseline)
    assert result.p_value > 0.05


def test_value_shift_different_distribution_gives_low_pvalue():
    rng = np.random.default_rng(0)
    baseline = rng.lognormal(mean=np.log(1500), sigma=0.6, size=500)
    current = rng.uniform(5, 100, size=100)  # card-testing-style small amounts
    result = compare_distributions(current, baseline)
    assert result.p_value < 0.01
    assert result.distribution_shift_score > 0.5


def test_value_shift_handles_tiny_samples_without_crashing():
    result = compare_distributions([100.0], [50.0, 60.0])
    assert result.p_value == 1.0
    assert result.distribution_shift_score == 0.0


# ---------- dual-gate detector, end to end ----------

@pytest.fixture(scope="module")
def scored_scenarios(baseline_data, fitted_model):
    cfg, df = baseline_data
    detector = DualGateDetector(fitted_model)

    legit_flags, fraud_flags = [], []
    rng = np.random.default_rng(99)

    for i in range(5):
        test_df = df.copy()
        start = datetime(2026, 7, 8) + pd.Timedelta(days=i * 0.7)
        test_df, event = inject_legitimate_spike(
            test_df, cfg, start, duration_minutes=120,
            rate_multiplier=float(rng.uniform(4, 7)), rng=rng,
        )
        windows = to_windows(test_df, 5)
        event_windows = windows[(windows.window_start >= pd.Timestamp(event.start)) & (windows.window_start < pd.Timestamp(event.end))]
        for _, w in event_windows.iterrows():
            trailing = test_df[pd.to_datetime(test_df["timestamp"]) < w["window_start"]]
            r = detector.score_window(w, test_df, trailing["amount"].tail(2000))
            legit_flags.append(r.is_fraud_spike)

    for i in range(5):
        test_df = df.copy()
        start = datetime(2026, 7, 8) + pd.Timedelta(days=i * 0.7, hours=3)
        test_df, event = inject_fraud_burst(
            test_df, cfg, start, duration_minutes=25,
            rate_multiplier=float(rng.uniform(4, 9)), rng=rng,
        )
        windows = to_windows(test_df, 5)
        event_windows = windows[(windows.window_start >= pd.Timestamp(event.start)) & (windows.window_start < pd.Timestamp(event.end))]
        for _, w in event_windows.iterrows():
            trailing = test_df[pd.to_datetime(test_df["timestamp"]) < w["window_start"]]
            r = detector.score_window(w, test_df, trailing["amount"].tail(2000))
            fraud_flags.append(r.is_fraud_spike)

    return legit_flags, fraud_flags


def test_legitimate_spikes_mostly_not_flagged(scored_scenarios):
    legit_flags, _ = scored_scenarios
    false_positive_rate = sum(legit_flags) / len(legit_flags)
    assert false_positive_rate < 0.10, f"false positive rate too high: {false_positive_rate:.2%}"


def test_fraud_bursts_mostly_flagged(scored_scenarios):
    _, fraud_flags = scored_scenarios
    recall = sum(fraud_flags) / len(fraud_flags)
    assert recall > 0.5, f"recall too low: {recall:.2%}"


def test_severity_bands():
    assert severity_for(0) == "LOW"
    assert severity_for(29) == "LOW"
    assert severity_for(30) == "MEDIUM"
    assert severity_for(59) == "MEDIUM"
    assert severity_for(60) == "HIGH"
    assert severity_for(79) == "HIGH"
    assert severity_for(80) == "CRITICAL"
    assert severity_for(100) == "CRITICAL"
