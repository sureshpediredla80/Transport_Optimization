"""Google OR-Tools CP-SAT Dynamic Bus Fleet Allocation Solver.

Allocates available buses across routes for a target demand horizon while:
- Respecting total fleet availability & bus status (active/reserve)
- Enforcing route compatibility (allowed_route_codes)
- Preventing any bus from being assigned to multiple routes simultaneously
- Minimizing passenger overcrowding (unmet demand), waiting time, and operational cost
- Falling back cleanly to a demand-proportional greedy allocator if CP-SAT is infeasible
"""

from __future__ import annotations

import math
import time
from typing import Any

try:
    from ortools.sat.python import cp_model
    HAS_ORTOOLS = True
except ImportError:
    cp_model = None
    HAS_ORTOOLS = False

from optimization.models import (
    BusInput,
    FleetAllocationResult,
    RouteAllocationSummary,
    RouteInput,
    SolverWeights,
)


def _cycle_time_min(route: RouteInput) -> float:
    dur = max(12.0, float(route.total_duration_min))
    return dur + 6.0 if route.is_circular else (2.0 * dur + 10.0)


def _avg_wait_min(route: RouteInput, n_buses: int) -> float:
    cycle = _cycle_time_min(route)
    if n_buses <= 0:
        return round(cycle, 2)
    headway = cycle / n_buses
    return round(headway / 2.0, 2)


def _headway_min(route: RouteInput, n_buses: int) -> float:
    cycle = _cycle_time_min(route)
    if n_buses <= 0:
        return round(cycle, 2)
    return round(cycle / n_buses, 1)


def _is_eligible(bus: BusInput, route: RouteInput) -> bool:
    if bus.status not in ("active", "reserve"):
        return False
    if route.total_distance_km > bus.max_range_km:
        return False
    if not bus.allowed_route_codes:
        return True
    return route.route_code.upper() in {c.upper() for c in bus.allowed_route_codes}


def _compute_required_buses(route: RouteInput, mean_cap: float) -> int:
    if route.predicted_demand_pax <= 0:
        return 0
    eff_cap = max(1.0, mean_cap * max(0.3, min(1.0, route.target_load_factor)))
    return max(1, int(math.ceil(route.predicted_demand_pax / eff_cap)))


def _evaluate_plan_metrics(
    routes: list[RouteInput],
    alloc_map: dict[str, list[BusInput]],
) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    """Compute aggregate and per-route operational metrics for any bus->route mapping."""
    total_demand = 0.0
    total_unmet = 0.0
    weighted_wait_sum = 0.0
    total_cap = 0
    total_cost = 0.0
    total_co2_kg = 0.0
    assigned_buses = 0
    per_route: dict[str, dict[str, float]] = {}

    for r in routes:
        buses = alloc_map.get(r.route_code, [])
        n_b = len(buses)
        assigned_buses += n_b
        cap = sum(b.capacity for b in buses)
        demand = max(0.0, float(r.predicted_demand_pax))
        unmet = max(0.0, demand - cap)
        served = min(demand, float(cap))
        lf = (demand / cap) if cap > 0 else (9.99 if demand > 0 else 0.0)
        wait = _avg_wait_min(r, n_b)
        cost = sum(b.operating_cost_per_km * max(1.0, r.total_distance_km) for b in buses)
        co2_kg = sum((b.co2_g_per_km * max(1.0, r.total_distance_km)) / 1000.0 for b in buses)

        total_demand += demand
        total_unmet += unmet
        weighted_wait_sum += demand * wait
        total_cap += cap
        total_cost += cost
        total_co2_kg += co2_kg

        per_route[r.route_code] = {
            "buses": n_b,
            "capacity": cap,
            "unmet": round(unmet, 1),
            "served": round(served, 1),
            "load_factor": round(lf, 2),
            "avg_wait_min": wait,
            "headway_min": _headway_min(r, n_b),
            "cost": round(cost, 2),
        }

    avg_wait = (weighted_wait_sum / total_demand) if total_demand > 0 else 0.0
    avg_lf = (total_demand / total_cap) if total_cap > 0 else 0.0
    metrics = {
        "total_demand_pax": round(total_demand, 1),
        "unmet_demand_pax": round(total_unmet, 1),
        "avg_wait_min": round(avg_wait, 2),
        "avg_load_factor": round(avg_lf, 3),
        "operational_cost": round(total_cost, 2),
        "co2_emissions_kg": round(total_co2_kg, 2),
        "allocated_buses": float(assigned_buses),
    }
    return metrics, per_route


