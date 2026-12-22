"""Business logic for passenger demand querying, ingestion, and aggregation."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.db.schema import DemandHistory
from backend.repositories.demand_repo import DemandRepository
from backend.repositories.network_repo import NetworkRepository
from backend.schemas.demand import (
    DemandBulkCreate,
    DemandListResponse,
    DemandRecordCreate,
    DemandRecordOut,
    DemandSummaryResponse,
    HourlyDemandPoint,
    RouteDemandSummary,
    StopDemandSummary,
)
from core.exceptions import NotFoundError
from core.time_utils import format_minutes


class DemandService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = DemandRepository(db)
        self.net_repo = NetworkRepository(db)

    def _resolve_route_id(self, route_code: str | None) -> int | None:
        if not route_code:
            return None
        route = self.net_repo.get_route_by_code(route_code)
        if route is None:
            raise NotFoundError(f"Route with code '{route_code}' not found")
        return route.id

    def _resolve_stop_id(self, stop_code: str | None) -> int | None:
        if not stop_code:
            return None
        stop = self.net_repo.get_stop_by_code(stop_code)
        if stop is None:
            raise NotFoundError(f"Stop with code '{stop_code}' not found")
        return stop.id

    def list_demand(
        self,
        *,
        route_code: str | None = None,
        stop_code: str | None = None,
        service_date: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        window_start_min: int | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> DemandListResponse:
        route_id = self._resolve_route_id(route_code)
        stop_id = self._resolve_stop_id(stop_code)
        total, rows = self.repo.query_demand(
            route_id=route_id,
            stop_id=stop_id,
            service_date=service_date,
            date_from=date_from,
            date_to=date_to,
            window_start_min=window_start_min,
            limit=limit,
            offset=offset,
        )
        items = [
            DemandRecordOut(
                id=rec.id,
                timestamp_iso=rec.timestamp_iso,
                service_date=rec.service_date,
                day_of_week=rec.day_of_week,
                window_start_min=rec.window_start_min,
                window_label=format_minutes(rec.window_start_min),
                window_width_min=rec.window_width_min,
                route_id=rec.route_id,
                route_code=rcode,
                stop_id=rec.stop_id,
                stop_code=scode,
                stop_name=sname,
                boardings=round(rec.boardings, 1),
                alightings=round(rec.alightings, 1),
                weather_code=rec.weather_code,
                temperature_c=rec.temperature_c,
                rainfall_mm=rec.rainfall_mm,
                is_holiday=rec.is_holiday,
                event_intensity=rec.event_intensity,
                data_source=rec.data_source,
            )
            for rec, rcode, scode, sname in rows
        ]
        return DemandListResponse(total=total, limit=limit, offset=offset, items=items)

    def _build_orm_record(
        self,
        item: DemandRecordCreate,
        route_map: dict[str, int],
        stop_map: dict[str, int],
    ) -> DemandHistory:
        rcode = item.route_code.strip().upper()
        scode = item.stop_code.strip().upper()
        if rcode not in route_map:
            raise NotFoundError(f"Route with code '{rcode}' not found")
        if scode not in stop_map:
            raise NotFoundError(f"Stop with code '{scode}' not found")
        hh, mm = divmod(item.window_start_min, 60)
        ts_iso = f"{item.service_date.isoformat()}T{hh:02d}:{mm:02d}:00"
        return DemandHistory(
            timestamp_iso=ts_iso,
            service_date=item.service_date.isoformat(),
            day_of_week=item.service_date.weekday(),
            window_start_min=item.window_start_min,
            window_width_min=item.window_width_min,
            route_id=route_map[rcode],
            stop_id=stop_map[scode],
            boardings=item.boardings,
            alightings=item.alightings,
            weather_code=item.weather_code,
            temperature_c=item.temperature_c,
            rainfall_mm=item.rainfall_mm,
            is_holiday=item.is_holiday,
            event_intensity=item.event_intensity,
            data_source=item.data_source,
        )

    def create_records(self, payload: DemandBulkCreate) -> int:
        route_map = {r.route_code.upper(): r.id for r in self.net_repo.list_routes()}
        stop_map = {s.stop_code.upper(): s.id for s in self.net_repo.list_stops()}
        records = [self._build_orm_record(item, route_map, stop_map) for item in payload.records]
        return self.repo.bulk_insert(records)

    def get_summary(
        self,
        *,
        route_code: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> DemandSummaryResponse:
        route_id = self._resolve_route_id(route_code)
        agg = self.repo.aggregate_overview(route_id=route_id, date_from=date_from, date_to=date_to)
        n_days = agg["n_days"]
        avg_daily = round(agg["total_boardings"] / n_days, 1) if n_days > 0 else 0.0

        hourly_points = [
            HourlyDemandPoint(
                hour=h,
                hour_label=f"{h:02d}:00",
                avg_boardings=round(avg_b, 1),
                total_boardings=round(sum_b, 1),
                avg_alightings=round(avg_a, 1),
            )
            for h, avg_b, sum_b, avg_a in agg["hourly"]
        ]
        peak = max(hourly_points, key=lambda p: p.total_boardings, default=None)

        by_route = [
            RouteDemandSummary(
                route_id=rid,
                route_code=rcode,
                route_name=rname,
                color_hex=color,
                total_boardings=round(s, 1),
                avg_window_boardings=round(a, 1),
                peak_window_boardings=round(m, 1),
            )
            for rid, rcode, rname, color, s, a, m in agg["by_route"]
        ]
        top_stops = [
            StopDemandSummary(
                stop_id=sid,
                stop_code=scode,
                stop_name=sname,
                zone_type=zone,
                latitude=lat,
                longitude=lon,
                total_boardings=round(s, 1),
                avg_window_boardings=round(a, 1),
            )
            for sid, scode, sname, zone, lat, lon, s, a in agg["top_stops"]
        ]
        return DemandSummaryResponse(
            total_records=agg["total_records"],
            date_range_start=agg["date_min"],
            date_range_end=agg["date_max"],
            total_boardings=round(agg["total_boardings"], 1),
            avg_daily_boardings=avg_daily,
            peak_hour=peak.hour if peak else None,
            peak_hour_label=peak.hour_label if peak else "--:--",
            hourly_profile=hourly_points,
            by_route=by_route,
            top_stops=top_stops,
        )
