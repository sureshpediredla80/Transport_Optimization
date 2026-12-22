"""Interactive Multi-Route Demand Simulation Engine.

Supports:
- Peak periods: morning_peak, afternoon_peak, evening_peak, off_peak
- Operator overrides: passenger demand multipliers, custom route demand, available bus count
- Metrics: bus utilization (%), passenger waiting time (min), overcrowding detection
- Dynamic fleet reallocation via Google OR-Tools + before/after simulation comparison
- Explicit labeling distinguishing simulated values from actual historical data
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from optimization.fleet_solver import solve_dynamic_fleet_allocation
from optimization.models import BusInput, RouteInput, SolverWeights

PEAK_PERIODS: dict[str, dict[str, Any]] = {
    "morning_peak": {
        "label": "Morning Peak (08:00–10:00)",
        "window_start_min": 480,
        "demand_factor": 1.35,
        "congestion_factor": 1.28,
    },
    "afternoon_peak": {
        "label": "Afternoon Peak (12:30–14:30)",
        "window_start_min": 780,
        "demand_factor": 1.12,
        "congestion_factor": 1.15,
    },
    "evening_peak": {
        "label": "Evening Peak (18:00–20:00)",
        "window_start_min": 1080,
        "demand_factor": 1.42,
        "congestion_factor": 1.34,
    },
    "off_peak": {
        "label": "Off-Peak Midday (11:00–12:00)",
        "window_start_min": 660,
        "demand_factor": 0.78,
        "congestion_factor": 1.00,
    },
}


@dataclass(frozen=True)
class SimRouteSpec:
    route_id: int
    route_code: str
    name: str
    total_distance_km: float
    total_duration_min: float
    is_circular: bool
    min_headway_min: int
    max_headway_min: int
    target_load_factor: float
    actual_historical_avg_pax: float
    base_demand_pax: float
    existing_bus_codes: list[str] = field(default_factory=list)


def adjust_fleet_for_operator(
    buses: list[BusInput],
    *,
    available_bus_count: int | None = None,
    unavailable_bus_codes: list[str] | None = None,
) -> tuple[list[BusInput], list[str]]:
    """Apply operator bus availability & count overrides.

    If `available_bus_count` < active pool, marks excess buses as `reserve` (held back).
    If `available_bus_count` > active pool, activates reserve buses first, then creates
    clearly labelled synthetic charter buses (`SIM-EXTRA-XX`) for what-if capacity testing.
    """
    unavail_set = {c.strip().upper() for c in (unavailable_bus_codes or []) if c.strip()}
    notes: list[str] = []

    adjusted: list[BusInput] = []
    for b in buses:
        eff_status = "breakdown" if b.bus_code.upper() in unavail_set else b.status
        adjusted.append(
            BusInput(
                bus_id=b.bus_id,
                bus_code=b.bus_code,
                vehicle_type=b.vehicle_type,
                capacity=b.capacity,
                seated_capacity=b.seated_capacity,
                status=eff_status,
                allowed_route_codes=b.allowed_route_codes,
                operating_cost_per_km=b.operating_cost_per_km,
                co2_g_per_km=b.co2_g_per_km,
                max_range_km=b.max_range_km,
            )
        )

    if available_bus_count is None:
        return adjusted, notes

    target_n = max(0, int(available_bus_count))
    usable = [b for b in adjusted if b.status in ("active", "reserve")]
    current_n = len(usable)

    if target_n < current_n:
        # Hold back excess buses (reserve first, then smaller/older buses)
        keep_ids = {
            b.bus_id
            for b in sorted(usable, key=lambda x: (x.status == "reserve", -x.capacity))[:target_n]
        }
        trimmed: list[BusInput] = []
        for b in adjusted:
            if b.status in ("active", "reserve") and b.bus_id not in keep_ids:
                trimmed.append(
                    BusInput(
                        bus_id=b.bus_id,
                        bus_code=b.bus_code,
                        vehicle_type=b.vehicle_type,
                        capacity=b.capacity,
                        seated_capacity=b.seated_capacity,
                        status="maintenance",
                        allowed_route_codes=b.allowed_route_codes,
                        operating_cost_per_km=b.operating_cost_per_km,
                        co2_g_per_km=b.co2_g_per_km,
                        max_range_km=b.max_range_km,
                    )
                )
            else:
                trimmed.append(b)
        notes.append(f"Operator reduced available fleet from {current_n} to {target_n} buses.")
        return trimmed, notes

    if target_n > current_n:
        extra_needed = target_n - current_n
        next_id = max((b.bus_id for b in adjusted), default=0) + 1
        all_route_codes = sorted({rc for b in adjusted for rc in b.allowed_route_codes})
        for i in range(extra_needed):
            adjusted.append(
                BusInput(
                    bus_id=next_id + i,
                    bus_code=f"SIM-EXTRA-{i + 1:02d}",
                    vehicle_type="standard",
                    capacity=45,
                    seated_capacity=34,
                    status="active",
                    allowed_route_codes=all_route_codes,
                    operating_cost_per_km=40.0,
                    co2_g_per_km=600.0,
                    max_range_km=320.0,
                )
            )
        notes.append(
            f"Operator expanded available fleet from {current_n} to {target_n} buses "
            f"(added {extra_needed} simulated charter bus(es))."
        )

    return adjusted, notes


def _simulate_allocation_snapshot(
    routes: list[SimRouteSpec],
    simulated_demands: dict[str, float],
    alloc_map: dict[str, list[BusInput]],
    congestion_factor: float,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute simulated utilization, wait times, overcrowding, and alerts for an allocation."""
    route_rows: list[dict[str, Any]] = []
    overcrowded_routes: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []

    total_demand = 0.0
    total_boarded = 0.0
    total_unmet = 0.0
    total_capacity = 0
    weighted_wait_sum = 0.0
    total_cost = 0.0
    allocated_buses = 0

    for r in routes:
        buses = alloc_map.get(r.route_code, [])
        n_buses = len(buses)
        allocated_buses += n_buses
        cap = sum(b.capacity for b in buses)
        demand = round(simulated_demands.get(r.route_code, 0.0), 1)
        boarded = min(demand, float(cap))
        unmet = max(0.0, round(demand - cap, 1))
        utilization_pct = round((boarded / cap) * 100.0, 1) if cap > 0 else (100.0 if demand > 0 else 0.0)
        load_factor = round((demand / cap), 2) if cap > 0 else (9.99 if demand > 0 else 0.0)

        # Effective cycle time increases with peak congestion
        base_dur = max(12.0, r.total_duration_min) * congestion_factor
        cycle_min = base_dur + 6.0 if r.is_circular else (2.0 * base_dur + 10.0)
        headway_min = round(cycle_min / n_buses, 1) if n_buses > 0 else round(cycle_min, 1)
        # Waiting time = half headway + overflow queue penalty when passengers are left behind
        overflow_penalty = min(20.0, (unmet / max(1.0, demand)) * headway_min * 0.5) if demand > 0 else 0.0
        est_wait_min = round((headway_min / 2.0) + overflow_penalty, 2)

        op_cost = round(sum(b.operating_cost_per_km * max(1.0, r.total_distance_km) for b in buses), 2)
        overcrowded = load_factor > max(1.0, r.target_load_factor) or unmet > 0.0

        total_demand += demand
        total_boarded += boarded
        total_unmet += unmet
        total_capacity += cap
        weighted_wait_sum += demand * est_wait_min
        total_cost += op_cost

        row = {
            "route_id": r.route_id,
            "route_code": r.route_code,
            "route_name": r.name,
            "actual_historical_avg_pax": round(r.actual_historical_avg_pax, 1),
            "simulated_demand_pax": demand,
            "allocated_buses": n_buses,
            "bus_codes": sorted(b.bus_code for b in buses),
            "total_capacity": cap,
            "boarded_pax": round(boarded, 1),
            "unmet_demand_pax": unmet,
            "bus_utilization_pct": utilization_pct,
            "load_factor": load_factor,
            "headway_min": headway_min,
            "est_wait_min": est_wait_min,
            "operational_cost": op_cost,
            "overcrowded": overcrowded,
        }
        route_rows.append(row)

        if overcrowded:
            overcrowded_routes.append(
                {
                    "route_code": r.route_code,
                    "route_name": r.name,
                    "simulated_demand_pax": demand,
                    "total_capacity": cap,
                    "unmet_demand_pax": unmet,
                    "load_factor": load_factor,
                }
            )
            alerts.append(
                {
                    "severity": "high" if unmet >= 15.0 or load_factor >= 1.25 else "medium",
                    "alert_type": "OVERCROWDING",
                    "route_code": r.route_code,
                    "metric_value": unmet if unmet > 0 else load_factor,
                    "message": (
                        f"[SIMULATED] Route {r.route_code} overcrowded: {demand:.0f} pax vs "
                        f"{cap} seats ({unmet:.0f} left behind, load {load_factor:.2f}x)."
                    ),
                }
            )

    avg_wait = round(weighted_wait_sum / total_demand, 2) if total_demand > 0 else 0.0
    fleet_utilization_pct = round((total_boarded / total_capacity) * 100.0, 1) if total_capacity > 0 else 0.0
    summary = {
        "total_simulated_demand_pax": round(total_demand, 1),
        "total_boarded_pax": round(total_boarded, 1),
        "unmet_demand_pax": round(total_unmet, 1),
        "total_capacity": total_capacity,
        "bus_utilization_pct": fleet_utilization_pct,
        "avg_wait_min": avg_wait,
        "overcrowded_route_count": len(overcrowded_routes),
        "allocated_buses": allocated_buses,
        "operational_cost": round(total_cost, 2),
    }
    return summary, route_rows, alerts