def _build_comparison(existing: dict[str, float], optimized: dict[str, float]) -> list[dict[str, Any]]:
    specs = [
        ("unmet_demand_pax", True),
        ("avg_wait_min", True),
        ("avg_load_factor", True),
        ("operational_cost", True),
        ("co2_emissions_kg", True),
        ("allocated_buses", False),
    ]
    rows: list[dict[str, Any]] = []
    for key, lower_better in specs:
        b, o = existing.get(key, 0.0), optimized.get(key, 0.0)
        if b == 0:
            pct = None
        else:
            pct = round(100.0 * (b - o) / abs(b) * (1 if lower_better else -1), 1)
        better = (o < b) if lower_better else (o > b)
        rows.append(
            {
                "metric": key,
                "baseline": b,
                "optimized": o,
                "change": round(o - b, 3),
                "improvement_pct": pct,
                "better": better,
            }
        )
    return rows


def _validate_allocation(
    routes: list[RouteInput],
    available_buses: list[BusInput],
    alloc_map: dict[str, list[BusInput]],
) -> dict[str, Any]:
    """Verify all hard operational constraints on the resulting allocation."""
    avail_ids = {b.bus_id for b in available_buses}
    route_by_code = {r.route_code: r for r in routes}
    seen_bus_ids: set[int] = set()
    violations: list[str] = []

    for rcode, buses in alloc_map.items():
        route = route_by_code.get(rcode)
        for b in buses:
            if b.bus_id not in avail_ids:
                violations.append(f"Bus {b.bus_code} is unavailable (status={b.status}).")
            if b.bus_id in seen_bus_ids:
                violations.append(f"Bus {b.bus_code} allocated to multiple routes simultaneously.")
            seen_bus_ids.add(b.bus_id)
            if route is not None and not _is_eligible(b, route):
                violations.append(f"Bus {b.bus_code} is not compatible with route {rcode}.")

    if len(seen_bus_ids) > len(available_buses):
        violations.append("Allocated buses exceed total available fleet.")

    return {
        "feasible": len(violations) == 0,
        "checks": {
            "single_route_per_bus": not any("multiple routes" in v for v in violations),
            "fleet_availability": len(seen_bus_ids) <= len(available_buses),
            "route_compatibility": not any("not compatible" in v for v in violations),
            "bus_status_active_or_reserve": not any("unavailable" in v for v in violations),
        },
        "violations": violations,
    }


def _greedy_fallback_allocate(
    routes: list[RouteInput],
    available_buses: list[BusInput],
) -> dict[str, list[BusInput]]:
    """Demand-proportional greedy fallback when CP-SAT cannot satisfy hard coverage."""
    alloc: dict[str, list[BusInput]] = {r.route_code: [] for r in routes}
    remaining = sorted(available_buses, key=lambda b: (-b.capacity, b.operating_cost_per_km))

    # First pass: give 1 eligible bus to every route with demand > 0
    for r in sorted(routes, key=lambda x: -x.predicted_demand_pax):
        if r.predicted_demand_pax <= 0:
            continue
        for idx, b in enumerate(remaining):
            if _is_eligible(b, r):
                alloc[r.route_code].append(b)
                remaining.pop(idx)
                break

    # Second pass: assign remaining buses to the route with highest unmet demand ratio
    while remaining:
        best_route: RouteInput | None = None
        best_score = 0.0
        for r in routes:
            cur_cap = sum(b.capacity for b in alloc[r.route_code])
            unmet = max(0.0, r.predicted_demand_pax - cur_cap)
            if unmet > best_score and any(_is_eligible(b, r) for b in remaining):
                best_score = unmet
                best_route = r
        if best_route is None:
            break
        for idx, b in enumerate(remaining):
            if _is_eligible(b, best_route):
                alloc[best_route.route_code].append(b)
                remaining.pop(idx)
                break

    return alloc


