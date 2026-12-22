"""Data-access helpers for Fleet Allocation Runs, Alerts, and Scenarios."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.db.schema import Alert, Bus, OptimizationRun, Route, Scenario, Stop


class AllocationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_runs(self, limit: int = 50) -> list[OptimizationRun]:
        stmt = (
            select(OptimizationRun)
            .options(joinedload(OptimizationRun.allocations))
            .order_by(OptimizationRun.created_at.desc(), OptimizationRun.id.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_run(self, run_id: int) -> OptimizationRun | None:
        stmt = (
            select(OptimizationRun)
            .options(joinedload(OptimizationRun.allocations))
            .where(OptimizationRun.id == run_id)
        )
        return self.db.scalars(stmt).unique().first()

    def latest_run(self) -> OptimizationRun | None:
        stmt = (
            select(OptimizationRun)
            .order_by(OptimizationRun.created_at.desc(), OptimizationRun.id.desc())
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def create_run(self, run: OptimizationRun) -> OptimizationRun:
        self.db.add(run)
        self.db.commit()
        return self.get_run(run.id) or run

    def list_alerts(
        self,
        *,
        severity: str | None = None,
        run_id: int | None = None,
        unresolved_only: bool = False,
        limit: int = 100,
    ) -> list[tuple[Alert, str | None, str | None, str | None]]:
        filters = []
        if severity:
            filters.append(Alert.severity == severity)
        if run_id is not None:
            filters.append(Alert.run_id == run_id)
        if unresolved_only:
            filters.append(Alert.is_resolved.is_(False))

        stmt = (
            select(Alert, Route.route_code, Stop.stop_code, Bus.bus_code)
            .outerjoin(Route, Route.id == Alert.route_id)
            .outerjoin(Stop, Stop.id == Alert.stop_id)
            .outerjoin(Bus, Bus.id == Alert.bus_id)
            .where(*filters)
            .order_by(Alert.created_at.desc(), Alert.id.desc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).all())

    def alert_counts(self) -> dict[str, int]:
        stmt = (
            select(Alert.severity, func.count(Alert.id))
            .where(Alert.is_resolved.is_(False))
            .group_by(Alert.severity)
        )
        counts = {"high": 0, "medium": 0, "low": 0}
        for sev, cnt in self.db.execute(stmt).all():
            counts[str(sev)] = int(cnt)
        counts["total"] = sum(counts.values())
        return counts

    def list_scenarios(self) -> list[Scenario]:
        return list(self.db.scalars(select(Scenario).order_by(Scenario.id)).all())

    def get_scenario(self, scenario_id: int) -> Scenario | None:
        return self.db.get(Scenario, scenario_id)
