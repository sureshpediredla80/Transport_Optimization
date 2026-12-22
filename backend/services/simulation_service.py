"""Service layer connecting SQLite transport data to the Simulation Engine."""

from __future__ import annotations

import json
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.schema import DemandHistory, Schedule, SimulationSession
from backend.repositories.network_repo import NetworkRepository
from backend.schemas.simulation import (
    SimulationRunRequest,
    SimulationRunResponse,
    SimulationSessionSummary,
)
from core.exceptions import NotFoundError
from optimization.models import BusInput
from simulation.engine import PEAK_PERIODS, SimRouteSpec, run_interactive_simulation


class SimulationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.net_repo = NetworkRepository(db)

    def get_presets(self) -> list[dict]:
        return [{"key": k, **v} for k, v in PEAK_PERIODS.items()]

    def run_simulation(self, payload: SimulationRunRequest) -> SimulationRunResponse:
        routes_orm = self.net_repo.list_routes(is_active=True)
        buses_orm = self.net_repo.list_buses()

        peak_cfg = PEAK_PERIODS[payload.peak_period]
        ws = peak_cfg["window_start_min"]

        # Actual historical average demand per route for the peak window + overall
        hist_window_stmt = (
            select(
                DemandHistory.route_id,
                func.avg(DemandHistory.boardings),
                func.count(func.distinct(DemandHistory.service_date)),
                func.sum(DemandHistory.boardings),
            )
            .where(DemandHistory.window_start_min == ws)
            .group_by(DemandHistory.route_id)
        )
        route_hist_by_win: dict[int, float] = {}
        for rid, _avg_b, n_days, sum_b in self.db.execute(hist_window_stmt).all():
            days = max(1, int(n_days or 1))
            route_hist_by_win[int(rid)] = round(float(sum_b or 0.0) / days, 1)

        # Baseline scheduled buses per route
        baseline_scheds = self.db.scalars(
            select(Schedule).where(Schedule.plan_name == "baseline", Schedule.is_active.is_(True))
        ).all()
        bus_id_to_code = {b.id: b.bus_code for b in buses_orm}
        existing_by_route: dict[int, list[str]] = defaultdict(list)
        for s in baseline_scheds:
            if s.bus_id and s.bus_id in bus_id_to_code:
                code = bus_id_to_code[s.bus_id]
                if code not in existing_by_route[s.route_id]:
                    existing_by_route[s.route_id].append(code)

        route_specs: list[SimRouteSpec] = []
        for r in routes_orm:
            ordered = sorted(r.route_stops, key=lambda rs: rs.seq)
            dist_km = sum(rs.distance_km_from_prev for rs in ordered)
            dur_min = sum(rs.seg_time_min for rs in ordered)
            actual_avg = route_hist_by_win.get(r.id, 60.0)
            route_specs.append(
                SimRouteSpec(
                    route_id=r.id,
                    route_code=r.route_code,
                    name=r.name,
                    total_distance_km=round(dist_km, 3),
                    total_duration_min=round(dur_min, 2),
                    is_circular=r.is_circular,
                    min_headway_min=r.min_headway_min,
                    max_headway_min=r.max_headway_min,
                    target_load_factor=r.target_load_factor,
                    actual_historical_avg_pax=actual_avg,
                    base_demand_pax=actual_avg,
                    existing_bus_codes=existing_by_route.get(r.id, []),
                )
            )

        bus_inputs: list[BusInput] = []
        for b in buses_orm:
            try:
                allowed = json.loads(b.allowed_route_codes_json or "[]")
            except ValueError:
                allowed = []
            bus_inputs.append(
                BusInput(
                    bus_id=b.id,
                    bus_code=b.bus_code,
                    vehicle_type=b.vehicle_type,
                    capacity=b.capacity,
                    seated_capacity=b.seated_capacity,
                    status=b.status,
                    allowed_route_codes=allowed,
                    operating_cost_per_km=b.operating_cost_per_km,
                    co2_g_per_km=b.co2_g_per_km,
                    max_range_km=b.max_range_km,
                )
            )

        result = run_interactive_simulation(
            route_specs,
            bus_inputs,
            peak_period=payload.peak_period,
            global_demand_multiplier=payload.global_demand_multiplier,
            route_demand_multipliers=payload.route_demand_multipliers,
            custom_route_demand=payload.custom_route_demand,
            available_bus_count=payload.available_bus_count,
            unavailable_bus_codes=payload.unavailable_bus_codes,
            trigger_reallocation=payload.trigger_reallocation,
            seed=payload.seed,
        )

        session_id: int | None = None
        if payload.save_session:
            sess = SimulationSession(
                name=payload.name or f"Simulation: {peak_cfg['label']}",
                peak_period=payload.peak_period,
                seed=payload.seed,
                parameters_json=json.dumps(payload.model_dump()),
                result_json=json.dumps(result),
            )
            self.db.add(sess)
            self.db.commit()
            self.db.refresh(sess)
            session_id = sess.id

        return SimulationRunResponse(session_id=session_id, **result)

    def list_sessions(self, limit: int = 25) -> list[SimulationSessionSummary]:
        stmt = (
            select(SimulationSession)
            .order_by(SimulationSession.created_at.desc(), SimulationSession.id.desc())
            .limit(limit)
        )
        return [
            SimulationSessionSummary(
                id=s.id,
                name=s.name,
                peak_period=s.peak_period,
                seed=s.seed,
                created_at=s.created_at,
            )
            for s in self.db.scalars(stmt).all()
        ]

    def get_session(self, session_id: int) -> SimulationRunResponse:
        sess = self.db.get(SimulationSession, session_id)
        if sess is None:
            raise NotFoundError(f"Simulation session {session_id} not found")
        data = json.loads(sess.result_json)
        return SimulationRunResponse(session_id=sess.id, **data)
