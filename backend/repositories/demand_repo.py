"""Data-access helpers for historical passenger demand."""

from __future__ import annotations

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from backend.db.schema import DemandHistory, Route, Stop


class DemandRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def query_demand(
        self,
        *,
        route_id: int | None = None,
        stop_id: int | None = None,
        service_date: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        window_start_min: int | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> tuple[int, list[tuple[DemandHistory, str, str, str]]]:
        filters = []
        if route_id is not None:
            filters.append(DemandHistory.route_id == route_id)
        if stop_id is not None:
            filters.append(DemandHistory.stop_id == stop_id)
        if service_date:
            filters.append(DemandHistory.service_date == service_date)
        if date_from:
            filters.append(DemandHistory.service_date >= date_from)
        if date_to:
            filters.append(DemandHistory.service_date <= date_to)
        if window_start_min is not None:
            filters.append(DemandHistory.window_start_min == window_start_min)

        count_stmt = select(func.count(DemandHistory.id)).where(*filters)
        total = int(self.db.scalar(count_stmt) or 0)

        rows_stmt = (
            select(DemandHistory, Route.route_code, Stop.stop_code, Stop.name)
            .join(Route, Route.id == DemandHistory.route_id)
            .join(Stop, Stop.id == DemandHistory.stop_id)
            .where(*filters)
            .order_by(
                DemandHistory.service_date.desc(),
                DemandHistory.window_start_min.asc(),
                Route.route_code.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = [(rec, rcode, scode, sname) for rec, rcode, scode, sname in self.db.execute(rows_stmt).all()]
        return total, rows

    def bulk_insert(self, records: list[DemandHistory]) -> int:
        self.db.add_all(records)
        self.db.commit()
        return len(records)

    def aggregate_overview(
        self,
        *,
        route_id: int | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict:
        filters = []
        if route_id is not None:
            filters.append(DemandHistory.route_id == route_id)
        if date_from:
            filters.append(DemandHistory.service_date >= date_from)
        if date_to:
            filters.append(DemandHistory.service_date <= date_to)

        meta_stmt = select(
            func.count(DemandHistory.id),
            func.min(DemandHistory.service_date),
            func.max(DemandHistory.service_date),
            func.count(func.distinct(DemandHistory.service_date)),
            func.coalesce(func.sum(DemandHistory.boardings), 0.0),
        ).where(*filters)
        total_records, dmin, dmax, n_days, total_pax = self.db.execute(meta_stmt).one()

        hour_expr = cast(DemandHistory.window_start_min / 60, Integer).label("hour")
        hourly_stmt = (
            select(
                hour_expr,
                func.avg(DemandHistory.boardings),
                func.sum(DemandHistory.boardings),
                func.avg(DemandHistory.alightings),
            )
            .where(*filters)
            .group_by(hour_expr)
            .order_by(hour_expr)
        )
        hourly = [
            (int(h), float(avg_b or 0.0), float(sum_b or 0.0), float(avg_a or 0.0))
            for h, avg_b, sum_b, avg_a in self.db.execute(hourly_stmt).all()
        ]

        route_stmt = (
            select(
                Route.id,
                Route.route_code,
                Route.name,
                Route.color_hex,
                func.sum(DemandHistory.boardings),
                func.avg(DemandHistory.boardings),
                func.max(DemandHistory.boardings),
            )
            .join(Route, Route.id == DemandHistory.route_id)
            .where(*filters)
            .group_by(Route.id, Route.route_code, Route.name, Route.color_hex)
            .order_by(func.sum(DemandHistory.boardings).desc())
        )
        by_route = [
            (int(rid), rcode, rname, color, float(s or 0), float(a or 0), float(m or 0))
            for rid, rcode, rname, color, s, a, m in self.db.execute(route_stmt).all()
        ]

        stop_stmt = (
            select(
                Stop.id,
                Stop.stop_code,
                Stop.name,
                Stop.zone_type,
                Stop.latitude,
                Stop.longitude,
                func.sum(DemandHistory.boardings),
                func.avg(DemandHistory.boardings),
            )
            .join(Stop, Stop.id == DemandHistory.stop_id)
            .where(*filters)
            .group_by(Stop.id, Stop.stop_code, Stop.name, Stop.zone_type, Stop.latitude, Stop.longitude)
            .order_by(func.sum(DemandHistory.boardings).desc())
            .limit(10)
        )
        top_stops = [
            (int(sid), scode, sname, zone, float(lat), float(lon), float(s or 0), float(a or 0))
            for sid, scode, sname, zone, lat, lon, s, a in self.db.execute(stop_stmt).all()
        ]

        latest_date_pax = 0.0
        if dmax:
            latest_stmt = select(func.coalesce(func.sum(DemandHistory.boardings), 0.0)).where(
                DemandHistory.service_date == dmax, *filters
            )
            latest_date_pax = float(self.db.scalar(latest_stmt) or 0.0)

        return {
            "total_records": int(total_records or 0),
            "date_min": dmin,
            "date_max": dmax,
            "n_days": int(n_days or 0),
            "total_boardings": float(total_pax or 0.0),
            "latest_date_boardings": latest_date_pax,
            "hourly": hourly,
            "by_route": by_route,
            "top_stops": top_stops,
        }

    def avg_daily_boardings_by_stop(self) -> dict[int, float]:
        days = int(self.db.scalar(select(func.count(func.distinct(DemandHistory.service_date)))) or 0)
        if days == 0:
            return {}
        stmt = (
            select(DemandHistory.stop_id, func.sum(DemandHistory.boardings))
            .group_by(DemandHistory.stop_id)
        )
        return {int(sid): round(float(total or 0.0) / days, 1) for sid, total in self.db.execute(stmt).all()}
