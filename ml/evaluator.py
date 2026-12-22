"""Evaluation metrics and strict temporal train/test splitting."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def regression_metrics(y_true: np.ndarray | list[float], y_pred: np.ndarray | list[float]) -> dict[str, float]:
    """Compute honest MAE, RMSE, MAPE, and R2 on held-out predictions."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if len(yt) == 0:
        return {"mae": 0.0, "rmse": 0.0, "mape": 0.0, "r2": 0.0, "n_samples": 0}

    mae = float(mean_absolute_error(yt, yp))
    rmse = float(math.sqrt(mean_squared_error(yt, yp)))
    r2 = float(r2_score(yt, yp)) if len(yt) >= 2 and np.var(yt) > 1e-12 else 0.0
    nonzero = yt > 1e-6
    mape = float(np.mean(np.abs((yt[nonzero] - yp[nonzero]) / yt[nonzero])) * 100.0) if nonzero.any() else 0.0

    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape": round(mape, 2),
        "r2": round(r2, 4),
        "n_samples": int(len(yt)),
    }


def temporal_train_test_split(
    df: pd.DataFrame,
    test_frac: float = 0.2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split strictly by sorted unique `service_date` (earliest -> train, latest -> test)."""
    dates = sorted(df["service_date"].unique())
    if len(dates) < 2:
        raise ValueError(f"Need at least 2 distinct service_dates for temporal split; got {len(dates)}")
    n_test = max(1, int(round(len(dates) * test_frac)))
    n_test = min(n_test, len(dates) - 1)
    cutoff_idx = len(dates) - n_test
    train_dates = set(dates[:cutoff_idx])
    test_dates = set(dates[cutoff_idx:])
    return (
        df[df["service_date"].isin(train_dates)].reset_index(drop=True),
        df[df["service_date"].isin(test_dates)].reset_index(drop=True),
    )
