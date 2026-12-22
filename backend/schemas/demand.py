"""Pydantic schemas for passenger demand data & aggregations."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

WeatherCode = Literal["clear", "rain", "heavy_rain", "fog", "heat"]


class DemandRecordCreate(BaseModel):
    service_date: date = Field(..., examples=["2026-12-22"])
    window_start_min: int = Field(..., ge=0, lt=1440, examples=[480])
    window_width_min: int = Field(default=30, gt=0, le=180)
    route_code: str = Field(..., min_length=1, max_length=32, examples=["R1"])
    stop_code: str = Field(..., min_length=1, max_length=32, examples=["ST-MAJ"])
    boardings: float = Field(..., ge=0.0, examples=[42.0])
    alightings: float = Field(default=0.0, ge=0.0, examples=[10.0])
    weather_code: WeatherCode = Field(default="clear")
    temperature_c: float = Field(default=26.0, ge=-20.0, le=60.0)
    rainfall_mm: float = Field(default=0.0, ge=0.0, le=500.0)
    is_holiday: bool = Field(default=False)
    event_intensity: float = Field(default=0.0, ge=0.0, le=1.0)
    data_source: str = Field(default="uploaded", max_length=24)


class DemandBulkCreate(BaseModel):
    records: list[DemandRecordCreate] = Field(..., min_length=1, max_length=5000)


class DemandRecordOut(BaseModel):
    id: int
    timestamp_iso: str
    service_date: str
    day_of_week: int
    window_start_min: int
    window_label: str
    window_width_min: int
    route_id: int
    route_code: str
    stop_id: int
    stop_code: str
    stop_name: str
    boardings: float
    alightings: float
    weather_code: str
    temperature_c: float
    rainfall_mm: float
    is_holiday: bool
    event_intensity: float
    data_source: str


class DemandListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[DemandRecordOut]


class HourlyDemandPoint(BaseModel):
    hour: int
    hour_label: str
    avg_boardings: float
    total_boardings: float
    avg_alightings: float


class RouteDemandSummary(BaseModel):
    route_id: int
    route_code: str
    route_name: str
    total_boardings: float
    avg_window_boardings: float
    peak_window_boardings: float
    color_hex: str


class StopDemandSummary(BaseModel):
    stop_id: int
    stop_code: str
    stop_name: str
    zone_type: str
    latitude: float
    longitude: float
    total_boardings: float
    avg_window_boardings: float


class DemandSummaryResponse(BaseModel):
    total_records: int
    date_range_start: str | None
    date_range_end: str | None
    total_boardings: float
    avg_daily_boardings: float
    peak_hour: int | None
    peak_hour_label: str
    hourly_profile: list[HourlyDemandPoint]
    by_route: list[RouteDemandSummary]
    top_stops: list[StopDemandSummary]
