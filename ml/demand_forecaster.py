"""Scikit-learn Passenger Demand Forecasting Engine.

Trains and evaluates multiple regression models on a strict temporal holdout:
1. `baseline_mean`  - historical mean per (route_code, stop_code, window_start_min)
2. `ridge`          - Ridge regression with OneHot + StandardScaler
3. `random_forest`  - RandomForestRegressor
4. `hist_gbr`       - HistGradientBoostingRegressor (+ P10/P90 quantile models)

Metrics (MAE, RMSE, MAPE, R2) are computed strictly on held-out future dates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from core.time_utils import format_minutes
from ml.evaluator import regression_metrics, temporal_train_test_split
from ml.features import ALL_FEATURES, CATEGORICAL_FEATURES, NUMERIC_FEATURES, add_calendar_features, prepare_demand_features

TARGET_COL = "boardings"
SUPPORTED_ALGORITHMS = ("auto", "hist_gbr", "random_forest", "ridge")


def _make_preprocessor(*, dense: bool = False) -> ColumnTransformer:
    ohe = OneHotEncoder(handle_unknown="ignore", sparse_output=not dense)
    return ColumnTransformer(
        transformers=[
            ("cat", ohe, CATEGORICAL_FEATURES),
            ("num", StandardScaler(), NUMERIC_FEATURES),
        ],
        remainder="drop",
    )


def _build_estimator(algorithm: str, random_state: int = 42) -> Pipeline:
    if algorithm == "ridge":
        return Pipeline([("prep", _make_preprocessor(dense=False)), ("reg", Ridge(alpha=2.0))])
    if algorithm == "random_forest":
        return Pipeline(
            [
                ("prep", _make_preprocessor(dense=True)),
                (
                    "reg",
                    RandomForestRegressor(
                        n_estimators=120,
                        max_depth=14,
                        min_samples_leaf=3,
                        random_state=random_state,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
    if algorithm == "hist_gbr":
        return Pipeline(
            [
                ("prep", _make_preprocessor(dense=True)),
                (
                    "reg",
                    HistGradientBoostingRegressor(
                        max_iter=200,
                        max_depth=8,
                        learning_rate=0.06,
                        min_samples_leaf=15,
                        random_state=random_state,
                    ),
                ),
            ]
        )
    raise ValueError(f"Unsupported algorithm '{algorithm}'")


class BaselineMeanModel:
    """Reference baseline matching TransitIQ's static groupby mean lookup."""

    def __init__(self) -> None:
        self.lookup: dict[tuple[str, str, int], float] = {}
        self.global_mean: float = 0.0

    def fit(self, df: pd.DataFrame) -> BaselineMeanModel:
        self.global_mean = float(df[TARGET_COL].mean()) if len(df) else 0.0
        g = df.groupby(["route_code", "stop_code", "window_start_min"])[TARGET_COL].mean()
        self.lookup = {(str(r), str(s), int(w)): float(v) for (r, s, w), v in g.items()}
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return np.array(
            [
                self.lookup.get((str(r), str(s), int(w)), self.global_mean)
                for r, s, w in zip(df["route_code"], df["stop_code"], df["window_start_min"])
            ],
            dtype=float,
        )


