"""SQLAlchemy ORM models for SMART TRANSIT.

Covers: stops, routes, route_stops, buses, schedules, demand_history,
scenarios, optimization_runs (fleet allocation), allocation_items, and alerts.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Stop(Base):
    __tablename__ = "stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stop_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    zone_type: Mapped[str] = mapped_column(String(32), default="commercial", nullable=False)
    is_depot: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_stops_lat"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_stops_lon"),
        CheckConstraint(
            "zone_type IN ('residential','commercial','transit_hub','campus','industrial','hospital')",
            name="ck_stops_zone_type",
        ),
    )

    route_stops: Mapped[list[RouteStop]] = relationship(back_populates="stop")
    depot_buses: Mapped[list[Bus]] = relationship(back_populates="depot_stop")


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    color_hex: Mapped[str] = mapped_column(String(16), default="#2563eb", nullable=False)
    is_circular: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_headway_min: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_headway_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    target_load_factor: Mapped[float] = mapped_column(Float, default=0.85, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint("min_headway_min > 0", name="ck_routes_min_hw"),
        CheckConstraint("max_headway_min >= min_headway_min", name="ck_routes_max_hw"),
        CheckConstraint(
            "target_load_factor > 0 AND target_load_factor <= 1.5", name="ck_routes_lf"
        ),
    )

    route_stops: Mapped[list[RouteStop]] = relationship(
        back_populates="route",
        order_by="RouteStop.seq",
        cascade="all, delete-orphan",
    )
    schedules: Mapped[list[Schedule]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
    )


class RouteStop(Base):
    __tablename__ = "route_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    stop_id: Mapped[int] = mapped_column(ForeignKey("stops.id", ondelete="RESTRICT"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km_from_prev: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    seg_time_min: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    alight_probability: Mapped[float] = mapped_column(Float, default=0.25, nullable=False)
    base_dwell_sec: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)

    __table_args__ = (
        UniqueConstraint("route_id", "seq", name="uq_route_stops_route_seq"),
        CheckConstraint("seq >= 0", name="ck_route_stops_seq"),
        CheckConstraint("distance_km_from_prev >= 0", name="ck_route_stops_dist"),
        CheckConstraint("seg_time_min >= 0", name="ck_route_stops_seg_time"),
        CheckConstraint(
            "alight_probability >= 0 AND alight_probability <= 1", name="ck_route_stops_alight"
        ),
        Index("ix_route_stops_route_seq", "route_id", "seq"),
    )

    route: Mapped[Route] = relationship(back_populates="route_stops")
    stop: Mapped[Stop] = relationship(back_populates="route_stops")


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bus_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(32), default="standard", nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    seated_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    depot_stop_id: Mapped[int | None] = mapped_column(
        ForeignKey("stops.id", ondelete="SET NULL"), nullable=True
    )
    allowed_route_codes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    operating_cost_per_km: Mapped[float] = mapped_column(Float, default=42.0, nullable=False)
    co2_g_per_km: Mapped[float] = mapped_column(Float, default=820.0, nullable=False)
    max_range_km: Mapped[float] = mapped_column(Float, default=320.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "vehicle_type IN ('standard','minibus','ev_bus','shuttle')", name="ck_buses_type"
        ),
        CheckConstraint(
            "status IN ('active','maintenance','breakdown','reserve')", name="ck_buses_status"
        ),
        CheckConstraint("capacity > 0", name="ck_buses_capacity"),
        CheckConstraint(
            "seated_capacity > 0 AND seated_capacity <= capacity", name="ck_buses_seated"
        ),
        CheckConstraint("operating_cost_per_km >= 0", name="ck_buses_cost"),
        CheckConstraint("co2_g_per_km >= 0", name="ck_buses_co2"),
        CheckConstraint("max_range_km > 0", name="ck_buses_range"),
    )

    depot_stop: Mapped[Stop | None] = relationship(back_populates="depot_buses")
    schedules: Mapped[list[Schedule]] = relationship(back_populates="bus")


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_name: Mapped[str] = mapped_column(String(64), default="baseline", nullable=False, index=True)
    trip_code: Mapped[str] = mapped_column(String(64), nullable=False)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    bus_id: Mapped[int | None] = mapped_column(
        ForeignKey("buses.id", ondelete="SET NULL"), nullable=True
    )
    departure_min: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="imported", nullable=False)

    __table_args__ = (
        UniqueConstraint("plan_name", "trip_code", name="uq_schedules_plan_trip"),
        CheckConstraint("departure_min >= 0", name="ck_schedules_dep"),
        Index("ix_schedules_plan_route_dep", "plan_name", "route_id", "departure_min"),
    )

    route: Mapped[Route] = relationship(back_populates="schedules")
    bus: Mapped[Bus | None] = relationship(back_populates="schedules")


class DemandHistory(Base):
    __tablename__ = "demand_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp_iso: Mapped[str] = mapped_column(String(32), nullable=False)
    service_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    window_start_min: Mapped[int] = mapped_column(Integer, nullable=False)
    window_width_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    stop_id: Mapped[int] = mapped_column(ForeignKey("stops.id", ondelete="CASCADE"), nullable=False)
    boardings: Mapped[float] = mapped_column(Float, nullable=False)
    alightings: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    weather_code: Mapped[str] = mapped_column(String(24), default="clear", nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, default=26.0, nullable=False)
    rainfall_mm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_holiday: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    event_intensity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    data_source: Mapped[str] = mapped_column(String(24), default="synthetic", nullable=False)

    __table_args__ = (
        CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="ck_demand_dow"),
        CheckConstraint("window_start_min >= 0 AND window_start_min < 1440", name="ck_demand_ws"),
        CheckConstraint("window_width_min > 0", name="ck_demand_ww"),
        CheckConstraint("boardings >= 0", name="ck_demand_boardings"),
        CheckConstraint("alightings >= 0", name="ck_demand_alightings"),
        CheckConstraint("event_intensity >= 0 AND event_intensity <= 1", name="ck_demand_event"),
        Index(
            "ix_demand_route_stop_date_win",
            "route_id",
            "stop_id",
            "service_date",
            "window_start_min",
        ),
    )


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class OptimizationRun(Base):
    """Stores fleet allocation / optimization runs (baseline, greedy, or OR-Tools)."""

    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    scenario_id: Mapped[int | None] = mapped_column(
        ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True
    )
    target_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    solver_type: Mapped[str] = mapped_column(String(32), default="ortools_cpsat", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="planned", nullable=False)
    objective_weights_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    objective_baseline: Mapped[float | None] = mapped_column(Float, nullable=True)
    objective_optimized: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    optimized_metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    comparison_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    validation_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    explanation_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    solve_time_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    allocations: Mapped[list[AllocationItem]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
    )


class AllocationItem(Base):
    """Per-trip / per-route dynamic fleet allocation decision inside a run."""

    __tablename__ = "allocation_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("optimization_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    trip_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bus_id: Mapped[int | None] = mapped_column(
        ForeignKey("buses.id", ondelete="SET NULL"), nullable=True
    )
    from_route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    to_route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    departure_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    prev_departure_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    allocated_buses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    headway_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_block: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tradeoff: Mapped[str] = mapped_column(Text, default="", nullable=False)
    constraints_ok: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "action_type IN ('add_trip','assign_bus','swap_bus','retime','reassign_route','cancel_trip','fleet_sizing')",
            name="ck_alloc_action",
        ),
    )

    run: Mapped[OptimizationRun] = relationship(back_populates="allocations")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("optimization_runs.id", ondelete="CASCADE"), nullable=True, index=True
    )
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False)
    route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    stop_id: Mapped[int | None] = mapped_column(
        ForeignKey("stops.id", ondelete="SET NULL"), nullable=True
    )
    bus_id: Mapped[int | None] = mapped_column(
        ForeignKey("buses.id", ondelete="SET NULL"), nullable=True
    )
    metric_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("severity IN ('high','medium','low')", name="ck_alerts_severity"),
        CheckConstraint(
            "alert_type IN ('OVERCROWDING','NEAR_CAPACITY','DELAY','MISSED_CONNECTION','BUS_BREAKDOWN','UNSERVED_WINDOW')",
            name="ck_alerts_type",
        ),
    )


class ModelVersion(Base):
    """Metadata and evaluation metrics for saved ML forecasting models."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_type: Mapped[str] = mapped_column(String(24), default="demand", nullable=False)
    algorithm: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    feature_list_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    data_source_summary: Mapped[str] = mapped_column(String(128), default="synthetic", nullable=False)
    n_train_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    n_test_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DemandForecast(Base):
    """Stored interval-level demand predictions (and actuals when available)."""

    __tablename__ = "demand_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version_id: Mapped[int] = mapped_column(
        ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    window_start_min: Mapped[int] = mapped_column(Integer, nullable=False)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    stop_id: Mapped[int] = mapped_column(ForeignKey("stops.id", ondelete="CASCADE"), nullable=False)
    predicted_pax: Mapped[float] = mapped_column(Float, nullable=False)
    p10_pax: Mapped[float] = mapped_column(Float, nullable=False)
    p90_pax: Mapped[float] = mapped_column(Float, nullable=False)
    actual_pax: Mapped[float | None] = mapped_column(Float, nullable=True)

    __table_args__ = (
        Index("ix_forecasts_model_date_route", "model_version_id", "target_date", "route_id", "window_start_min"),
    )


class SimulationSession(Base):
    """Persisted interactive demand simulation runs (clearly marked as simulated)."""

    __tablename__ = "simulation_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    peak_period: Mapped[str] = mapped_column(String(32), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    parameters_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    result_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