def run_interactive_simulation(
    routes: list[SimRouteSpec],
    buses: list[BusInput],
    *,
    peak_period: str = "morning_peak",
    global_demand_multiplier: float = 1.0,
    route_demand_multipliers: dict[str, float] | None = None,
    custom_route_demand: dict[str, float] | None = None,
    available_bus_count: int | None = None,
    unavailable_bus_codes: list[str] | None = None,
    trigger_reallocation: bool = True,
    seed: int = 42,
) -> dict[str, Any]:
    """Run interactive demand simulation + optional OR-Tools dynamic reallocation."""
    if peak_period not in PEAK_PERIODS:
        raise ValueError(f"Unknown peak_period '{peak_period}'. Allowed: {list(PEAK_PERIODS)}")

    peak_cfg = PEAK_PERIODS[peak_period]
    rng = np.random.default_rng(seed)

    # 1. Operator fleet adjustments
    adj_buses, fleet_notes = adjust_fleet_for_operator(
        buses,
        available_bus_count=available_bus_count,
        unavailable_bus_codes=unavailable_bus_codes,
    )
    bus_by_code = {b.bus_code: b for b in adj_buses}
    available_buses = [b for b in adj_buses if b.status in ("active", "reserve")]

    # 2. Generate simulated demand per route (with stochastic log-normal variation)
    rmult = {k.upper(): float(v) for k, v in (route_demand_multipliers or {}).items()}
    custom_d = {k.upper(): float(v) for k, v in (custom_route_demand or {}).items()}

    simulated_demands: dict[str, float] = {}
    for r in routes:
        if r.route_code.upper() in custom_d:
            sim_pax = max(0.0, custom_d[r.route_code.upper()])
        else:
            mult = rmult.get(r.route_code.upper(), float(global_demand_multiplier))
            noise = float(rng.lognormal(mean=0.0, sigma=0.06))
            sim_pax = max(0.0, r.base_demand_pax * peak_cfg["demand_factor"] * mult * noise)
        simulated_demands[r.route_code] = round(sim_pax, 1)

    # 3. Baseline / Original allocation map
    orig_map: dict[str, list[BusInput]] = {r.route_code: [] for r in routes}
    seen_orig: set[str] = set()
    for r in routes:
        for bcode in r.existing_bus_codes:
            if bcode in bus_by_code and bcode not in seen_orig:
                b = bus_by_code[bcode]
                if b.status in ("active", "reserve"):
                    orig_map[r.route_code].append(b)
                    seen_orig.add(bcode)

    orig_summary, orig_routes, orig_alerts = _simulate_allocation_snapshot(
        routes, simulated_demands, orig_map, peak_cfg["congestion_factor"]
    )
    overcrowded_before = [r for r in orig_routes if r["overcrowded"]]

    # 4. Trigger OR-Tools Dynamic Fleet Reallocation if requested
    opt_summary = None
    opt_routes = None
    opt_alerts = None
    comparison = []
    solver_meta: dict[str, Any] = {"triggered": False}

    if trigger_reallocation:
        opt_inputs = [
            RouteInput(
                route_id=r.route_id,
                route_code=r.route_code,
                name=r.name,
                total_distance_km=r.total_distance_km,
                total_duration_min=r.total_duration_min * peak_cfg["congestion_factor"],
                is_circular=r.is_circular,
                min_headway_min=r.min_headway_min,
                max_headway_min=r.max_headway_min,
                target_load_factor=r.target_load_factor,
                predicted_demand_pax=simulated_demands[r.route_code],
                existing_bus_codes=r.existing_bus_codes,
            )
            for r in routes
        ]
        sol = solve_dynamic_fleet_allocation(
            opt_inputs,
            adj_buses,
            weights=SolverWeights(),
            time_limit_sec=10.0,
            min_buses_per_active_route=1,
        )
        opt_map: dict[str, list[BusInput]] = {r.route_code: [] for r in routes}
        for ra in sol.route_allocations:
            opt_map[ra.route_code] = [bus_by_code[c] for c in ra.optimized_bus_codes if c in bus_by_code]

        opt_summary, opt_routes, opt_alerts = _simulate_allocation_snapshot(
            routes, simulated_demands, opt_map, peak_cfg["congestion_factor"]
        )
        solver_meta = {
            "triggered": True,
            "status": sol.status,
            "used_fallback": sol.used_fallback,
            "fallback_reason": sol.fallback_reason,
            "solve_time_sec": sol.solve_time_sec,
            "validation": sol.validation,
        }

        for metric, lower_better in [
            ("unmet_demand_pax", True),
            ("avg_wait_min", True),
            ("bus_utilization_pct", False),
            ("overcrowded_route_count", True),
            ("operational_cost", True),
        ]:
            b_val = float(orig_summary[metric])
            o_val = float(opt_summary[metric])
            pct = None if b_val == 0 else round(100.0 * (b_val - o_val) / abs(b_val) * (1 if lower_better else -1), 1)
            comparison.append(
                {
                    "metric": metric,
                    "original": b_val,
                    "optimized": o_val,
                    "change": round(o_val - b_val, 2),
                    "improvement_pct": pct,
                    "better": (o_val < b_val) if lower_better else (o_val > b_val),
                }
            )

    return {
        "is_simulated": True,
        "data_classification": "SIMULATED_SCENARIO",
        "ground_truth_note": (
            "All demand, utilization, waiting time, and overcrowding values in this response are "
            "SIMULATED under the selected peak period and operator parameters. Compare against "
            "`actual_historical_avg_pax` for recorded ground-truth averages."
        ),
        "peak_period": peak_period,
        "peak_label": peak_cfg["label"],
        "peak_demand_factor": peak_cfg["demand_factor"],
        "congestion_factor": peak_cfg["congestion_factor"],
        "seed": seed,
        "total_available_buses": len(available_buses),
        "fleet_notes": fleet_notes,
        "overcrowded_routes_detected": [
            {
                "route_code": r["route_code"],
                "route_name": r["route_name"],
                "simulated_demand_pax": r["simulated_demand_pax"],
                "total_capacity": r["total_capacity"],
                "unmet_demand_pax": r["unmet_demand_pax"],
                "load_factor": r["load_factor"],
            }
            for r in overcrowded_before
        ],
        "original_allocation": {
            "summary": orig_summary,
            "routes": orig_routes,
            "alerts": orig_alerts,
        },
        "optimized_allocation": (
            {
                "summary": opt_summary,
                "routes": opt_routes,
                "alerts": opt_alerts,
            }
            if opt_summary is not None
            else None
        ),
        "comparison": comparison,
        "reallocation": solver_meta,
    }