def solve_dynamic_fleet_allocation(
    routes: list[RouteInput],
    buses: list[BusInput],
    *,
    weights: SolverWeights | None = None,
    time_limit_sec: float = 10.0,
    min_buses_per_active_route: int = 1,
    force_fallback: bool = False,
) -> FleetAllocationResult:
    """Solve dynamic bus-to-route allocation using Google OR-Tools CP-SAT."""
    t0 = time.perf_counter()
    w = weights or SolverWeights()

    bus_by_code = {b.bus_code: b for b in buses}
    available_buses = [b for b in buses if b.status in ("active", "reserve")]

    # Build existing baseline allocation map from current schedules (only available buses count as active)
    existing_map: dict[str, list[BusInput]] = {r.route_code: [] for r in routes}
    seen_existing: set[str] = set()
    for r in routes:
        for bcode in r.existing_bus_codes:
            if bcode in bus_by_code and bcode not in seen_existing:
                b = bus_by_code[bcode]
                if b.status in ("active", "reserve"):
                    existing_map[r.route_code].append(b)
                    seen_existing.add(bcode)

    existing_metrics, existing_per_route = _evaluate_plan_metrics(routes, existing_map)
    mean_cap = (
        sum(b.capacity for b in available_buses) / len(available_buses)
        if available_buses
        else 40.0
    )
    required_by_route = {r.route_code: _compute_required_buses(r, mean_cap) for r in routes}

    if not routes or not available_buses:
        empty_map = {r.route_code: [] for r in routes}
        opt_metrics, opt_per_route = _evaluate_plan_metrics(routes, empty_map)
        return FleetAllocationResult(
            status="infeasible",
            used_fallback=True,
            fallback_reason="No available buses or active routes to allocate.",
            solve_time_sec=round(time.perf_counter() - t0, 4),
            total_available_buses=len(available_buses),
            total_allocated_buses=0,
            existing_metrics=existing_metrics,
            optimized_metrics=opt_metrics,
            comparison=_build_comparison(existing_metrics, opt_metrics),
            route_allocations=[],
            bus_assignments={b.bus_code: None for b in buses},
            validation=_validate_allocation(routes, available_buses, empty_map),
        )

    used_fallback = False
    fallback_reason: str | None = None
    solver_status_label = "optimal"
    optimized_map: dict[str, list[BusInput]] = {r.route_code: [] for r in routes}

    if force_fallback or not HAS_ORTOOLS:
        used_fallback = True
        fallback_reason = (
            "Forced fallback mode requested."
            if force_fallback
            else "Using lightweight demand-proportional allocator (OR-Tools not installed in serverless runtime)."
        )
        solver_status_label = "fallback_greedy"
        optimized_map = _greedy_fallback_allocate(routes, available_buses)
    else:
        model = cp_model.CpModel()
        n_buses = len(available_buses)
        n_routes = len(routes)

        # Decision variables x[b_idx, r_idx] in {0, 1}
        x: dict[tuple[int, int], cp_model.IntVar] = {}
        for bi, bus in enumerate(available_buses):
            for ri, route in enumerate(routes):
                if _is_eligible(bus, route):
                    x[(bi, ri)] = model.NewBoolVar(f"x_{bus.bus_code}_{route.route_code}")

        # Hard Constraint 1: Each bus assigned to at most ONE route simultaneously
        for bi in range(n_buses):
            vars_for_bus = [x[(bi, ri)] for ri in range(n_routes) if (bi, ri) in x]
            if vars_for_bus:
                model.Add(sum(vars_for_bus) <= 1)

        obj_terms: list[Any] = []
        max_total_cap = sum(b.capacity for b in available_buses)

        for ri, route in enumerate(routes):
            eligible_vars = [(bi, x[(bi, ri)]) for bi in range(n_buses) if (bi, ri) in x]
            bus_cnt = model.NewIntVar(0, n_buses, f"cnt_{route.route_code}")
            if eligible_vars:
                model.Add(bus_cnt == sum(var for _, var in eligible_vars))
            else:
                model.Add(bus_cnt == 0)

            # Hard Constraint 2: Minimum coverage per active route with demand
            if min_buses_per_active_route > 0 and route.predicted_demand_pax > 0:
                model.Add(bus_cnt >= min_buses_per_active_route)

            # Allocated capacity
            cap_var = model.NewIntVar(0, max_total_cap, f"cap_{route.route_code}")
            if eligible_vars:
                model.Add(
                    cap_var == sum(available_buses[bi].capacity * var for bi, var in eligible_vars)
                )
            else:
                model.Add(cap_var == 0)

            # Overcrowding / unmet demand slack (integer)
            demand_int = int(math.ceil(max(0.0, route.predicted_demand_pax)))
            unmet_var = model.NewIntVar(0, max(1, demand_int), f"unmet_{route.route_code}")
            model.Add(unmet_var >= demand_int - cap_var)

            # Shortfall below required_buses estimate
            req = required_by_route[route.route_code]
            shortfall_var = model.NewIntVar(0, max(1, req), f"short_{route.route_code}")
            model.Add(shortfall_var >= req - bus_cnt)

            # Waiting time proxy (centi-minutes) via exact Element table lookup over bus_cnt
            cycle = _cycle_time_min(route)
            wait_table = [int(round(cycle * 100))] + [
                int(round((cycle / (2.0 * k)) * 100)) for k in range(1, n_buses + 1)
            ]
            wait_centi = model.NewIntVar(0, int(round(cycle * 100)), f"wait_{route.route_code}")
            model.AddElement(bus_cnt, wait_table, wait_centi)

            # Weight terms (scaled by 100 for integer objective)
            w_crowd = int(round(w.overcrowding * 100))
            w_wait = int(round(w.waiting_time * max(1.0, route.predicted_demand_pax / 25.0)))
            w_short = int(round(w.shortfall * 100))

            obj_terms.append(w_crowd * unmet_var)
            obj_terms.append(w_wait * wait_centi)
            obj_terms.append(w_short * shortfall_var)

            # Operational cost per bus assignment
            w_cost = max(1, int(round(w.operational_cost * 10)))
            for bi, var in eligible_vars:
                trip_cost = int(round(available_buses[bi].operating_cost_per_km * max(1.0, route.total_distance_km)))
                obj_terms.append(w_cost * trip_cost * var)

        model.Minimize(sum(obj_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit_sec)
        solver.parameters.num_search_workers = 4
        status = solver.Solve(model)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            solver_status_label = "optimal" if status == cp_model.OPTIMAL else "feasible"
            for bi, bus in enumerate(available_buses):
                for ri, route in enumerate(routes):
                    var = x.get((bi, ri))
                    if var is not None and solver.Value(var) == 1:
                        optimized_map[route.route_code].append(bus)
        else:
            # Automatic fallback when CP-SAT is infeasible (e.g., fewer buses than routes)
            used_fallback = True
            solver_status_label = "fallback_greedy"
            fallback_reason = (
                f"OR-Tools CP-SAT returned {solver.StatusName(status)} "
                f"(e.g. insufficient eligible buses for min_buses_per_active_route={min_buses_per_active_route}); "
                "applied demand-proportional greedy fallback."
            )
            optimized_map = _greedy_fallback_allocate(routes, available_buses)

    opt_metrics, opt_per_route = _evaluate_plan_metrics(routes, optimized_map)
    validation = _validate_allocation(routes, available_buses, optimized_map)

    bus_assignments: dict[str, str | None] = {b.bus_code: None for b in buses}
    for rcode, blist in optimized_map.items():
        for b in blist:
            bus_assignments[b.bus_code] = rcode

    route_summaries: list[RouteAllocationSummary] = []
    for r in routes:
        ex = existing_per_route[r.route_code]
        op = opt_per_route[r.route_code]
        ex_codes = sorted(b.bus_code for b in existing_map[r.route_code])
        op_codes = sorted(b.bus_code for b in optimized_map[r.route_code])
        req = required_by_route[r.route_code]

        delta_buses = int(op["buses"]) - int(ex["buses"])
        if delta_buses > 0:
            reason = f"Demand {r.predicted_demand_pax:.0f} pax requires ~{req} buses; added +{delta_buses} bus(es) to cut wait & overcrowding."
        elif delta_buses < 0:
            reason = f"Existing {int(ex['buses'])} buses had spare capacity; reallocated {abs(delta_buses)} bus(es) to higher-demand routes."
        else:
            reason = f"Kept {int(op['buses'])} bus(es) (swapped/retained optimal vehicle capacities for {r.predicted_demand_pax:.0f} pax)."

        cost_delta = op["cost"] - ex["cost"]
        wait_delta = op["avg_wait_min"] - ex["avg_wait_min"]
        tradeoff = f"Wait {wait_delta:+.1f} min | Unmet {op['unmet'] - ex['unmet']:+.0f} pax | Cost {cost_delta:+.0f}"

        route_summaries.append(
            RouteAllocationSummary(
                route_id=r.route_id,
                route_code=r.route_code,
                route_name=r.name,
                predicted_demand_pax=round(r.predicted_demand_pax, 1),
                required_buses_est=req,
                existing_buses=int(ex["buses"]),
                existing_bus_codes=ex_codes,
                existing_capacity=int(ex["capacity"]),
                existing_load_factor=float(ex["load_factor"]),
                existing_avg_wait_min=float(ex["avg_wait_min"]),
                existing_unmet_pax=float(ex["unmet"]),
                optimized_buses=int(op["buses"]),
                optimized_bus_codes=op_codes,
                optimized_capacity=int(op["capacity"]),
                optimized_load_factor=float(op["load_factor"]),
                optimized_avg_wait_min=float(op["avg_wait_min"]),
                optimized_unmet_pax=float(op["unmet"]),
                headway_min=float(op["headway_min"]),
                operational_cost=float(op["cost"]),
                reason=reason,
                tradeoff=tradeoff,
            )
        )

    return FleetAllocationResult(
        status=solver_status_label,
        used_fallback=used_fallback,
        fallback_reason=fallback_reason,
        solve_time_sec=round(time.perf_counter() - t0, 4),
        total_available_buses=len(available_buses),
        total_allocated_buses=sum(len(v) for v in optimized_map.values()),
        existing_metrics=existing_metrics,
        optimized_metrics=opt_metrics,
        comparison=_build_comparison(existing_metrics, opt_metrics),
        route_allocations=route_summaries,
        bus_assignments=bus_assignments,
        validation=validation,
    )
