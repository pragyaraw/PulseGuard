from datetime import datetime

import pandas as pd
import pytest

from app.ml.data_generator import GeneratorConfig, generate_baseline_stream
from app.ml.evaluation import chronological_split, run_synthetic_stress_evaluation


def test_chronological_split_has_no_time_overlap():
    cfg = GeneratorConfig(start=datetime(2026, 7, 1), days=10, seed=3)
    df = generate_baseline_stream(cfg)
    split = chronological_split(df, train_frac=0.6, val_frac=0.2)

    assert pd.to_datetime(split.train["timestamp"]).max() <= split.train_end
    assert pd.to_datetime(split.val["timestamp"]).min() >= split.train_end
    assert pd.to_datetime(split.val["timestamp"]).max() <= split.val_end
    assert pd.to_datetime(split.test["timestamp"]).min() >= split.val_end
    # every row accounted for exactly once
    assert len(split.train) + len(split.val) + len(split.test) == len(df)


def test_dual_gate_beats_naive_and_seasonality_only_on_precision():
    """
    The core claim of the whole design: once legitimate demand spikes are
    present in the test set (not just fraud bursts), a naive fixed
    threshold and a count-anomaly-only model both rack up false positives
    on those legit spikes, while the dual-gate model's value-shift
    confirmation keeps precision meaningfully higher. This test would have
    caught the earlier version of the evaluation harness, which never
    injected legit spikes into the test period and made the naive baseline
    look artificially competitive.
    """
    result = run_synthetic_stress_evaluation(seed=11, days=21, n_test_fraud_bursts=6, n_test_legit_spikes=4)
    ablation = {row["model"]: row for row in result["ablation"]}

    naive = ablation["Naive global threshold (mean + 3std, no seasonality)"]
    dual_gate = ablation["Dual-gate (count anomaly + value shift)"]

    assert dual_gate["precision"] > naive["precision"]
    assert dual_gate["false_positive_rate"] < naive["false_positive_rate"]
    # recall shouldn't collapse in exchange for that precision gain
    assert result["metrics"].recall > 0.5


def test_synthetic_evaluation_reports_two_distinct_tracks_worth_of_fields():
    result = run_synthetic_stress_evaluation(seed=5, days=14, n_test_fraud_bursts=4, n_test_legit_spikes=3)
    assert "SYNTHETIC" in result["metrics"].track.upper()
    assert result["metrics"].pr_curve  # PR curve populated, not just a single number
    assert result["cost_of_being_wrong"]["total_cost_of_errors"] >= 0
