"""Unit & integration tests for the Scikit-learn Demand Forecasting module."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from ml.demand_forecaster import DemandForecaster
from ml.evaluator import regression_metrics, temporal_train_test_split
from ml.features import prepare_demand_features


def _synthetic_demand_df(n_days: int = 12) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    rows = []
    for d in range(n_days):
        svc_date = f"2026-12-{d + 1:02d}"
        dow = d % 7
        is_wknd = dow >= 5
        for ws in range(360, 1200, 30):
            hour = ws / 60.0
            peak = 25.0 * np.exp(-((hour - 8.5) ** 2) / 1.5) + 20.0 * np.exp(-((hour - 18.0) ** 2) / 2.0)
            for rc, sc, zone, base in [
                ("R1", "ST-MAJ", "transit_hub", 18.0),
                ("R1", "ST-MGR", "commercial", 12.0),
            ]:
                mu = (base + peak) * (0.7 if is_wknd else 1.0)
                boardings = max(1.0, float(rng.poisson(mu)))
                rows.append(
                    {
                        "service_date": svc_date,
                        "day_of_week": dow,
                        "window_start_min": ws,
                        "route_code": rc,
                        "stop_code": sc,
                        "zone_type": zone,
                        "boardings": boardings,
                        "weather_code": "clear",
                        "temperature_c": 26.0,
                        "rainfall_mm": 0.0,
                        "is_holiday": False,
                        "event_intensity": 0.0,
                        "data_source": "synthetic",
                    }
                )
    return pd.DataFrame(rows)


def test_causal_lag_features_no_future_leakage():
    df = _synthetic_demand_df(5)
    feat1 = prepare_demand_features(df, drop_initial_missing=True)

    # Tamper with the last day's boardings
    tampered = df.copy()
    last_date = tampered["service_date"].max()
    tampered.loc[tampered["service_date"] == last_date, "boardings"] += 999.0
    feat2 = prepare_demand_features(tampered, drop_initial_missing=True)

    early1 = feat1[feat1["service_date"] < last_date].reset_index(drop=True)
    early2 = feat2[feat2["service_date"] < last_date].reset_index(drop=True)
    pd.testing.assert_frame_equal(early1, early2)


def test_temporal_split_has_no_date_overlap():
    df = _synthetic_demand_df(10)
    train_df, test_df = temporal_train_test_split(df, test_frac=0.2)
    assert set(train_df["service_date"]).isdisjoint(set(test_df["service_date"]))
    assert train_df["service_date"].max() < test_df["service_date"].min()


def test_forecaster_trains_evaluates_and_saves(tmp_path):
    df = _synthetic_demand_df(14)
    model = DemandForecaster.train(df, algorithm="auto", test_frac=0.2, random_state=42)

    assert model.metrics["mae"] >= 0.0
    assert model.metrics["rmse"] >= model.metrics["mae"]
    assert len(model.benchmark_comparison) == 4  # baseline_mean + ridge + random_forest + hist_gbr
    assert len(model.holdout_actual_vs_pred) == model.n_test_rows

    # Save & load roundtrip
    saved_path = model.save(tmp_path / "demand.joblib")
    loaded = DemandForecaster.load(saved_path)
    preds = loaded.predict_next_intervals(
        df,
        target_date=date(2026, 12, 15),
        start_window_min=480,
        horizon_intervals=6,
    )
    assert len(preds) == 12  # 2 (route, stop) pairs * 6 intervals
    assert all(p["p10_boardings"] <= p["predicted_boardings"] <= p["p90_boardings"] for p in preds)


def test_regression_metrics_exact():
    m = regression_metrics([10.0, 20.0], [12.0, 18.0])
    assert m["mae"] == 2.0
    assert m["rmse"] == 2.0


def test_forecast_api_endpoints(client):
    train_resp = client.post("/api/v1/forecast/train", json={"algorithm": "ridge", "test_frac": 0.2})
    assert train_resp.status_code == 200, train_resp.text
    tbody = train_resp.json()
    assert tbody["model"]["algorithm"] == "ridge"
    assert tbody["model"]["metrics"]["rmse"] >= 0.0
    assert len(tbody["benchmarks"]) == 2  # baseline_mean + ridge

    models_resp = client.get("/api/v1/forecast/models")
    assert models_resp.status_code == 200
    assert len(models_resp.json()) >= 1

    pred_resp = client.get("/api/v1/forecast/demand?route_code=R1&horizon_intervals=4")
    assert pred_resp.status_code == 200, pred_resp.text
    pbody = pred_resp.json()
    assert pbody["horizon_intervals"] == 4
    assert len(pbody["predictions"]) > 0
    assert len(pbody["actual_vs_predicted"]) > 0