@dataclass
class DemandForecaster:
    algorithm: str
    pipeline: Pipeline
    p10_pipeline: Pipeline
    p90_pipeline: Pipeline
    metrics: dict[str, float]
    benchmark_comparison: list[dict[str, Any]]
    feature_importances: list[dict[str, Any]]
    holdout_actual_vs_pred: list[dict[str, Any]]
    n_train_rows: int
    n_test_rows: int
    data_source_summary: str
    trained_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def train(
        cls,
        raw_df: pd.DataFrame,
        *,
        algorithm: str = "auto",
        test_frac: float = 0.2,
        random_state: int = 42,
    ) -> DemandForecaster:
        if algorithm not in SUPPORTED_ALGORITHMS:
            raise ValueError(f"algorithm must be one of {SUPPORTED_ALGORITHMS}")
        if raw_df.empty:
            raise ValueError("Cannot train DemandForecaster on an empty dataset")

        sources = sorted({str(x) for x in raw_df.get("data_source", pd.Series(["unknown"])).unique()})
        source_summary = ",".join(sources)

        feat_df = prepare_demand_features(raw_df, drop_initial_missing=True)
        if len(feat_df) < 20:
            raise ValueError(f"Insufficient rows after feature prep ({len(feat_df)} < 20)")

        train_df, test_df = temporal_train_test_split(feat_df, test_frac=test_frac)
        X_train, y_train = train_df[ALL_FEATURES], train_df[TARGET_COL].to_numpy(dtype=float)
        X_test, y_test = test_df[ALL_FEATURES], test_df[TARGET_COL].to_numpy(dtype=float)

        # 1. Baseline comparison
        baseline = BaselineMeanModel().fit(train_df)
        base_pred = np.clip(baseline.predict(test_df), 0.0, None)
        base_metrics = regression_metrics(y_test, base_pred)

        benchmarks: list[dict[str, Any]] = [{"algorithm": "baseline_mean", **base_metrics}]
        candidates = ["ridge", "random_forest", "hist_gbr"] if algorithm == "auto" else [algorithm]

        best_algo = candidates[0]
        best_metrics: dict[str, float] | None = None
        best_test_pred: np.ndarray | None = None

        for algo in candidates:
            pipe = _build_estimator(algo, random_state=random_state)
            pipe.fit(X_train, y_train)
            pred = np.clip(pipe.predict(X_test), 0.0, None)
            m = regression_metrics(y_test, pred)
            benchmarks.append({"algorithm": algo, **m})
            if best_metrics is None or m["rmse"] < best_metrics["rmse"]:
                best_algo = algo
                best_metrics = m
                best_test_pred = pred

        assert best_metrics is not None and best_test_pred is not None

        # 2. Holdout Actual vs. Predicted sample (preserving chronological order)
        avp_df = test_df[
            ["service_date", "window_start_min", "route_code", "stop_code", TARGET_COL]
        ].copy()
        avp_df["predicted_boardings"] = np.round(best_test_pred, 2)
        avp_df["actual_boardings"] = np.round(avp_df[TARGET_COL], 2)
        avp_df["abs_error"] = np.round(np.abs(avp_df["actual_boardings"] - avp_df["predicted_boardings"]), 2)
        avp_records = [
            {
                "service_date": str(r.service_date),
                "window_start_min": int(r.window_start_min),
                "window_label": format_minutes(r.window_start_min),
                "route_code": str(r.route_code),
                "stop_code": str(r.stop_code),
                "actual_boardings": float(r.actual_boardings),
                "predicted_boardings": float(r.predicted_boardings),
                "abs_error": float(r.abs_error),
            }
            for r in avp_df.itertuples(index=False)
        ]

        # 3. Refit chosen model + P10/P90 quantile models on full dataset for future forecasting
        X_full, y_full = feat_df[ALL_FEATURES], feat_df[TARGET_COL].to_numpy(dtype=float)
        final_pipe = _build_estimator(best_algo, random_state=random_state)
        final_pipe.fit(X_full, y_full)

        p10_pipe = Pipeline(
            [
                ("prep", _make_preprocessor(dense=True)),
                (
                    "reg",
                    HistGradientBoostingRegressor(
                        loss="quantile",
                        quantile=0.10,
                        max_iter=150,
                        max_depth=7,
                        learning_rate=0.06,
                        random_state=random_state,
                    ),
                ),
            ]
        )
        p90_pipe = Pipeline(
            [
                ("prep", _make_preprocessor(dense=True)),
                (
                    "reg",
                    HistGradientBoostingRegressor(
                        loss="quantile",
                        quantile=0.90,
                        max_iter=150,
                        max_depth=7,
                        learning_rate=0.06,
                        random_state=random_state,
                    ),
                ),
            ]
        )
        p10_pipe.fit(X_full, y_full)
        p90_pipe.fit(X_full, y_full)

        importances = _extract_feature_importances(final_pipe, X_test, y_test, random_state=random_state)

        return cls(
            algorithm=best_algo,
            pipeline=final_pipe,
            p10_pipeline=p10_pipe,
            p90_pipeline=p90_pipe,
            metrics=best_metrics,
            benchmark_comparison=benchmarks,
            feature_importances=importances,
            holdout_actual_vs_pred=avp_records,
            n_train_rows=int(len(train_df)),
            n_test_rows=int(len(test_df)),
            data_source_summary=source_summary,
        )

    def predict_next_intervals(
        self,
        history_df: pd.DataFrame,
        *,
        target_date: date,
        start_window_min: int = 360,
        horizon_intervals: int = 16,
        window_width_min: int = 30,
        weather_code: str = "clear",
        temperature_c: float = 26.0,
        rainfall_mm: float = 0.0,
        is_holiday: bool = False,
        event_intensity: float = 0.0,
        route_code: str | None = None,
        stop_code: str | None = None,
    ) -> list[dict[str, Any]]:
        """Recursively predict next `horizon_intervals` 30-min windows per (route, stop).

        Uses real recent observations from `history_df` as initial lag values and carries
        forward each step's predicted boardings into subsequent lag_1/2/3 & rolling_mean_3.
        """
        df = history_df.copy()
        if route_code:
            df = df[df["route_code"] == route_code.strip().upper()]
        if stop_code:
            df = df[df["stop_code"] == stop_code.strip().upper()]
        if df.empty:
            return []

        df = df.sort_values(["route_code", "stop_code", "service_date", "window_start_min"])
        target_date_str = target_date.isoformat()
        dow = target_date.weekday()

        # Precompute latest 3 observations and same-window previous-day lookup per (route, stop)
        series_meta: list[dict[str, Any]] = []
        for (rc, sc), grp in df.groupby(["route_code", "stop_code"], sort=True):
            tail_vals = grp["boardings"].tail(3).astype(float).tolist()
            while len(tail_vals) < 3:
                tail_vals.insert(0, tail_vals[0] if tail_vals else 0.0)
            last_by_win = (
                grp.groupby("window_start_min")["boardings"].last().to_dict()
            )
            series_meta.append(
                {
                    "route_code": str(rc),
                    "stop_code": str(sc),
                    "zone_type": str(grp["zone_type"].iloc[-1]),
                    "lags": tail_vals,  # [t-3, t-2, t-1]
                    "last_by_win": {int(k): float(v) for k, v in last_by_win.items()},
                }
            )

        predictions: list[dict[str, Any]] = []
        for step in range(horizon_intervals):
            ws = start_window_min + step * window_width_min
            if ws >= 1440:
                break

            step_rows = []
            for meta in series_meta:
                lags = meta["lags"]
                l3, l2, l1 = lags[-3], lags[-2], lags[-1]
                roll3 = (l1 + l2 + l3) / 3.0
                same_prev = meta["last_by_win"].get(ws, roll3)
                step_rows.append(
                    {
                        "service_date": target_date_str,
                        "day_of_week": dow,
                        "window_start_min": ws,
                        "route_code": meta["route_code"],
                        "stop_code": meta["stop_code"],
                        "zone_type": meta["zone_type"],
                        "weather_code": weather_code,
                        "temperature_c": float(temperature_c),
                        "rainfall_mm": float(rainfall_mm),
                        "is_holiday": int(is_holiday),
                        "event_intensity": float(event_intensity),
                        "lag_1_window": l1,
                        "lag_2_window": l2,
                        "lag_3_window": l3,
                        "rolling_mean_3": roll3,
                        "lag_same_window_prev_day": same_prev,
                    }
                )

            step_df = add_calendar_features(pd.DataFrame(step_rows))
            X_step = step_df[ALL_FEATURES]
            yhat = np.clip(self.pipeline.predict(X_step), 0.0, None)
            p10 = np.clip(self.p10_pipeline.predict(X_step), 0.0, None)
            p90 = np.clip(self.p90_pipeline.predict(X_step), 0.0, None)

            for idx, meta in enumerate(series_meta):
                pred_val = float(round(yhat[idx], 2))
                lo_val = float(round(min(p10[idx], pred_val), 2))
                hi_val = float(round(max(p90[idx], pred_val), 2))
                meta["lags"].append(pred_val)
                predictions.append(
                    {
                        "target_date": target_date_str,
                        "window_start_min": ws,
                        "window_label": format_minutes(ws),
                        "route_code": meta["route_code"],
                        "stop_code": meta["stop_code"],
                        "predicted_boardings": pred_val,
                        "p10_boardings": lo_val,
                        "p90_boardings": hi_val,
                    }
                )

        return predictions

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, p)
        return p

    @classmethod
    def load(cls, path: str | Path) -> DemandForecaster:
        return joblib.load(Path(path))


