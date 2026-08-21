"""
Order-value distribution shift detection.

A pure volume spike isn't enough to call fraud — a flash sale produces one
too. What distinguishes a fraud burst (in this MVP's scope: card-testing
style bursts) is that the *shape* of order values changes, typically
collapsing toward small probe amounts. This module runs a two-sample
Kolmogorov-Smirnov test between the current window's raw order values and a
trailing baseline sample, so "the values look different" is a statistic,
not a guess.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class ValueShiftResult:
    ks_statistic: float
    p_value: float
    baseline_median: float
    current_median: float
    distribution_shift_score: float  # 0-1, higher = more shifted
    n_current: int
    n_baseline: int


def compare_distributions(
    current_values: pd.Series | np.ndarray,
    baseline_values: pd.Series | np.ndarray,
    min_sample_size: int = 5,
) -> ValueShiftResult:
    """
    Two-sample KS test: is `current_values` drawn from the same distribution
    as `baseline_values`? Small p-value / large KS statistic = shifted.

    distribution_shift_score is the KS statistic itself (max distance
    between the two empirical CDFs, naturally in [0, 1]) — an effect-size
    measure of how different the shapes are. p_value answers "is this
    difference significant"; distribution_shift_score answers "how big is
    it." Using 1 - p_value for the latter was an earlier version of this
    function and was dropped: under a true null, p-values are uniform on
    [0, 1], so 1 - p_value swings noisily even when nothing has actually
    shifted, which made the continuous risk score jumpy on windows the
    binary gate correctly left un-flagged. The KS statistic doesn't have
    that problem — it's a direct magnitude, not a significance draw.
    """
    current = np.asarray(current_values, dtype=float)
    baseline = np.asarray(baseline_values, dtype=float)

    if len(current) < min_sample_size or len(baseline) < min_sample_size:
        # Not enough data to say anything statistically meaningful; treat as
        # "no evidence of shift" rather than fabricating a confident result.
        return ValueShiftResult(
            ks_statistic=0.0,
            p_value=1.0,
            baseline_median=float(np.median(baseline)) if len(baseline) else 0.0,
            current_median=float(np.median(current)) if len(current) else 0.0,
            distribution_shift_score=0.0,
            n_current=len(current),
            n_baseline=len(baseline),
        )

    ks_stat, p_value = stats.ks_2samp(current, baseline)

    return ValueShiftResult(
        ks_statistic=round(float(ks_stat), 4),
        p_value=float(p_value),
        baseline_median=round(float(np.median(baseline)), 2),
        current_median=round(float(np.median(current)), 2),
        distribution_shift_score=round(float(min(max(ks_stat, 0.0), 1.0)), 4),
        n_current=len(current),
        n_baseline=len(baseline),
    )
