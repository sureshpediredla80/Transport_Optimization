"""Service layer connecting ML demand forecasts + SQLite fleet to OR-Tools solver."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.schema import AllocationItem, OptimizationRun, Schedule
from backend.repositories.allocation_repo import AllocationRepository
from backend.repositories.network_repo import NetworkRepository
from backend.schemas.optimization import (
    OptimizeFleetRequest,
    OptimizeFleetResponse,
    RouteAllocationOut,
)
from backend.services.forecast_service import ForecastService
from core.exceptions import NotFoundError
from core.time_utils import format_minutes
from optimization.fleet_solver import solve_dynamic_fleet_allocation
from optimization.models import BusInput, RouteInput, SolverWeights


class OptimizationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.net_repo = NetworkRepository(db)
        self.alloc_repo = AllocationRepository(db)

    def optimize_fleet(self, payload: OptimizeFleetRequest) -> OptimizeFleetResponse:
        routes_orm = self.net_repo.list_routes(is_active=True)
        buses_orm = self.net_repo.list_buses()

        # Resolve optional saved scenario overrides
        scn_mult: dict[str, float] = {}
        scn_unavail: set[str] = {c.strip().upper() for c in payload.unavailable_bus_codes if c.strip()}
        if payload.scenario_id is not None:
            scn = self.alloc_repo.get_scenario(payload.scenario_id)
            if scn is None:
                raise NotFoundError(f"Scenario with id {payload.scenario_id} not found")
            cfg = json.loads(scn.config_json or "{}")
            for k, v in (cfg.get("demand_multiplier") or {}).items():
                scn_mult[str(k).upper()] = float(v)
            raw_unav = cfg.get("unavailable_buses") or []
            if isinstance(raw_unav, dict):
                scn_unavail.update(str(k).upper() for k in raw_unav.keys())
            elif isinstance(raw_unav, list):
                scn_unavail.update(str(k).upper() for k in raw_unav)

        for k, v in payload.demand_multiplier.items():
            scn_mult[str(k).upper()] = float(v)

        # 1. Read predicted passenger demand per route from ML DemandForecaster
        forecast_svc = ForecastService(self.db)
        target_date = payload.target_date
        if target_date is None:
            target_date = date.today() + timedelta(days=1)

        forecast_resp = forecast_svc.predict(
            target_date=target_date,
            start_window_min=payload.window_start_min,
            horizon_intervals=1,
        )
        route_pred_demand: dict[str, float] = defaultdict(float)
        for p in forecast_resp.predictions:
            route_pred_demand[p.route_code.upper()] += float(p.predicted_boardings)

        # 2. Read existing baseline bus assignments per route
        baseline_scheds = self.db.scalars(
            select(Schedule).where(Schedule.plan_name == "baseline", Schedule.is_active.is_(True))
        ).all()
        bus_id_to_code = {b.id: b.bus_code for b in buses_orm}
        existing_by_route_id: dict[int, list[str]] = defaultdict(list)
        for s in baseline_scheds:
            if s.bus_id and s.bus_id in bus_id_to_code:
                code = bus_id_to_code[s.bus_id]
                if code not in existing_by_route_id[s.route_id]:
                    existing_by_route_id[s.route_id].append(code)

        # 3. Build solver inputs
        route_inputs: list[RouteInput] = []
        star_mult = float(scn_mult.get("*", 1.0))
        for r in routes_orm:
            ordered = sorted(r.route_stops, key=lambda rs: rs.seq)
            dist_km = sum(rs.distance_km_from_prev for rs in ordered)
            dur_min = sum(rs.seg_time_min for rs in ordered)
            r_mult = float(scn_mult.get(r.route_code.upper(), star_mult))
            pred_pax = round(route_pred_demand.get(r.route_code.upper(), 0.0) * r_mult, 1)
            route_inputs.append(
                RouteInput(
                    route_id=r.id,
                    route_code=r.route_code,
                    name=r.name,
                    total_distance_km=round(dist_km, 3),
                    total_duration_min=round(dur_min, 2),
                    is_circular=r.is_circular,
                    min_headway_min=r.min_headway_min,
                    max_headway_min=r.max_headway_min,
                    target_load_factor=r.target_load_factor,
                    predicted_demand_pax=pred_pax,
                    existing_bus_codes=existing_by_route_id.get(r.id, []),
                )
            )

        bus_inputs: list[BusInput] = []
        for b in buses_orm:
            try:
                allowed = json.loads(b.allowed_route_codes_json or "[]")
            except ValueError:
                allowed = []
            eff_status = "breakdown" if b.bus_code.upper() in scn_unavail else b.status
            bus_inputs.append(
                BusInput(
                    bus_id=b.id,
                    bus_code=b.bus_code,
                    vehicle_type=b.vehicle_type,
                    capacity=b.capacity,
                    seated_capacity=b.seated_capacity,
                    status=eff_status,
                    allowed_route_codes=allowed,
                    operating_cost_per_km=b.operating_cost_per_km,
                    co2_g_per_km=b.co2_g_per_km,
                    max_range_km=b.max_range_km,
                )
            )

        # 4. Solve with Google OR-Tools CP-SAT (+ fallback if infeasible)
        weights = SolverWeights(
            overcrowding=payload.weights.overcrowding,
            waiting_time=payload.weights.waiting_time,
            operational_cost=payload.weights.operational_cost,
            shortfall=payload.weights.shortfall,
        )
        res = solve_dynamic_fleet_allocation(
            route_inputs,
            bus_inputs,
            weights=weights,
            time_limit_sec=payload.time_limit_sec,
            min_buses_per_active_route=payload.min_buses_per_active_route,
        )

        # 5. Persist OptimizationRun if requested
        run_id: int | None = None
        if payload.save_run:
            run_name = payload.name or f"OR-Tools Allocation ({format_minutes(payload.window_start_min)})"
            run = OptimizationRun(
                name=run_name,
                scenario_id=payload.scenario_id,
                target_date=target_date.isoformat(),
                solver_type="fallback_greedy" if res.used_fallback else "ortools_cpsat",
                status=res.status,
                objective_weights_json=json.dumps(payload.weights.model_dump()),
                objective_baseline=res.existing_metrics.get("unmet_demand_pax"),
                objective_optimized=res.optimized_metrics.get("unmet_demand_pax"),
                baseline_metrics_json=json.dumps(res.existing_metrics),
                optimized_metrics_json=json.dumps(res.optimized_metrics),
                comparison_json=json.dumps(res.comparison),
                validation_json=json.dumps(res.validation),
                explanation_summary=(
                    res.fallback_reason
                    or f"Allocated {res.total_allocated_buses}/{res.total_available_buses} available buses via Google OR-Tools CP-SAT."
                ),
                solve_time_sec=res.solve_time_sec,
                is_applied=False,
            )
            for ra in res.route_allocations:
                run.allocations.append(
                    AllocationItem(
                        action_type="fleet_sizing",
                        to_route_id=ra.route_id,
                        allocated_buses=ra.optimized_buses,
                        headway_min=ra.headway_min,
                        time_block=format_minutes(payload.window_start_min),
                        reason=ra.reason,
                        tradeoff=ra.tradeoff,
                        constraints_ok=bool(res.validation.get("feasible", True)),
                    )
                )
            saved = self.alloc_repo.create_run(run)
            run_id = saved.id

        return OptimizeFleetResponse(
            run_id=run_id,
            status=res.status,
            used_fallback=res.used_fallback,
            fallback_reason=res.fallback_reason,
            solve_time_sec=res.solve_time_sec,
            target_date=target_date.isoformat(),
            window_start_min=payload.window_start_min,
            window_label=format_minutes(payload.window_start_min),
            total_available_buses=res.total_available_buses,
            total_allocated_buses=res.total_allocated_buses,
            existing_metrics=res.existing_metrics,
            optimized_metrics=res.optimized_metrics,
            comparison=res.comparison,
            route_allocations=[RouteAllocationOut(**ra.__dict__) for ra in res.route_allocations],
            bus_assignments=res.bus_assignments,
            validation=res.validation,
        )

    def mark_run_applied(self, run_id: int) -> dict:
        run = self.alloc_repo.get_run(run_id)
        if run is None:
            raise NotFoundError(f"Optimization run {run_id} not found")
        for prev in self.alloc_repo.list_runs(limit=100):
            prev.is_applied = prev.id == run.id
        self.db.commit()
        return {"run_id": run.id, "is_applied": True, "status": run.status}
