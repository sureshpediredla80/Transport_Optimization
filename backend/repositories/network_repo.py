"""Data-access helpers for Stops, Routes, RouteStops, Buses, and Schedules."""

from __future__ import annotations

import json
from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.db.schema import Bus, Route, RouteStop, Schedule, Stop


class NetworkRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ── Stops ────────────────────────────────────────────────────────────────
    def list_stops(self, zone_type: str | None = None, is_depot: bool | None = None) -> list[Stop]:
        stmt = select(Stop).order_by(Stop.stop_code)
        if zone_type:
            stmt = stmt.where(Stop.zone_type == zone_type)
        if is_depot is not None:
            stmt = stmt.where(Stop.is_depot == is_depot)
        return list(self.db.scalars(stmt).all())

    def get_stop(self, stop_id: int) -> Stop | None:
        return self.db.get(Stop, stop_id)

    def get_stop_by_code(self, stop_code: str) -> Stop | None:
        stmt = select(Stop).where(Stop.stop_code == stop_code.strip().upper())
        return self.db.scalars(stmt).first()

    def count_route_references_for_stop(self, stop_id: int) -> int:
        stmt = select(func.count(RouteStop.id)).where(RouteStop.stop_id == stop_id)
        return int(self.db.scalar(stmt) or 0)

    def create_stop(self, stop: Stop) -> Stop:
        self.db.add(stop)
        self.db.commit()
        self.db.refresh(stop)
        return stop

    def delete_stop(self, stop: Stop) -> None:
        self.db.delete(stop)
        self.db.commit()

    # ── Routes ───────────────────────────────────────────────────────────────
    def list_routes(self, is_active: bool | None = None) -> list[Route]:
        stmt = (
            select(Route)
            .options(joinedload(Route.route_stops).joinedload(RouteStop.stop))
            .order_by(Route.route_code)
        )
        if is_active is not None:
            stmt = stmt.where(Route.is_active == is_active)
        return list(self.db.scalars(stmt).unique().all())

    def get_route(self, route_id: int) -> Route | None:
        stmt = (
            select(Route)
            .options(joinedload(Route.route_stops).joinedload(RouteStop.stop))
            .where(Route.id == route_id)
        )
        return self.db.scalars(stmt).unique().first()

    def get_route_by_code(self, route_code: str) -> Route | None:
        stmt = (
            select(Route)
            .options(joinedload(Route.route_stops).joinedload(RouteStop.stop))
            .where(Route.route_code == route_code.strip().upper())
        )
        return self.db.scalars(stmt).unique().first()

    def create_route(self, route: Route) -> Route:
        self.db.add(route)
        self.db.commit()
        return self.get_route(route.id) or route

    def delete_route(self, route: Route) -> None:
        self.db.delete(route)
        self.db.commit()

    def assigned_bus_counts_by_route_code(self) -> dict[str, int]:
        buses = self.db.scalars(select(Bus.allowed_route_codes_json)).all()
        counts: Counter[str] = Counter()
        for raw in buses:
            try:
                codes = json.loads(raw or "[]")
            except ValueError:
                codes = []
            for code in codes:
                counts[str(code).upper()] += 1
        return dict(counts)

    # ── Buses ────────────────────────────────────────────────────────────────
    def list_buses(
        self,
        status: str | None = None,
        vehicle_type: str | None = None,
        route_code: str | None = None,
    ) -> list[Bus]:
        stmt = select(Bus).options(joinedload(Bus.depot_stop)).order_by(Bus.bus_code)
        if status:
            stmt = stmt.where(Bus.status == status)
        if vehicle_type:
            stmt = stmt.where(Bus.vehicle_type == vehicle_type)
        buses = list(self.db.scalars(stmt).unique().all())
        if route_code:
            target = route_code.strip().upper()
            filtered: list[Bus] = []
            for b in buses:
                try:
                    allowed = {c.upper() for c in json.loads(b.allowed_route_codes_json or "[]")}
                except ValueError:
                    allowed = set()
                if target in allowed:
                    filtered.append(b)
            return filtered
        return buses

    def get_bus(self, bus_id: int) -> Bus | None:
        stmt = select(Bus).options(joinedload(Bus.depot_stop)).where(Bus.id == bus_id)
        return self.db.scalars(stmt).unique().first()

    def get_bus_by_code(self, bus_code: str) -> Bus | None:
        stmt = select(Bus).where(Bus.bus_code == bus_code.strip().upper())
        return self.db.scalars(stmt).first()

    def scheduled_trip_counts_by_bus(self, plan_name: str = "baseline") -> dict[int, int]:
        stmt = (
            select(Schedule.bus_id, func.count(Schedule.id))
            .where(Schedule.plan_name == plan_name, Schedule.bus_id.is_not(None))
            .group_by(Schedule.bus_id)
        )
        return {int(bus_id): int(cnt) for bus_id, cnt in self.db.execute(stmt).all()}

    def scheduled_trip_counts_by_route(self, plan_name: str = "baseline") -> dict[int, int]:
        stmt = (
            select(Schedule.route_id, func.count(Schedule.id))
            .where(Schedule.plan_name == plan_name)
            .group_by(Schedule.route_id)
        )
        return {int(route_id): int(cnt) for route_id, cnt in self.db.execute(stmt).all()}

    def total_scheduled_trips(self, plan_name: str = "baseline") -> int:
        stmt = select(func.count(Schedule.id)).where(Schedule.plan_name == plan_name)
        return int(self.db.scalar(stmt) or 0)

    def create_bus(self, bus: Bus) -> Bus:
        self.db.add(bus)
        self.db.commit()
        return self.get_bus(bus.id) or bus

    def delete_bus(self, bus: Bus) -> None:
        self.db.delete(bus)
        self.db.commit()
