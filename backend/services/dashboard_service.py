"""Business logic for Admin Dashboard KPIs & network statistics."""

from __future__ import annotations

import json
from collections import Counter, defaultdict

from sqlalchemy.orm import Session

from backend.repositories.allocation_repo import AllocationRepository
from backend.repositories.demand_repo import DemandRepository
from backend.repositories.network_repo import NetworkRepository
from backend.schemas.dashboard import (
    DashboardStatsResponse,
    FleetStatusBreakdown,
    FleetTypeBreakdown,
    RouteLoadSnapshot,
)
from backend.services.allocation_service import AllocationService


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.net_repo = NetworkRepository(db)
        self.demand_repo = DemandRepository(db)
        self.alloc_repo = AllocationRepository(db)
        self.alloc_svc = AllocationService(db)

    def get_stats(self) -> DashboardStatsResponse:
        buses = self.net_repo.list_buses()
        routes = self.net_repo.list_routes()
        stops = self.net_repo.list_stops()
        trips_by_route = self.net_repo.scheduled_trip_counts_by_route()
        total_trips = sum(trips_by_route.values())

        status_counts: Counter[str] = Counter(b.status for b in buses)
        type_counts: Counter[str] = Counter()
        type_caps: dict[str, int] = defaultdict(int)
        route_cap_sum: dict[str, int] = defaultdict(int)
        route_bus_cnt: Counter[str] = Counter()

        for b in buses:
            type_counts[b.vehicle_type] += 1
            type_caps[b.vehicle_type] += b.capacity
            if b.status in ("active", "reserve"):
                try:
                    allowed = json.loads(b.allowed_route_codes_json or "[]")
                except ValueError:
                    allowed = []
                for code in allowed:
                    u = str(code).upper()
                    route_bus_cnt[u] += 1
                    route_cap_sum[u] += b.capacity

        agg = self.demand_repo.aggregate_overview()
        n_days = max(1, agg["n_days"]) if agg["n_days"] > 0 else 1
        avg_daily = round(agg["total_boardings"] / agg["n_days"], 1) if agg["n_days"] > 0 else 0.0

        hourly_demand = [
            {
                "hour": h,
                "hour_label": f"{h:02d}:00",
                "avg_boardings": round(avg_b, 1),
                "total_boardings": round(sum_b, 1),
            }
            for h, avg_b, sum_b, _ in agg["hourly"]
        ]
        peak_hour = max(hourly_demand, key=lambda p: p["total_boardings"], default=None)

        route_demand_map = {
            rid: (total_b, peak_w) for rid, _rc, _rn, _c, total_b, _avg, peak_w in agg["by_route"]
        }
        peak_route_code = agg["by_route"][0][1] if agg["by_route"] else None

        route_snapshots: list[RouteLoadSnapshot] = []
        for r in routes:
            total_b, peak_w = route_demand_map.get(r.id, (0.0, 0.0))
            assigned = route_bus_cnt.get(r.route_code.upper(), 0)
            # Rough peak load estimate comparing peak stop-window boardings vs. route fleet wave capacity
            cap_total = route_cap_sum.get(r.route_code.upper(), 0)
            est_load = min(160.0, (peak_w / (cap_total / max(1, assigned) * 1.0)) * 100.0) if (cap_total > 0 and assigned > 0) else 0.0
            route_snapshots.append(
                RouteLoadSnapshot(
                    route_id=r.id,
                    route_code=r.route_code,
                    route_name=r.name,
                    color_hex=r.color_hex,
                    assigned_buses=assigned,
                    total_trips=trips_by_route.get(r.id, 0),
                    avg_daily_boardings=round(total_b / n_days, 1) if agg["n_days"] > 0 else 0.0,
                    peak_window_boardings=round(peak_w, 1),
                    estimated_load_pct=round(est_load, 1),
                )
            )

        alert_counts = self.alloc_repo.alert_counts()
        recent_alerts = self.alloc_svc.list_alerts(unresolved_only=True, limit=10)
        latest_run = self.alloc_repo.latest_run()

        warnings: list[str] = []
        if status_counts["breakdown"] > 0:
            warnings.append(f"{status_counts['breakdown']} bus(es) currently marked as breakdown.")
        if status_counts["maintenance"] > 0:
            warnings.append(f"{status_counts['maintenance']} bus(es) currently in maintenance.")
        for snap in route_snapshots:
            if snap.assigned_buses == 0:
                warnings.append(f"Route {snap.route_code} has no active buses assigned.")

        return DashboardStatsResponse(
            total_buses=len(buses),
            active_buses=status_counts["active"],
            maintenance_buses=status_counts["maintenance"],
            breakdown_buses=status_counts["breakdown"],
            reserve_buses=status_counts["reserve"],
            total_fleet_capacity=sum(b.capacity for b in buses),
            total_routes=len(routes),
            active_routes=sum(1 for r in routes if r.is_active),
            total_stops=len(stops),
            total_scheduled_trips=total_trips,
            demand_records=agg["total_records"],
            avg_daily_passengers=avg_daily,
            latest_date_passengers=round(agg["latest_date_boardings"], 1),
            peak_hour_label=peak_hour["hour_label"] if peak_hour else "--:--",
            peak_route_code=peak_route_code,
            active_alerts_total=alert_counts["total"],
            high_severity_alerts=alert_counts["high"],
            medium_severity_alerts=alert_counts["medium"],
            low_severity_alerts=alert_counts["low"],
            latest_allocation_run_id=latest_run.id if latest_run else None,
            latest_allocation_status=latest_run.status if latest_run else None,
            fleet_by_status=[
                FleetStatusBreakdown(status=s, count=status_counts.get(s, 0))
                for s in ("active", "reserve", "maintenance", "breakdown")
            ],
            fleet_by_type=[
                FleetTypeBreakdown(
                    vehicle_type=vt,
                    count=cnt,
                    total_capacity=type_caps[vt],
                )
                for vt, cnt in sorted(type_counts.items())
            ],
            route_snapshots=route_snapshots,
            hourly_demand=hourly_demand,
            recent_alerts=recent_alerts,
            warnings=warnings,
        )
