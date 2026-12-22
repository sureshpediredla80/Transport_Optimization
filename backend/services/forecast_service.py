"""Service layer bridging FastAPI endpoints and ml.demand_forecaster."""

from __future__ import annotations

import json
import threading
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from backend.db.schema import ModelVersion
from backend.repositories.model_repo import ModelRepository
from backend.schemas.forecast import (
    ActualVsPredictedPoint,
    DemandForecastResponse,
    ForecastPredictionPoint,
    ModelBenchmarkRow,
    ModelMetricsOut,
    ModelVersionOut,
    TrainForecastRequest,
    TrainForecastResponse,
)
from core.config import PROJECT_ROOT
from core.exceptions import NotFoundError
from ml.demand_forecaster import DemandForecaster
from ml.train_demand import load_demand_dataframe, train_and_register

_TRAIN_LOCK = threading.Lock()


def _to_model_out(mv: ModelVersion) -> ModelVersionOut:
    raw_metrics = json.loads(mv.metrics_json or "{}")
    return ModelVersionOut(
        id=mv.id,
        model_name=mv.model_name,
        model_type=mv.model_type,
        algorithm=mv.algorithm,
        artifact_path=mv.artifact_path,
        data_source_summary=mv.data_source_summary,
        n_train_rows=mv.n_train_rows,
        n_test_rows=mv.n_test_rows,
        metrics=ModelMetricsOut(
            mae=float(raw_metrics.get("mae", 0.0)),
            rmse=float(raw_metrics.get("rmse", 0.0)),
            mape=float(raw_metrics.get("mape", 0.0)),
            r2=float(raw_metrics.get("r2", 0.0)),
            n_samples=int(raw_metrics.get("n_samples", 0)),
        ),
        is_active=mv.is_active,
        trained_at=mv.trained_at,
    )


class ForecastService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ModelRepository(db)

    def _resolve_artifact_path(self, mv: ModelVersion) -> Path:
        p = Path(mv.artifact_path)
        return p if p.is_absolute() else PROJECT_ROOT / p

    def _get_or_train_active(self) -> tuple[DemandForecaster, ModelVersion]:
        mv = self.repo.get_active_model("demand")
        if mv is not None:
            path = self._resolve_artifact_path(mv)
            if path.is_file():
                return DemandForecaster.load(path), mv

        with _TRAIN_LOCK:
            mv = self.repo.get_active_model("demand")
            if mv is not None and self._resolve_artifact_path(mv).is_file():
                return DemandForecaster.load(self._resolve_artifact_path(mv)), mv
            return train_and_register(self.db, algorithm="auto")

    def train(self, payload: TrainForecastRequest) -> TrainForecastResponse:
        with _TRAIN_LOCK:
            forecaster, mv = train_and_register(
                self.db,
                algorithm=payload.algorithm,
                test_frac=payload.test_frac,
                random_state=payload.random_state,
            )
        return TrainForecastResponse(
            model=_to_model_out(mv),
            benchmarks=[ModelBenchmarkRow(**b) for b in forecaster.benchmark_comparison],
            feature_importances=forecaster.feature_importances,
            sample_actual_vs_predicted=forecaster.holdout_actual_vs_pred[:120],
        )

    def list_models(self) -> list[ModelVersionOut]:
        return [_to_model_out(mv) for mv in self.repo.list_models("demand")]

    def activate_model(self, model_id: int) -> ModelVersionOut:
        mv = self.repo.get_model(model_id)
        if mv is None:
            raise NotFoundError(f"Model version {model_id} not found")
        return _to_model_out(self.repo.activate_model(mv))

    def predict(
        self,
        *,
        route_code: str | None = None,
        stop_code: str | None = None,
        target_date: date | None = None,
        start_window_min: int = 360,
        horizon_intervals: int = 16,
        weather_code: str = "clear",
        temperature_c: float = 26.0,
        rainfall_mm: float = 0.0,
        is_holiday: bool = False,
        event_intensity: float = 0.0,
    ) -> DemandForecastResponse:
        forecaster, mv = self._get_or_train_active()
        history_df = load_demand_dataframe(self.db)

        if target_date is None:
            if not history_df.empty:
                max_d = date.fromisoformat(str(history_df["service_date"].max()))
                target_date = max_d + timedelta(days=1)
            else:
                target_date = date.today() + timedelta(days=1)

        preds = forecaster.predict_next_intervals(
            history_df,
            target_date=target_date,
            start_window_min=start_window_min,
            horizon_intervals=horizon_intervals,
            weather_code=weather_code,
            temperature_c=temperature_c,
            rainfall_mm=rainfall_mm,
            is_holiday=is_holiday,
            event_intensity=event_intensity,
            route_code=route_code,
            stop_code=stop_code,
        )

        avp = forecaster.holdout_actual_vs_pred
        if route_code:
            rc = route_code.strip().upper()
            avp = [r for r in avp if r["route_code"] == rc]
        if stop_code:
            sc = stop_code.strip().upper()
            avp = [r for r in avp if r["stop_code"] == sc]

        return DemandForecastResponse(
            model=_to_model_out(mv),
            data_source_summary=mv.data_source_summary,
            horizon_intervals=horizon_intervals,
            predictions=[ForecastPredictionPoint(**p) for p in preds],
            actual_vs_predicted=[ActualVsPredictedPoint(**r) for r in avp[:250]],
            feature_importances=forecaster.feature_importances,
            benchmarks=[ModelBenchmarkRow(**b) for b in forecaster.benchmark_comparison],
        )
