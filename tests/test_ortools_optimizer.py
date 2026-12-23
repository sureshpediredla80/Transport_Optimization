"""Tests for Google OR-Tools Dynamic Fleet Allocation & fallback strategy."""

from __future__ import annotations

from optimization.fleet_solver import solve_dynamic_fleet_allocation
from optimization.models import BusInput, RouteInput


def _sample_routes(r1_demand: float = 160.0, r2_demand: float = 90.0, r3_demand: float = 40.0) -> list[RouteInput]:
    return [
        RouteInput(
            route_id=1,
            route_code="R1",
            name="Corridor 1",
            total_distance_km=18.0,
            total_duration_min=40.0,
            is_circular=False,
            min_headway_min=6,
            max_headway_min=20,
            target_load_factor=0.85,
            predicted_demand_pax=r1_demand,
            existing_bus_codes=["B1"],
        ),
        RouteInput(
            route_id=2,
            route_code="R2",
            name="Corridor 2",
            total_distance_km=14.0,
            total_duration_min=32.0,
            is_circular=False,
            min_headway_min=6,
            max_headway_min=20,
            target_load_factor=0.85,
            predicted_demand_pax=r2_demand,
            existing_bus_codes=["B2"],
        ),
        RouteInput(
            route_id=3,
            route_code="R3",
            name="Feeder 3",
            total_distance_km=10.0,
            total_duration_min=24.0,
            is_circular=True,
            min_headway_min=8,
            max_headway_min=25,
            target_load_factor=0.85,
            predicted_demand_pax=r3_demand,
            existing_bus_codes=["B3"],
        ),
    ]


def _sample_buses() -> list[BusInput]:
    return [
        BusInput(1, "B1", "standard", 50, 36, "active", ["R1", "R2"], 46.0, 850.0, 350.0),
        BusInput(2, "B2", "standard", 50, 36, "active", ["R1", "R2", "R3"], 46.0, 850.0, 350.0),
        BusInput(3, "B3", "minibus", 24, 18, "active", ["R2", "R3"], 24.0, 480.0, 280.0),
        BusInput(4, "B4", "ev_bus", 40, 30, "active", ["R1", "R2", "R3"], 28.0, 45.0, 220.0),
        BusInput(5, "B5", "ev_bus", 40, 30, "reserve", ["R1", "R3"], 28.0, 45.0, 220.0),
        BusInput(6, "B6", "standard", 50, 36, "maintenance", ["R1", "R2"], 46.0, 850.0, 350.0),
    ]


def test_ortools_normal_allocation_no_double_booking():
    routes = _sample_routes()
    buses = _sample_buses()
    res = solve_dynamic_fleet_allocation(routes, buses)

    assert res.status in ("optimal", "feasible")
    assert not res.used_fallback
    assert res.validation["feasible"] is True
    assert res.validation["checks"]["single_route_per_bus"] is True
    assert res.total_allocated_buses <= res.total_available_buses
    # Maintenance bus B6 must not be assigned
    assert res.bus_assignments["B6"] is None
    # Unmet demand & avg wait should improve vs 1-bus-per-route baseline
    assert res.optimized_metrics["unmet_demand_pax"] < res.existing_metrics["unmet_demand_pax"]
    assert res.optimized_metrics["avg_wait_min"] < res.existing_metrics["avg_wait_min"]


def test_ortools_adapts_to_surge_scenario():
    routes = _sample_routes(r1_demand=260.0, r2_demand=50.0, r3_demand=30.0)
    buses = _sample_buses()
    res = solve_dynamic_fleet_allocation(routes, buses)

    assert res.validation["feasible"] is True
    by_route = {r.route_code: r for r in res.route_allocations}
    # High-demand R1 should get more capacity than R3
    assert by_route["R1"].optimized_capacity > by_route["R3"].optimized_capacity


def test_infeasible_cp_sat_triggers_greedy_fallback():
    # 3 routes each needing >=1 bus, but only 2 available buses -> CP-SAT is infeasible -> fallback
    routes = _sample_routes()
    buses = _sample_buses()[:2]
    res = solve_dynamic_fleet_allocation(routes, buses, min_buses_per_active_route=1)

    assert res.status == "fallback_greedy"
    assert res.used_fallback is True
    assert res.fallback_reason is not None
    assert res.validation["checks"]["single_route_per_bus"] is True
    assert res.total_allocated_buses == 2


def test_optimize_fleet_api_scenarios(client):
    # Train quick model first
    client.post("/api/v1/forecast/train", json={"algorithm": "ridge", "test_frac": 0.2})

    # Normal morning peak
    r1 = client.post(
        "/api/v1/optimize/fleet",
        json={"window_start_min": 480, "demand_multiplier": {"*": 1.0}},
    )
    assert r1.status_code == 200, r1.text
    b1 = r1.json()
    assert b1["status"] in ("optimal", "feasible")
    assert b1["validation"]["feasible"] is True
    assert len(b1["route_allocations"]) == 205
    assert b1["run_id"] is not None

    # Peak surge + breakdown scenario
    r2 = client.post(
        "/api/v1/optimize/fleet",
        json={
            "window_start_min": 480,
            "demand_multiplier": {"R1": 2.2, "R2": 1.6},
            "unavailable_bus_codes": ["BUS-STD-01", "BUS-EV-01"],
        },
    )
    assert r2.status_code == 200, r2.text
    b2 = r2.json()
    assert b2["bus_assignments"]["BUS-STD-01"] is None
    assert b2["bus_assignments"]["BUS-EV-01"] is None
    assert b2["validation"]["feasible"] is True

    # Apply optimization run
    app_resp = client.post(f"/api/v1/optimize/runs/{b2['run_id']}/apply")
    assert app_resp.status_code == 200
    assert app_resp.json()["is_applied"] is True
