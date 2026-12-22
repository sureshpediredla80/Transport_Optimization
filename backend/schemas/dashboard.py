"""Pydantic schemas for Dashboard statistics, Alerts, Scenarios, and Map topology."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AlertOut(BaseModel):
    id: int
    run_id: int | None
    severity: str
    alert_type: str
    route_id: int | None
    route_code: str | None = None
    stop_id: int | None
    stop_code: str | None = None
    bus_id: int | None
    bus_code: str | None = None
    metric_value: float
    message: str
    is_resolved: bool
    created_at: datetime


class ScenarioOut(BaseModel):
    id: int
    name: str
    description: str
    config: dict[str, Any]
    is_builtin: bool
    created_at: datetime


class FleetTypeBreakdown(BaseModel):
    vehicle_type: str
    count: int
    total_capacity: int


class FleetStatusBreakdown(BaseModel):
    status: str
    count: int


class RouteLoadSnapshot(BaseModel):
    route_id: int
    route_code: str
    route_name: str
    color_hex: str
    assigned_buses: int
    total_trips: int
    avg_daily_boardings: float
    peak_window_boardings: float
    estimated_load_pct: float


class DashboardStatsResponse(BaseModel):
    total_buses: int
    active_buses: int
    maintenance_buses: int
    breakdown_buses: int
    reserve_buses: int
    total_fleet_capacity: int
    total_routes: int
    active_routes: int
    total_stops: int
    total_scheduled_trips: int
    demand_records: int
    avg_daily_passengers: float
    latest_date_passengers: float
    peak_hour_label: str
    peak_route_code: str | None
    active_alerts_total: int
    high_severity_alerts: int
    medium_severity_alerts: int
    low_severity_alerts: int
    latest_allocation_run_id: int | None
    latest_allocation_status: str | None
    fleet_by_status: list[FleetStatusBreakdown]
    fleet_by_type: list[FleetTypeBreakdown]
    route_snapshots: list[RouteLoadSnapshot]
    hourly_demand: list[dict[str, Any]]
    recent_alerts: list[AlertOut]
    warnings: list[str] = Field(default_factory=list)


class MapStopNode(BaseModel):
    id: int
    stop_code: str
    name: str
    latitude: float
    longitude: float
    zone_type: str
    is_depot: bool
    avg_daily_boardings: float


class MapRoutePath(BaseModel):
    id: int
    route_code: str
    name: str
    color_hex: str
    is_circular: bool
    total_distance_km: float
    total_duration_min: float
    stops: list[MapStopNode]


class MapTopologyResponse(BaseModel):
    center: list[float]
    stops: list[MapStopNode]
    routes: list[MapRoutePath]
