"""Pydantic schemas for Interactive Public Transport Demand Simulation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

PeakPeriod = Literal["morning_peak", "afternoon_peak", "evening_peak", "off_peak"]


class SimulationRunRequest(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    peak_period: PeakPeriod = Field(default="morning_peak")
    global_demand_multiplier: float = Field(default=1.0, ge=0.0, le=5.0)
    route_demand_multipliers: dict[str, float] = Field(
        default_factory=dict,
        description="Per-route demand multiplier overrides, e.g. {'R1': 1.6}",
    )
    custom_route_demand: dict[str, float] = Field(
        default_factory=dict,
        description="Direct simulated passenger demand overrides per route, e.g. {'R1': 240}",
    )
    available_bus_count: int | None = Field(
        default=None,
        ge=0,
        le=200,
        description="Operator override for total available buses (null = use DB fleet)",
    )
    unavailable_bus_codes: list[str] = Field(
        default_factory=list,
        description="Bus codes marked unavailable for this simulation",
    )
    trigger_reallocation: bool = Field(
        default=True,
        description="Whether to trigger OR-Tools dynamic fleet reallocation and compare results",
    )
    seed: int = Field(default=42, ge=0)
    save_session: bool = Field(default=True)


class SimulationRouteSnapshot(BaseModel):
    route_id: int
    route_code: str
    route_name: str
    actual_historical_avg_pax: float
    simulated_demand_pax: float
    allocated_buses: int
    bus_codes: list[str]
    total_capacity: int
    boarded_pax: float
    unmet_demand_pax: float
    bus_utilization_pct: float
    load_factor: float
    headway_min: float
    est_wait_min: float
    operational_cost: float
    overcrowded: bool


class SimulationAllocationBlock(BaseModel):
    summary: dict[str, Any]
    routes: list[SimulationRouteSnapshot]
    alerts: list[dict[str, Any]]


class SimulationRunResponse(BaseModel):
    session_id: int | None = None
    is_simulated: bool = True
    data_classification: str = "SIMULATED_SCENARIO"
    ground_truth_note: str
    peak_period: str
    peak_label: str
    peak_demand_factor: float
    congestion_factor: float
    seed: int
    total_available_buses: int
    fleet_notes: list[str]
    overcrowded_routes_detected: list[dict[str, Any]]
    original_allocation: SimulationAllocationBlock
    optimized_allocation: SimulationAllocationBlock | None = None
    comparison: list[dict[str, Any]]
    reallocation: dict[str, Any]


class SimulationSessionSummary(BaseModel):
    id: int
    name: str
    peak_period: str
    seed: int
    is_simulated: bool = True
    created_at: datetime
