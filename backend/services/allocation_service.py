"""Business logic for Fleet Allocation runs, Alerts, and Scenarios."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from backend.db.schema import AllocationItem, OptimizationRun
from backend.repositories.allocation_repo import AllocationRepository
from backend.repositories.network_repo import NetworkRepository
from backend.schemas.allocation import (
    AllocationItemOut,
    FleetAllocationRunCreate,
    FleetAllocationRunDetailOut,
    FleetAllocationRunOut,
)
from backend.schemas.dashboard import AlertOut, ScenarioOut
from core.exceptions import NotFoundError
from core.time_utils import format_minutes


def _load_json(raw: str | None, default):
    try:
        return json.loads(raw) if raw else default
    except ValueError:
        return default


class AllocationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AllocationRepository(db)
        self.net_repo = NetworkRepository(db)

    def _to_run_out(self, run: OptimizationRun) -> FleetAllocationRunOut:
        return FleetAllocationRunOut(
            id=run.id,
            name=run.name,
            scenario_id=run.scenario_id,
            target_date=run.target_date,
            solver_type=run.solver_type,
            status=run.status,
            objective_weights=_load_json(run.objective_weights_json, {}),
            objective_baseline=run.objective_baseline,
            objective_optimized=run.objective_optimized,
            baseline_metrics=_load_json(run.baseline_metrics_json, {}),
            optimized_metrics=_load_json(run.optimized_metrics_json, {}),
            comparison=_load_json(run.comparison_json, []),
            validation=_load_json(run.validation_json, {}),
            explanation_summary=run.explanation_summary,
            solve_time_sec=run.solve_time_sec,
            is_applied=run.is_applied,
            allocation_count=len(run.allocations),
            created_at=run.created_at,
        )

    def _to_run_detail(self, run: OptimizationRun) -> FleetAllocationRunDetailOut:
        bus_map = {b.id: b.bus_code for b in self.net_repo.list_buses()}
        route_map = {r.id: r.route_code for r in self.net_repo.list_routes()}
        base = self._to_run_out(run).model_dump()
        items = [
            AllocationItemOut(
                id=a.id,
                action_type=a.action_type,
                trip_code=a.trip_code,
                bus_id=a.bus_id,
                bus_code=bus_map.get(a.bus_id) if a.bus_id else None,
                from_route_id=a.from_route_id,
                from_route_code=route_map.get(a.from_route_id) if a.from_route_id else None,
                to_route_id=a.to_route_id,
                to_route_code=route_map.get(a.to_route_id) if a.to_route_id else None,
                departure_min=a.departure_min,
                departure_label=format_minutes(a.departure_min) if a.departure_min is not None else None,
                prev_departure_min=a.prev_departure_min,
                allocated_buses=a.allocated_buses,
                headway_min=a.headway_min,
                time_block=a.time_block,
                reason=a.reason,
                tradeoff=a.tradeoff,
                constraints_ok=a.constraints_ok,
            )
            for a in run.allocations
        ]
        return FleetAllocationRunDetailOut(**base, allocations=items)

    def list_runs(self, limit: int = 50) -> list[FleetAllocationRunOut]:
        return [self._to_run_out(r) for r in self.repo.list_runs(limit=limit)]

    def get_run(self, run_id: int) -> FleetAllocationRunDetailOut:
        run = self.repo.get_run(run_id)
        if run is None:
            raise NotFoundError(f"Fleet allocation run with id {run_id} not found")
        return self._to_run_detail(run)

    def create_run(self, payload: FleetAllocationRunCreate) -> FleetAllocationRunDetailOut:
        if payload.scenario_id is not None and self.repo.get_scenario(payload.scenario_id) is None:
            raise NotFoundError(f"Scenario with id {payload.scenario_id} not found")

        bus_ids = {b.id for b in self.net_repo.list_buses()}
        route_ids = {r.id for r in self.net_repo.list_routes()}
        items: list[AllocationItem] = []
        for a in payload.allocations:
            if a.bus_id is not None and a.bus_id not in bus_ids:
                raise NotFoundError(f"Bus with id {a.bus_id} not found")
            if a.from_route_id is not None and a.from_route_id not in route_ids:
                raise NotFoundError(f"Route with id {a.from_route_id} not found")
            if a.to_route_id is not None and a.to_route_id not in route_ids:
                raise NotFoundError(f"Route with id {a.to_route_id} not found")
            items.append(AllocationItem(**a.model_dump()))

        run = OptimizationRun(
            name=payload.name,
            scenario_id=payload.scenario_id,
            target_date=payload.target_date,
            solver_type=payload.solver_type,
            status="planned",
            objective_weights_json=json.dumps(payload.objective_weights),
            explanation_summary=payload.explanation_summary,
            allocations=items,
        )
        saved = self.repo.create_run(run)
        return self._to_run_detail(saved)

    def list_alerts(
        self,
        *,
        severity: str | None = None,
        run_id: int | None = None,
        unresolved_only: bool = False,
        limit: int = 100,
    ) -> list[AlertOut]:
        rows = self.repo.list_alerts(
            severity=severity,
            run_id=run_id,
            unresolved_only=unresolved_only,
            limit=limit,
        )
        return [
            AlertOut(
                id=a.id,
                run_id=a.run_id,
                severity=a.severity,
                alert_type=a.alert_type,
                route_id=a.route_id,
                route_code=rcode,
                stop_id=a.stop_id,
                stop_code=scode,
                bus_id=a.bus_id,
                bus_code=bcode,
                metric_value=a.metric_value,
                message=a.message,
                is_resolved=a.is_resolved,
                created_at=a.created_at,
            )
            for a, rcode, scode, bcode in rows
        ]

    def list_scenarios(self) -> list[ScenarioOut]:
        return [
            ScenarioOut(
                id=s.id,
                name=s.name,
                description=s.description,
                config=_load_json(s.config_json, {}),
                is_builtin=s.is_builtin,
                created_at=s.created_at,
            )
            for s in self.repo.list_scenarios()
        ]
