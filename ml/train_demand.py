"""Reproducible CLI training script for the Passenger Demand Forecasting model.

Usage:
    python -m ml.train_demand --algorithm auto --test-frac 0.2
    python -m ml.train_demand --algorithm random_forest --seed-days 30
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.schema import DemandHistory, ModelVersion, Route, Stop
from backend.db.seed import seed_database
from backend.db.session import SessionLocal, init_db
from core.config import get_settings
from ml.demand_forecaster import SUPPORTED_ALGORITHMS, DemandForecaster


def load_demand_dataframe(db: Session) -> pd.DataFrame:
    """Load joined historical demand records from SQLite into a DataFrame."""
    stmt = (
        select(
            DemandHistory.service_date,
            DemandHistory.day_of_week,
            DemandHistory.window_start_min,
            Route.route_code,
            Stop.stop_code,
            Stop.zone_type,
            DemandHistory.boardings,
            DemandHistory.alightings,
            DemandHistory.weather_code,
            DemandHistory.temperature_c,
            DemandHistory.rainfall_mm,
            DemandHistory.is_holiday,
            DemandHistory.event_intensity,
            DemandHistory.data_source,
        )
        .join(Route, Route.id == DemandHistory.route_id)
        .join(Stop, Stop.id == DemandHistory.stop_id)
    )
    rows = db.execute(stmt).all()
    cols = [
        "service_date",
        "day_of_week",
        "window_start_min",
        "route_code",
        "stop_code",
        "zone_type",
        "boardings",
        "alightings",
        "weather_code",
        "temperature_c",
        "rainfall_mm",
        "is_holiday",
        "event_intensity",
        "data_source",
    ]
    return pd.DataFrame(rows, columns=cols)


def train_and_register(
    db: Session,
    *,
    algorithm: str = "auto",
    test_frac: float = 0.2,
    random_state: int = 42,
) -> tuple[DemandForecaster, ModelVersion]:
    """Train DemandForecaster from SQLite, save joblib artifact, and register in model_versions."""
    settings = get_settings()
    df = load_demand_dataframe(db)
    if df.empty:
        seed_database(db, reset=False, days=30)
        df = load_demand_dataframe(db)

    forecaster = DemandForecaster.train(
        df,
        algorithm=algorithm,
        test_frac=test_frac,
        random_state=random_state,
    )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"demand_{forecaster.algorithm}_{ts}.joblib"
    artifact_abs = settings.resolved_model_dir / filename
    forecaster.save(artifact_abs)
    artifact_rel = (
        Path("models") / filename
        if settings.resolved_model_dir == (settings.resolved_model_dir.parent / "models")
        else artifact_abs
    )

    # Mark previous active demand models inactive
    for prev in db.scalars(
        select(ModelVersion).where(ModelVersion.model_type == "demand", ModelVersion.is_active.is_(True))
    ).all():
        prev.is_active = False

    mv = ModelVersion(
        model_name=f"demand-{forecaster.algorithm}",
        model_type="demand",
        algorithm=forecaster.algorithm,
        artifact_path=artifact_rel.as_posix(),
        feature_list_json=json.dumps(
            [
                "route_code",
                "stop_code",
                "zone_type",
                "weather_code",
                "hour",
                "day_of_week",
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
        ),
        metrics_json=json.dumps(forecaster.metrics),
        data_source_summary=forecaster.data_source_summary,
        n_train_rows=forecaster.n_train_rows,
        n_test_rows=forecaster.n_test_rows,
        is_active=True,
    )
    db.add(mv)
    db.commit()
    db.refresh(mv)
    return forecaster, mv


def main() -> None:
    parser = argparse.ArgumentParser(description="Train SMART TRANSIT demand forecasting model.")
    parser.add_argument("--algorithm", choices=SUPPORTED_ALGORITHMS, default="auto")
    parser.add_argument("--test-frac", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seed-days", type=int, default=None, help="Optionally re-seed N synthetic days before training")
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        if args.seed_days is not None:
            seed_database(db, reset=True, days=max(7, args.seed_days), seed=args.seed)
        forecaster, mv = train_and_register(
            db,
            algorithm=args.algorithm,
            test_frac=args.test_frac,
            random_state=args.seed,
        )

    print(f"\nSaved model #{mv.id}: {mv.model_name} -> {mv.artifact_path}")
    print(f"Data source: {mv.data_source_summary} | train={mv.n_train_rows} | test={mv.n_test_rows}")
    print("\nTemporal Holdout Benchmark:")
    print(pd.DataFrame(forecaster.benchmark_comparison).to_string(index=False))


if __name__ == "__main__":
    main()
