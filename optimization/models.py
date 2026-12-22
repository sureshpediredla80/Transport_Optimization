"""Typed data contracts for the OR-Tools Dynamic Fleet Allocation engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RouteInput:
    route_id: int
    route_code: str
    name: str
    total_distance_km: float
    total_duration_min: float
    is_circular: bool
    min_headway_min: int
    max_headway_min: int
    target_load_factor: float
    predicted_demand_pax: float
    existing_bus_codes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class BusInput:
    bus_id: int
    bus_code: str
    vehicle_type: str
    capacity: int
    seated_capacity: int
    status: str
    allowed_route_codes: list[str]
    operating_cost_per_km: float
    co2_g_per_km: float
    max_range_km: float


@dataclass(frozen=True)
class SolverWeights:
    overcrowding: float = 10.0
    waiting_time: float = 6.0
    operational_cost: float = 0.15
    shortfall: float = 3.0


@dataclass
class RouteAllocationSummary:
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


@dataclass
class FleetAllocationResult:
    status: str  # "optimal" | "feasible" | "fallback_greedy" | "infeasible"
    used_fallback: bool
    fallback_reason: str | None
    solve_time_sec: float
    total_available_buses: int
    total_allocated_buses: int
    existing_metrics: dict[str, float]
    optimized_metrics: dict[str, float]
    comparison: list[dict[str, Any]]
    route_allocations: list[RouteAllocationSummary]
    bus_assignments: dict[str, str | None]  # bus_code -> route_code | None
    validation: dict[str, Any]
