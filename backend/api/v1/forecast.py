"""Passenger Demand Forecasting API endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse
from backend.schemas.forecast import (
    DemandForecastResponse,
    ModelVersionOut,
    TrainForecastRequest,
    TrainForecastResponse,
    WeatherCode,
)
from backend.services.forecast_service import ForecastService

router = APIRouter(prefix="/forecast", tags=["Demand Forecasting"])


@router.post(
    "/train",
    response_model=TrainForecastResponse,
    summary="Train & evaluate Scikit-learn demand forecasting models",
)
def train_demand_model(
    payload: TrainForecastRequest = TrainForecastRequest(),
    db: Session = Depends(get_db),
) -> TrainForecastResponse:
    """Trains regression models on historical demand with temporal holdout evaluation (MAE, RMSE, MAPE, R2) and saves the winning joblib model."""
    return ForecastService(db).train(payload)


@router.get(
    "/models",
    response_model=list[ModelVersionOut],
    summary="List saved demand forecasting model versions",
)
def list_forecast_models(db: Session = Depends(get_db)) -> list[ModelVersionOut]:
    return ForecastService(db).list_models()


@router.post(
    "/models/{model_id}/activate",
    response_model=ModelVersionOut,
    responses={404: {"model": ErrorResponse}},
    summary="Activate a saved demand forecasting model",
)
def activate_forecast_model(model_id: int, db: Session = Depends(get_db)) -> ModelVersionOut:
    return ForecastService(db).activate_model(model_id)


@router.get(
    "/demand",
    response_model=DemandForecastResponse,
    summary="Predict passenger demand for next time intervals & compare actual vs predicted",
)
def predict_demand(
    route_code: str | None = Query(None, description="Optional route filter (e.g. R1)"),
    stop_code: str | None = Query(None, description="Optional stop filter (e.g. ST-MAJ)"),
    target_date: date | None = Query(None, description="Target date (defaults to next day after history)"),
    start_window_min: int = Query(360, ge=0, lt=1440, description="Start window in minutes since midnight (360 = 06:00)"),
    horizon_intervals: int = Query(16, ge=1, le=48, description="Number of 30-min intervals to predict ahead"),
    weather_code: WeatherCode = Query("clear"),
    temperature_c: float = Query(26.0, ge=-20.0, le=60.0),
    rainfall_mm: float = Query(0.0, ge=0.0, le=500.0),
    is_holiday: bool = Query(False),
    event_intensity: float = Query(0.0, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
) -> DemandForecastResponse:
    """Returns recursive multi-step predictions for the next `horizon_intervals` 30-min intervals, P10/P90 uncertainty bands, and held-out Actual vs Predicted comparison."""
    return ForecastService(db).predict(
        route_code=route_code,
        stop_code=stop_code,
        target_date=target_date,
        start_window_min=start_window_min,
        horizon_intervals=horizon_intervals,
        weather_code=weather_code,
        temperature_c=temperature_c,
        rainfall_mm=rainfall_mm,
        is_holiday=is_holiday,
        event_intensity=event_intensity,
    )
