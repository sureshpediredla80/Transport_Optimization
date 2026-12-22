"""Pydantic schemas for Fleet Allocation / Optimization runs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AllocationAction = Literal[
    "add_trip",
    "assign_bus",
    "swap_bus",
    "retime",
    "reassign_route",
    "cancel_trip",
    "fleet_sizing",
]
SolverType = Literal["ortools_cpsat", "greedy_ref", "baseline"]


class AllocationItemCreate(BaseModel):
    action_type: AllocationAction = Field(default="fleet_sizing")
    trip_code: str | None = None
    bus_id: int | None = None
    from_route_id: int | None = None
    to_route_id: int | None = None
    departure_min: float | None = Field(default=None, ge=0.0)
    prev_departure_min: float | None = Field(default=None, ge=0.0)
    allocated_buses: int | None = Field(default=None, ge=0)
    headway_min: float | None = Field(default=None, gt=0.0)
    time_block: str | None = Field(default=None, max_length=32)
    reason: str = Field(default="")
    tradeoff: str = Field(default="")
    constraints_ok: bool = Field(default=True)


class AllocationItemOut(BaseModel):
    id: int
    action_type: str
    trip_code: str | None
    bus_id: int | None
    bus_code: str | None = None
    from_route_id: int | None
    from_route_code: str | None = None
    to_route_id: int | None
    to_route_code: str | None = None
    departure_min: float | None
    departure_label: str | None = None
    prev_departure_min: float | None
    allocated_buses: int | None
    headway_min: float | None
    time_block: str | None
    reason: str
    tradeoff: str
    constraints_ok: bool


class FleetAllocationRunCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=128, examples=["Morning Peak Reallocation"])
    scenario_id: int | None = None
    target_date: str | None = Field(default=None, examples=["2026-12-22"])
    solver_type: SolverType = Field(default="ortools_cpsat")
    objective_weights: dict[str, float] = Field(default_factory=dict)
    explanation_summary: str = Field(default="")
    allocations: list[AllocationItemCreate] = Field(default_factory=list)


class FleetAllocationRunOut(BaseModel):
    id: int
    name: str
    scenario_id: int | None
    target_date: str | None
    solver_type: str
    status: str
    objective_weights: dict[str, Any]
    objective_baseline: float | None
    objective_optimized: float | None
    baseline_metrics: dict[str, Any]
    optimized_metrics: dict[str, Any]
    comparison: list[dict[str, Any]]
    validation: dict[str, Any]
    explanation_summary: str
    solve_time_sec: float
    is_applied: bool
    allocation_count: int
    created_at: datetime


class FleetAllocationRunDetailOut(FleetAllocationRunOut):
    allocations: list[AllocationItemOut] = Field(default_factory=list)