def _extract_feature_importances(
    pipe: Pipeline,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    *,
    random_state: int = 42,
) -> list[dict[str, Any]]:
    """Compute human-readable feature importances (native or permutation)."""
    reg = pipe.named_steps["reg"]
    prep: ColumnTransformer = pipe.named_steps["prep"]
    names = list(prep.get_feature_names_out())

    if hasattr(reg, "feature_importances_"):
        raw_imp = np.asarray(reg.feature_importances_, dtype=float)
    elif hasattr(reg, "coef_"):
        raw_imp = np.abs(np.asarray(reg.coef_, dtype=float))
    else:
        from sklearn.inspection import permutation_importance

        sample_X = X_test.head(400)
        sample_y = y_test[: len(sample_X)]
        res = permutation_importance(pipe, sample_X, sample_y, n_repeats=3, random_state=random_state)
        grouped = [
            {"feature": col, "importance": round(float(max(0.0, imp)), 4)}
            for col, imp in zip(ALL_FEATURES, res.importances_mean)
        ]
        grouped.sort(key=lambda d: d["importance"], reverse=True)
        return grouped[:12]

    # Aggregate one-hot columns back to original feature names
    agg: dict[str, float] = {}
    for fname, val in zip(names, raw_imp):
        clean = fname.split("__", 1)[-1]
        base = next((c for c in CATEGORICAL_FEATURES if clean.startswith(c + "_")), clean)
        agg[base] = agg.get(base, 0.0) + float(val)

    total = sum(agg.values()) or 1.0
    items = [
        {"feature": k, "importance": round(v / total, 4)}
        for k, v in agg.items()
    ]
    items.sort(key=lambda d: d["importance"], reverse=True)
    return items[:12]
