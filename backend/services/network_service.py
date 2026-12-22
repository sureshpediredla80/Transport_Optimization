"""Business logic for Stops, Routes, Buses, and Map Topology."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from backend.db.schema import Bus, Route, RouteStop, Stop
from backend.repositories.demand_repo import DemandRepository
from backend.repositories.network_repo import NetworkRepository
from backend.schemas.dashboard import MapRoutePath, MapStopNode, MapTopologyResponse
from backend.schemas.network import (
    BusCreate,
    BusOut,
    BusUpdate,
    RouteCreate,
    RouteOut,
    RouteStopInput,
    RouteStopOut,
    RouteUpdate,
    StopCreate,
    StopOut,
    StopUpdate,
)
from core.config import get_settings
from core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from core.geo import haversine_km, travel_time_minutes


def _safe_json_list(raw: str | None) -> list[str]:
    try:
        parsed = json.loads(raw or "[]")
        return [str(x) for x in parsed] if isinstance(parsed, list) else []
    except ValueError:
        return []


class NetworkService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = NetworkRepository(db)
        self.settings = get_settings()

    # ── Serialization helpers ────────────────────────────────────────────────
    def _to_route_out(self, route: Route, assigned_counts: dict[str, int] | None = None) -> RouteOut:
        counts = assigned_counts if assigned_counts is not None else self.repo.assigned_bus_counts_by_route_code()
        ordered = sorted(route.route_stops, key=lambda rs: rs.seq)
        stops_out = [
            RouteStopOut(
                id=rs.id,
                stop_id=rs.stop_id,
                stop_code=rs.stop.stop_code,
                stop_name=rs.stop.name,
                latitude=rs.stop.latitude,
                longitude=rs.stop.longitude,
                zone_type=rs.stop.zone_type,
                seq=rs.seq,
                distance_km_from_prev=round(rs.distance_km_from_prev, 3),
                seg_time_min=round(rs.seg_time_min, 2),
                alight_probability=rs.alight_probability,
                base_dwell_sec=rs.base_dwell_sec,
            )
            for rs in ordered
        ]
        total_dist = round(sum(rs.distance_km_from_prev for rs in ordered), 3)
        total_dur = round(sum(rs.seg_time_min for rs in ordered), 2)
        return RouteOut(
            id=route.id,
            route_code=route.route_code,
            name=route.name,
            description=route.description,
            color_hex=route.color_hex,
            is_circular=route.is_circular,
            is_active=route.is_active,
            min_headway_min=route.min_headway_min,
            max_headway_min=route.max_headway_min,
            target_load_factor=route.target_load_factor,
            total_distance_km=total_dist,
            total_duration_min=total_dur,
            stop_count=len(stops_out),
            assigned_bus_count=counts.get(route.route_code.upper(), 0),
            stops=stops_out,
            created_at=route.created_at,
            updated_at=route.updated_at,
        )

    def _to_bus_out(self, bus: Bus, trip_counts: dict[int, int] | None = None) -> BusOut:
        counts = trip_counts if trip_counts is not None else self.repo.scheduled_trip_counts_by_bus()
        return BusOut(
            id=bus.id,
            bus_code=bus.bus_code,
            vehicle_type=bus.vehicle_type,
            capacity=bus.capacity,
            seated_capacity=bus.seated_capacity,
            depot_stop_id=bus.depot_stop_id,
            depot_stop_code=bus.depot_stop.stop_code if bus.depot_stop else None,
            depot_stop_name=bus.depot_stop.name if bus.depot_stop else None,
            allowed_route_codes=_safe_json_list(bus.allowed_route_codes_json),
            status=bus.status,
            operating_cost_per_km=bus.operating_cost_per_km,
            co2_g_per_km=bus.co2_g_per_km,
            max_range_km=bus.max_range_km,
            scheduled_trips_count=counts.get(bus.id, 0),
            created_at=bus.created_at,
            updated_at=bus.updated_at,
        )

    def _build_route_stops(self, inputs: list[RouteStopInput]) -> list[RouteStop]:
        ordered = sorted(inputs, key=lambda x: x.seq)
        resolved: list[tuple[RouteStopInput, Stop]] = []
        for item in ordered:
            stop = (
                self.repo.get_stop(item.stop_id)
                if item.stop_id is not None
                else self.repo.get_stop_by_code(item.stop_code or "")
            )
            if stop is None:
                ref = item.stop_id if item.stop_id is not None else item.stop_code
                raise NotFoundError(f"Stop '{ref}' not found", details={"stop_ref": ref})
            resolved.append((item, stop))

        built: list[RouteStop] = []
        prev_stop: Stop | None = None
        for idx, (item, stop) in enumerate(resolved):
            if idx == 0 or prev_stop is None:
                dist_km = 0.0
                seg_min = 0.0 if item.seg_time_min is None else float(item.seg_time_min)
            else:
                dist_km = haversine_km(
                    prev_stop.latitude,
                    prev_stop.longitude,
                    stop.latitude,
                    stop.longitude,
                    circuity=self.settings.road_circuity_factor,
                )
                if item.seg_time_min is not None:
                    seg_min = float(item.seg_time_min)
                else:
                    seg_min = travel_time_minutes(dist_km, self.settings.default_service_speed_kmh)
            built.append(
                RouteStop(
                    stop_id=stop.id,
                    seq=idx,
                    distance_km_from_prev=round(dist_km, 4),
                    seg_time_min=round(seg_min, 2),
                    alight_probability=item.alight_probability,
                    base_dwell_sec=item.base_dwell_sec,
                )
            )
            prev_stop = stop
        return built

    def _validate_allowed_routes(self, route_codes: list[str]) -> list[str]:
        if not route_codes:
            return []
        known = {r.route_code.upper() for r in self.repo.list_routes()}
        unknown = sorted(set(route_codes) - known)
        if unknown:
            raise ValidationDomainError(
                f"Unknown route code(s) in allowed_route_codes: {', '.join(unknown)}",
                details={"unknown_route_codes": unknown},
            )
        return sorted(set(route_codes))

    # ── Stops CRUD ───────────────────────────────────────────────────────────
    def list_stops(self, zone_type: str | None = None, is_depot: bool | None = None) -> list[StopOut]:
        return [StopOut.model_validate(s) for s in self.repo.list_stops(zone_type, is_depot)]

    def get_stop(self, stop_id: int) -> StopOut:
        stop = self.repo.get_stop(stop_id)
        if stop is None:
            raise NotFoundError(f"Stop with id {stop_id} not found")
        return StopOut.model_validate(stop)

    def create_stop(self, payload: StopCreate) -> StopOut:
        if self.repo.get_stop_by_code(payload.stop_code) is not None:
            raise ConflictError(f"Stop with code '{payload.stop_code}' already exists")
        stop = Stop(**payload.model_dump())
        return StopOut.model_validate(self.repo.create_stop(stop))

    def update_stop(self, stop_id: int, payload: StopUpdate) -> StopOut:
        stop = self.repo.get_stop(stop_id)
        if stop is None:
            raise NotFoundError(f"Stop with id {stop_id} not found")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(stop, field, value)
        self.db.commit()
        self.db.refresh(stop)
        return StopOut.model_validate(stop)

    def delete_stop(self, stop_id: int) -> None:
        stop = self.repo.get_stop(stop_id)
        if stop is None:
            raise NotFoundError(f"Stop with id {stop_id} not found")
        refs = self.repo.count_route_references_for_stop(stop_id)
        if refs > 0:
            raise ConflictError(
                f"Cannot delete stop '{stop.stop_code}': still used in {refs} route stop(s)",
                details={"route_stop_references": refs},
            )
        self.repo.delete_stop(stop)

    # ── Routes CRUD ──────────────────────────────────────────────────────────
    def list_routes(self, is_active: bool | None = None) -> list[RouteOut]:
        counts = self.repo.assigned_bus_counts_by_route_code()
        return [self._to_route_out(r, counts) for r in self.repo.list_routes(is_active)]

    def get_route(self, route_id: int) -> RouteOut:
        route = self.repo.get_route(route_id)
        if route is None:
            raise NotFoundError(f"Route with id {route_id} not found")
        return self._to_route_out(route)

    def create_route(self, payload: RouteCreate) -> RouteOut:
        if self.repo.get_route_by_code(payload.route_code) is not None:
            raise ConflictError(f"Route with code '{payload.route_code}' already exists")
        route = Route(
            route_code=payload.route_code,
            name=payload.name,
            description=payload.description,
            color_hex=payload.color_hex,
            is_circular=payload.is_circular,
            is_active=payload.is_active,
            min_headway_min=payload.min_headway_min,
            max_headway_min=payload.max_headway_min,
            target_load_factor=payload.target_load_factor,
        )
        if payload.stops:
            route.route_stops = self._build_route_stops(payload.stops)
        saved = self.repo.create_route(route)
        return self._to_route_out(saved)

    def update_route(self, route_id: int, payload: RouteUpdate) -> RouteOut:
        route = self.repo.get_route(route_id)
        if route is None:
            raise NotFoundError(f"Route with id {route_id} not found")

        data = payload.model_dump(exclude_unset=True)
        new_stops = data.pop("stops", None)

        min_hw = data.get("min_headway_min", route.min_headway_min)
        max_hw = data.get("max_headway_min", route.max_headway_min)
        if max_hw < min_hw:
            raise ValidationDomainError("max_headway_min must be >= min_headway_min")

        for field, value in data.items():
            setattr(route, field, value)

        if new_stops is not None:
            route.route_stops.clear()
            self.db.flush()
            route.route_stops.extend(self._build_route_stops(payload.stops or []))

        self.db.commit()
        refreshed = self.repo.get_route(route_id)
        return self._to_route_out(refreshed or route)

    def delete_route(self, route_id: int) -> None:
        route = self.repo.get_route(route_id)
        if route is None:
            raise NotFoundError(f"Route with id {route_id} not found")
        self.repo.delete_route(route)

    # ── Buses CRUD ───────────────────────────────────────────────────────────
    def list_buses(
        self,
        status: str | None = None,
        vehicle_type: str | None = None,
        route_code: str | None = None,
    ) -> list[BusOut]:
        trip_counts = self.repo.scheduled_trip_counts_by_bus()
        return [
            self._to_bus_out(b, trip_counts)
            for b in self.repo.list_buses(status=status, vehicle_type=vehicle_type, route_code=route_code)
        ]

    def get_bus(self, bus_id: int) -> BusOut:
        bus = self.repo.get_bus(bus_id)
        if bus is None:
            raise NotFoundError(f"Bus with id {bus_id} not found")
        return self._to_bus_out(bus)

    def create_bus(self, payload: BusCreate) -> BusOut:
        if self.repo.get_bus_by_code(payload.bus_code) is not None:
            raise ConflictError(f"Bus with code '{payload.bus_code}' already exists")
        if payload.depot_stop_id is not None and self.repo.get_stop(payload.depot_stop_id) is None:
            raise NotFoundError(f"Depot stop with id {payload.depot_stop_id} not found")
        allowed = self._validate_allowed_routes(payload.allowed_route_codes)

        bus = Bus(
            bus_code=payload.bus_code,
            vehicle_type=payload.vehicle_type,
            capacity=payload.capacity,
            seated_capacity=payload.seated_capacity or payload.capacity,
            depot_stop_id=payload.depot_stop_id,
            allowed_route_codes_json=json.dumps(allowed),
            status=payload.status,
            operating_cost_per_km=payload.operating_cost_per_km,
            co2_g_per_km=payload.co2_g_per_km,
            max_range_km=payload.max_range_km,
        )
        return self._to_bus_out(self.repo.create_bus(bus))

    def update_bus(self, bus_id: int, payload: BusUpdate) -> BusOut:
        bus = self.repo.get_bus(bus_id)
        if bus is None:
            raise NotFoundError(f"Bus with id {bus_id} not found")

        data = payload.model_dump(exclude_unset=True)
        new_cap = data.get("capacity", bus.capacity)
        new_seated = data.get("seated_capacity", bus.seated_capacity)
        if new_seated > new_cap:
            raise ValidationDomainError("seated_capacity cannot exceed total capacity")

        if "depot_stop_id" in data and data["depot_stop_id"] is not None:
            if self.repo.get_stop(data["depot_stop_id"]) is None:
                raise NotFoundError(f"Depot stop with id {data['depot_stop_id']} not found")

        if "allowed_route_codes" in data:
            allowed = self._validate_allowed_routes(data.pop("allowed_route_codes") or [])
            bus.allowed_route_codes_json = json.dumps(allowed)

        for field, value in data.items():
            setattr(bus, field, value)

        self.db.commit()
        refreshed = self.repo.get_bus(bus_id)
        return self._to_bus_out(refreshed or bus)

    def set_bus_status(self, bus_id: int, status: str) -> BusOut:
        bus = self.repo.get_bus(bus_id)
        if bus is None:
            raise NotFoundError(f"Bus with id {bus_id} not found")
        bus.status = status
        self.db.commit()
        refreshed = self.repo.get_bus(bus_id)
        return self._to_bus_out(refreshed or bus)

    def delete_bus(self, bus_id: int) -> None:
        bus = self.repo.get_bus(bus_id)
        if bus is None:
            raise NotFoundError(f"Bus with id {bus_id} not found")
        self.repo.delete_bus(bus)

    # ── Map topology ─────────────────────────────────────────────────────────
    def get_map_topology(self) -> MapTopologyResponse:
        stop_demand = DemandRepository(self.db).avg_daily_boardings_by_stop()
        stops = self.repo.list_stops()
        stop_nodes = [
            MapStopNode(
                id=s.id,
                stop_code=s.stop_code,
                name=s.name,
                latitude=s.latitude,
                longitude=s.longitude,
                zone_type=s.zone_type,
                is_depot=s.is_depot,
                avg_daily_boardings=stop_demand.get(s.id, 0.0),
            )
            for s in stops
        ]
        node_map = {n.id: n for n in stop_nodes}

        routes_out: list[MapRoutePath] = []
        for r in self.repo.list_routes(is_active=True):
            ordered = sorted(r.route_stops, key=lambda rs: rs.seq)
            routes_out.append(
                MapRoutePath(
                    id=r.id,
                    route_code=r.route_code,
                    name=r.name,
                    color_hex=r.color_hex,
                    is_circular=r.is_circular,
                    total_distance_km=round(sum(rs.distance_km_from_prev for rs in ordered), 3),
                    total_duration_min=round(sum(rs.seg_time_min for rs in ordered), 2),
                    stops=[node_map[rs.stop_id] for rs in ordered if rs.stop_id in node_map],
                )
            )

        if stop_nodes:
            center = [
                round(sum(s.latitude for s in stop_nodes) / len(stop_nodes), 5),
                round(sum(s.longitude for s in stop_nodes) / len(stop_nodes), 5),
            ]
        else:
            center = [12.9716, 77.5946]
        return MapTopologyResponse(center=center, stops=stop_nodes, routes=routes_out)
