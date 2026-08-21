"""
Seasonality-aware baseline count model.

Fits expected transaction volume as a function of hour-of-day and
day-of-week (cyclic-encoded), auto-selecting between Poisson and Negative
Binomial based on an overdispersion check — real transaction counts are
almost always overdispersed relative to Poisson, but we test for it rather
than assuming it.

Anomaly scoring is a tail probability under the fitted count distribution
(P(X >= observed | fitted baseline)), not a fixed count threshold. A window
with 500 transactions at 8pm on a Saturday might be entirely unremarkable;
the same 500 at 4am on a Tuesday is a different story. The model is what
tells them apart.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm


def _cyclic_features(hour: pd.Series, dow: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "dow_sin": np.sin(2 * np.pi * dow / 7),
        "dow_cos": np.cos(2 * np.pi * dow / 7),
    })


@dataclass
class FitDiagnostics:
    model_family: str  # "poisson" or "negative_binomial"
    dispersion_ratio: float  # Pearson chi2 / df from the Poisson fit
    alpha: float  # NB dispersion parameter (0 if Poisson)
    n_windows: int
    log_likelihood: float


class SeasonalityBaseline:
    """
    Usage:
        model = SeasonalityBaseline()
        diagnostics = model.fit(training_windows_df)
        result = model.score(hour=14, day_of_week=1, observed_count=178)
    """

    OVERDISPERSION_THRESHOLD = 1.5  # dispersion ratio above this -> use NB

    def __init__(self):
        self._fitted = None
        self._family = None
        self._alpha = None
        self.diagnostics: FitDiagnostics | None = None

    def fit(self, windows_df: pd.DataFrame) -> FitDiagnostics:
        if len(windows_df) < 20:
            raise ValueError("Need at least 20 windows to fit a seasonality baseline")

        X = _cyclic_features(windows_df["hour"], windows_df["day_of_week"])
        X = sm.add_constant(X)
        y = windows_df["transaction_count"].astype(float)

        poisson_fit = sm.GLM(y, X, family=sm.families.Poisson()).fit()
        pearson_chi2 = float(poisson_fit.pearson_chi2)
        df_resid = float(poisson_fit.df_resid)
        dispersion_ratio = pearson_chi2 / df_resid if df_resid > 0 else 1.0

        if dispersion_ratio > self.OVERDISPERSION_THRESHOLD:
            # Overdispersed -> Negative Binomial (NB2), alpha estimated by MLE.
            nb_fit = sm.NegativeBinomial(y, X).fit(disp=0)
            self._fitted = nb_fit
            self._family = "negative_binomial"
            self._alpha = float(nb_fit.params["alpha"])
            log_likelihood = float(nb_fit.llf)
        else:
            self._fitted = poisson_fit
            self._family = "poisson"
            self._alpha = 0.0
            log_likelihood = float(poisson_fit.llf)

        self.diagnostics = FitDiagnostics(
            model_family=self._family,
            dispersion_ratio=dispersion_ratio,
            alpha=self._alpha or 0.0,
            n_windows=len(windows_df),
            log_likelihood=log_likelihood,
        )
        return self.diagnostics

    def _predict_mean(self, hour: int, day_of_week: int) -> float:
        X = _cyclic_features(pd.Series([hour]), pd.Series([day_of_week]))
        X = sm.add_constant(X, has_constant="add")
        # statsmodels NB .predict() ignores the alpha param automatically
        mu = self._fitted.predict(X)[0]
        return float(max(mu, 1e-6))

    def score(self, hour: int, day_of_week: int, observed_count: int) -> dict:
        if self._fitted is None:
            raise RuntimeError("Call fit() before score()")

        expected = self._predict_mean(hour, day_of_week)

        if self._family == "poisson":
            tail_prob = float(stats.poisson.sf(observed_count - 1, mu=expected))
        else:
            alpha = max(self._alpha, 1e-6)
            n = 1.0 / alpha
            p = n / (n + expected)
            tail_prob = float(stats.nbinom.sf(observed_count - 1, n, p))

        tail_prob = min(max(tail_prob, 0.0), 1.0)
        count_ratio = observed_count / expected if expected > 0 else float("inf")
        spike_score = -np.log10(max(tail_prob, 1e-12))  # grows as p shrinks

        return {
            "expected_count": round(expected, 2),
            "observed_count": observed_count,
            "count_ratio": round(count_ratio, 3),
            "tail_probability": tail_prob,
            "spike_score": round(float(spike_score), 3),
            "model_family": self._family,
        }
