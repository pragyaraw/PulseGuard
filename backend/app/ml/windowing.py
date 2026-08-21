"""
Aggregate a raw transaction stream into fixed-size rolling windows.

Each window becomes one row the detection engine scores: how many
transactions landed in it, and what their value distribution looked like.
Window size defaults to 5 minutes and is configurable to 1/5/15 minutes per
the product spec.
"""

from __future__ import annotations

import pandas as pd


VALID_WINDOW_MINUTES = (1, 5, 15)


def to_windows(df: pd.DataFrame, window_minutes: int = 5) -> pd.DataFrame:
    """
    Bucket transactions into non-overlapping windows of `window_minutes`.

    Returns one row per window with:
      window_start, window_end, hour, day_of_week,
      transaction_count, total_value, avg_value, median_value
    Windows with zero transactions are still included (count=0) so the
    seasonality model sees true gaps, not just active periods.
    """
    if window_minutes not in VALID_WINDOW_MINUTES:
        raise ValueError(f"window_minutes must be one of {VALID_WINDOW_MINUTES}")
    if len(df) == 0:
        return pd.DataFrame(columns=[
            "window_start", "window_end", "hour", "day_of_week",
            "transaction_count", "total_value", "avg_value", "median_value",
        ])

    freq = f"{window_minutes}min"
    ts = pd.to_datetime(df["timestamp"])
    full_range = pd.date_range(
        start=ts.min().floor(freq), end=ts.max().ceil(freq), freq=freq, inclusive="left"
    )

    grouped = df.assign(_bucket=ts.dt.floor(freq)).groupby("_bucket")
    stats = grouped["amount"].agg(
        transaction_count="count", total_value="sum", avg_value="mean", median_value="median"
    )
    stats = stats.reindex(full_range, fill_value=0.0)
    stats["transaction_count"] = stats["transaction_count"].fillna(0).astype(int)
    stats[["total_value", "avg_value", "median_value"]] = stats[
        ["total_value", "avg_value", "median_value"]
    ].fillna(0.0)

    out = stats.reset_index().rename(columns={"index": "window_start"})
    out["window_end"] = out["window_start"] + pd.Timedelta(minutes=window_minutes)
    out["hour"] = out["window_start"].dt.hour
    out["day_of_week"] = out["window_start"].dt.weekday
    return out[[
        "window_start", "window_end", "hour", "day_of_week",
        "transaction_count", "total_value", "avg_value", "median_value",
    ]]


def raw_values_in_window(df: pd.DataFrame, window_start: pd.Timestamp, window_end: pd.Timestamp) -> pd.Series:
    """Return the raw `amount` values for transactions inside [window_start, window_end)."""
    ts = pd.to_datetime(df["timestamp"])
    mask = (ts >= window_start) & (ts < window_end)
    return df.loc[mask, "amount"]
