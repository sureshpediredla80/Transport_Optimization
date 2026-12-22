"""Causal feature engineering for passenger demand forecasting.

Features used:
- Route & Stop identifiers (`route_code`, `stop_code`, `zone_type`)
- Temporal features (`hour`, `hour_sin`, `hour_cos`, `day_of_week`, `dow_sin`, `dow_cos`, `is_weekend`)
- Context features (`weather_code`, `temperature_c`, `rainfall_mm`, `is_holiday`, `event_intensity`)
- Previous passenger counts (strictly causal lags per route+stop):
  `lag_1_window`, `lag_2_window`, `lag_3_window`, `rolling_mean_3`, `lag_same_window_prev_day`
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

CATEGORICAL_FEATURES = ["route_code", "stop_code", "zone_type", "weather_code"]

NUMERIC_FEATURES = [
    "hour",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "is_holiday",
    "temperature_c",
    "rainfall_mm",
    "event_intensity",
    "lag_1_window",
    "lag_2_window",
    "lag_3_window",
    "rolling_mean_3",
    "lag_same_window_prev_day",
]

ALL_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES


def add_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclical hour, day-of-week, and weekend indicators."""
    out = df.copy()
    out["hour"] = out["window_start_min"].astype(float) / 60.0
    out["hour_sin"] = np.sin(2.0 * math.pi * out["hour"] / 24.0)
    out["hour_cos"] = np.cos(2.0 * math.pi * out["hour"] / 24.0)
    dow = out["day_of_week"].astype(float)
    out["dow_sin"] = np.sin(2.0 * math.pi * dow / 7.0)
    out["dow_cos"] = np.cos(2.0 * math.pi * dow / 7.0)
    out["is_weekend"] = (out["day_of_week"] >= 5).astype(int)
    out["is_holiday"] = out["is_holiday"].astype(int)
    return out


def prepare_demand_features(df: pd.DataFrame, *, drop_initial_missing: bool = True) -> pd.DataFrame:
    """Build strictly causal lag & temporal features from historical demand DataFrame.

    Required columns:
    `service_date`, `day_of_week`, `window_start_min`, `route_code`, `stop_code`,
    `zone_type`, `boardings`, `weather_code`, `temperature_c`, `rainfall_mm`,
    `is_holiday`, `event_intensity`.
    """
    if df.empty:
        return df.copy()

    work = df.sort_values(
        ["route_code", "stop_code", "service_date", "window_start_min"]
    ).reset_index(drop=True)
    work = add_calendar_features(work)

    grp_series = work.groupby(["route_code", "stop_code"], sort=False)["boardings"]
    work["lag_1_window"] = grp_series.shift(1)
    work["lag_2_window"] = grp_series.shift(2)
    work["lag_3_window"] = grp_series.shift(3)
    work["rolling_mean_3"] = (
        grp_series.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    )
    work["lag_same_window_prev_day"] = work.groupby(
        ["route_code", "stop_code", "window_start_min"], sort=False
    )["boardings"].shift(1)

    # Fill missing prev-day lag with rolling_mean_3 (never look forward!)
    work["lag_same_window_prev_day"] = work["lag_same_window_prev_day"].fillna(
        work["rolling_mean_3"]
    )

    if drop_initial_missing:
        work = work.dropna(
            subset=["lag_1_window", "lag_2_window", "lag_3_window", "rolling_mean_3"]
        ).reset_index(drop=True)
    else:
        for col in ("lag_1_window", "lag_2_window", "lag_3_window", "rolling_mean_3", "lag_same_window_prev_day"):
            work[col] = work[col].fillna(0.0)

    return work
