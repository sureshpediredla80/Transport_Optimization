"""Tests for Interactive Public Transport Demand Simulation."""

from __future__ import annotations

from optimization.models import BusInput
from simulation.engine import PEAK_PERIODS, SimRouteSpec, run_interactive_simulation


def _sim_routes() -> list[SimRouteSpec]:
    return [
        SimRouteSpec(1, "R1", "Corridor 1", 18.0, 40.0, False, 6, 20, 0.85, 110.0, 110.0, ["B1"]),
        SimRouteSpec(2, "R2", "Corridor 2", 14.0, 32.0, False, 6, 20, 0.85, 80.0, 80.0, ["B2"]),
        SimRouteSpec(3, "R3", "Feeder 3", 10.0, 24.0, True, 8, 25, 0.85, 35.0, 35.0, ["B3"]),
    ]


def _sim_buses() -> list[BusInput]:
    return [
        BusInput(1, "B1", "standard", 50, 36, "active", ["R1", "R2"], 46.0, 850.0, 350.0),
        BusInput(2, "B2", "standard", 50, 36, "active", ["R1", "R2", "R3"], 46.0, 850.0, 350.0),
        BusInput(3, "B3", "minibus", 24, 18, "active", ["R2", "R3"], 24.0, 480.0, 280.0),
        BusInput(4, "B4", "ev_bus", 40, 30, "active", ["R1", "R2", "R3"], 28.0, 45.0, 220.0),
        BusInput(5, "B5", "ev_bus", 40, 30, "reserve", ["R1", "R3"], 28.0, 45.0, 220.0),
    ]


def test_peak_periods_and_simulation_labels():
    for period in PEAK_PERIODS:
        res = run_interactive_simulation(_sim_routes(), _sim_buses(), peak_period=period, seed=42)
        assert res["is_simulated"] is True
        assert res["data_classification"] == "SIMULATED_SCENARIO"
        assert res["peak_period"] == period
        assert res["reallocation"]["triggered"] is True


def test_overcrowding_detection_and_reallocation_improvement():
    res = run_interactive_simulation(
        _sim_routes(),
        _sim_buses(),
        peak_period="evening_peak",
        global_demand_multiplier=1.3,
        trigger_reallocation=True,
        seed=42,
    )
    assert len(res["overcrowded_routes_detected"]) >= 1
    orig = res["original_allocation"]["summary"]
    opt = res["optimized_allocation"]["summary"]
    assert opt["unmet_demand_pax"] < orig["unmet_demand_pax"]
    assert opt["avg_wait_min"] < orig["avg_wait_min"]
    assert 0.0 <= opt["bus_utilization_pct"] <= 100.0


def test_operator_bus_count_override():
    res_cut = run_interactive_simulation(
        _sim_routes(),
        _sim_buses(),
        available_bus_count=3,
        trigger_reallocation=True,
    )
    assert res_cut["total_available_buses"] == 3

    res_expand = run_interactive_simulation(
        _sim_routes(),
        _sim_buses(),
        available_bus_count=8,
        trigger_reallocation=True,
    )
    assert res_expand["total_available_buses"] == 8
    assert any("charter" in n.lower() for n in res_expand["fleet_notes"])


def test_simulation_api_endpoints(client):
    presets = client.get("/api/v1/simulation/presets")
    assert presets.status_code == 200
    assert len(presets.json()) == 4

    run_resp = client.post(
        "/api/v1/simulation/run",
        json={
            "peak_period": "evening_peak",
            "global_demand_multiplier": 1.35,
            "available_bus_count": 20,
            "trigger_reallocation": True,
        },
    )
    assert run_resp.status_code == 200, run_resp.text
    body = run_resp.json()
    assert body["is_simulated"] is True
    assert body["data_classification"] == "SIMULATED_SCENARIO"
    assert body["session_id"] is not None
    assert body["optimized_allocation"] is not None
    assert len(body["comparison"]) == 5

    sessions = client.get("/api/v1/simulation/sessions")
    assert sessions.status_code == 200
    assert len(sessions.json()) >= 1

    detail = client.get(f"/api/v1/simulation/sessions/{body['session_id']}")
    assert detail.status_code == 200
    assert detail.json()["session_id"] == body["session_id"]
