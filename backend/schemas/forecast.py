"""Pydantic schemas for ML Demand Forecasting & Evaluation."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ForecastAlgorithm = Literal["auto", "hist_gbr", "random_forest", "ridge"]
WeatherCode = Literal["clear", "rain", "heavy_rain", "fog", "heat"]


class TrainForecastRequest(BaseModel):
    algorithm: ForecastAlgorithm = Field(default="auto")
    test_frac: float = Field(default=0.2, ge=0.1, le=0.4)
    random_state: int = Field(default=42, ge=0)


class ModelMetricsOut(BaseModel):
    mae: float
    rmse: float
    mape: float
    r2: float
    n_samples: int


class ModelBenchmarkRow(ModelMetricsOut):
    algorithm: str


class ModelVersionOut(BaseModel):
    id: int
    model_name: str
    model_type: str
    algorithm: str
    artifact_path: str
    data_source_summary: str
    n_train_rows: int
    n_test_rows: int
    metrics: ModelMetricsOut
    is_active: bool
    trained_at: datetime


class TrainForecastResponse(BaseModel):
    model: ModelVersionOut
    benchmarks: list[ModelBenchmarkRow]
    feature_importances: list[dict[str, Any]]
    sample_actual_vs_predicted: list[dict[str, Any]]


class ForecastPredictionPoint(BaseModel):
    target_date: str
    window_start_min: int
    window_label: str
    route_code: str
    stop_code: str
    predicted_boardings: float
    p10_boardings: float
    p90_boardings: float


class ActualVsPredictedPoint(BaseModel):
    service_date: str
    window_start_min: int
    window_label: str
    route_code: str
    stop_code: str
    actual_boardings: float
    predicted_boardings: float
    abs_error: float


class DemandForecastResponse(BaseModel):
    model: ModelVersionOut
    data_source_summary: str
    horizon_intervals: int
    predictions: list[ForecastPredictionPoint]
    actual_vs_predicted: list[ActualVsPredictedPoint]
    feature_importances: list[dict[str, Any]]
    benchmarks: list[ModelBenchmarkRow]
