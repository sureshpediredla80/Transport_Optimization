"""Pydantic schemas for Google OR-Tools Dynamic Fleet Allocation."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class OptimizeWeightsIn(BaseModel):
    overcrowding: float = Field(default=10.0, ge=0.0, le=100.0)
    waiting_time: float = Field(default=6.0, ge=0.0, le=100.0)
    operational_cost: float = Field(default=0.15, ge=0.0, le=10.0)
    shortfall: float = Field(default=3.0, ge=0.0, le=100.0)


class OptimizeFleetRequest(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    target_date: date | None = Field(default=None, description="Target service date (defaults to next day)")
    window_start_min: int = Field(
        default=480,
        ge=0,
        lt=1440,
        description="Target 30-min demand window start (480 = 08:00 AM)",
    )
    scenario_id: int | None = Field(default=None, description="Optional saved scenario ID")
    demand_multiplier: dict[str, float] = Field(
        default_factory=dict,
        description="Optional route or wildcard demand multipliers, e.g. {'*': 1.4, 'R1': 1.8}",
    )
    unavailable_bus_codes: list[str] = Field(
        default_factory=list,
        description="Optional bus codes temporarily out of service",
    )
    time_limit_sec: float = Field(default=10.0, gt=0.5, le=60.0)
    min_buses_per_active_route: int = Field(default=1, ge=0, le=5)
    weights: OptimizeWeightsIn = Field(default_factory=OptimizeWeightsIn)
    save_run: bool = Field(default=True)


class RouteAllocationOut(BaseModel):
    route_id: int
    route_code: str
    route_name: str
    predicted_demand_pax: float
    required_buses_est: int
    existing_buses: int
    existing_bus_codes: list[str]
    existing_capacity: int
    existing_load_factor: float
    existing_avg_wait_min: float
    existing_unmet_pax: float
    optimized_buses: int
    optimized_bus_codes: list[str]
    optimized_capacity: int
    optimized_load_factor: float
    optimized_avg_wait_min: float
    optimized_unmet_pax: float
    headway_min: float
    operational_cost: float
    reason: str
    tradeoff: str


class OptimizeFleetResponse(BaseModel):
    run_id: int | None
    status: str
    used_fallback: bool
    fallback_reason: str | None
    solve_time_sec: float
    target_date: str
    window_start_min: int
    window_label: str
    total_available_buses: int
    total_allocated_buses: int
    existing_metrics: dict[str, float]
    optimized_metrics: dict[str, float]
    comparison: list[dict[str, Any]]
    route_allocations: list[RouteAllocationOut]
    bus_assignments: dict[str, str | None]
    validation: dict[str, Any]
