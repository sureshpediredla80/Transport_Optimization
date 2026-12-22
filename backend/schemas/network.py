"""Pydantic schemas for Stops, Routes, and Buses CRUD."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ZoneType = Literal["residential", "commercial", "transit_hub", "campus", "industrial", "hospital"]
VehicleType = Literal["standard", "minibus", "ev_bus", "shuttle"]
BusStatus = Literal["active", "maintenance", "breakdown", "reserve"]

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


# ── Stops ────────────────────────────────────────────────────────────────────

class StopBase(BaseModel):
    stop_code: str = Field(..., min_length=2, max_length=32, examples=["ST-MG-ROAD"])
    name: str = Field(..., min_length=2, max_length=128, examples=["MG Road Metro Station"])
    latitude: float = Field(..., ge=-90.0, le=90.0, examples=[12.9756])
    longitude: float = Field(..., ge=-180.0, le=180.0, examples=[77.6066])
    zone_type: ZoneType = Field(default="commercial")
    is_depot: bool = Field(default=False)

    @field_validator("stop_code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        code = v.strip().upper()
        if not code:
            raise ValueError("stop_code cannot be blank")
        return code


class StopCreate(StopBase):
    pass


class StopUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=128)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    zone_type: ZoneType | None = None
    is_depot: bool | None = None


class StopOut(StopBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


# ── Routes ───────────────────────────────────────────────────────────────────

class RouteStopInput(BaseModel):
    stop_id: int | None = Field(default=None, description="Database stop ID (provide stop_id or stop_code)")
    stop_code: str | None = Field(default=None, description="Unique stop code (provide stop_id or stop_code)")
    seq: int = Field(..., ge=0, description="Zero-based ordered sequence index (0..N-1)")
    seg_time_min: float | None = Field(
        default=None,
        ge=0.0,
        description="Optional override for segment travel time (minutes); auto-computed via Haversine if omitted",
    )
    alight_probability: float = Field(default=0.25, ge=0.0, le=1.0)
    base_dwell_sec: float = Field(default=20.0, ge=0.0, le=300.0)

    @model_validator(mode="after")
    def require_stop_ref(self) -> RouteStopInput:
        if self.stop_id is None and not (self.stop_code and self.stop_code.strip()):
            raise ValueError("Each route stop must specify either stop_id or stop_code")
        return self


class RouteStopOut(BaseModel):
    id: int
    stop_id: int
    stop_code: str
    stop_name: str
    latitude: float
    longitude: float
    zone_type: str
    seq: int
    distance_km_from_prev: float
    seg_time_min: float
    alight_probability: float
    base_dwell_sec: float


class RouteBase(BaseModel):
    route_code: str = Field(..., min_length=2, max_length=32, examples=["R-TECH-01"])
    name: str = Field(..., min_length=2, max_length=128, examples=["Majestic – Whitefield Express"])
    description: str | None = Field(default=None, max_length=255)
    color_hex: str = Field(default="#2563eb", examples=["#2563eb"])
    is_circular: bool = Field(default=False)
    is_active: bool = Field(default=True)
    min_headway_min: int = Field(default=5, gt=0, le=120)
    max_headway_min: int = Field(default=30, gt=0, le=180)
    target_load_factor: float = Field(default=0.85, gt=0.0, le=1.5)

    @field_validator("route_code")
    @classmethod
    def normalize_route_code(cls, v: str) -> str:
        code = v.strip().upper()
        if not code:
            raise ValueError("route_code cannot be blank")
        return code

    @field_validator("color_hex")
    @classmethod
    def validate_color(cls, v: str) -> str:
        val = v.strip()
        if not _HEX_COLOR_RE.match(val):
            raise ValueError("color_hex must be a valid 6-digit hex color like #2563eb")
        return val

    @model_validator(mode="after")
    def validate_headways(self) -> RouteBase:
        if self.max_headway_min < self.min_headway_min:
            raise ValueError("max_headway_min must be >= min_headway_min")
        return self


class RouteCreate(RouteBase):
    stops: list[RouteStopInput] = Field(
        default_factory=list,
        description="Ordered list of stops along the route (if provided, must have >= 2 stops and contiguous seq 0..N-1)",
    )

    @field_validator("stops")
    @classmethod
    def validate_stop_sequence(cls, stops: list[RouteStopInput]) -> list[RouteStopInput]:
        if not stops:
            return stops
        if len(stops) < 2:
            raise ValueError("A route must contain at least 2 stops")
        seqs = sorted(s.seq for s in stops)
        if seqs != list(range(len(stops))):
            raise ValueError(f"Stop sequences must be contiguous 0..{len(stops) - 1} without duplicates or gaps")
        return sorted(stops, key=lambda s: s.seq)


class RouteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=128)
    description: str | None = Field(default=None, max_length=255)
    color_hex: str | None = None
    is_circular: bool | None = None
    is_active: bool | None = None
    min_headway_min: int | None = Field(default=None, gt=0, le=120)
    max_headway_min: int | None = Field(default=None, gt=0, le=180)
    target_load_factor: float | None = Field(default=None, gt=0.0, le=1.5)
    stops: list[RouteStopInput] | None = None

    @field_validator("color_hex")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is None:
            return v
        val = v.strip()
        if not _HEX_COLOR_RE.match(val):
            raise ValueError("color_hex must be a valid 6-digit hex color like #2563eb")
        return val

    @field_validator("stops")
    @classmethod
    def validate_stop_sequence(cls, stops: list[RouteStopInput] | None) -> list[RouteStopInput] | None:
        if stops is None:
            return stops
        if len(stops) < 2:
            raise ValueError("A route must contain at least 2 stops")
        seqs = sorted(s.seq for s in stops)
        if seqs != list(range(len(stops))):
            raise ValueError(f"Stop sequences must be contiguous 0..{len(stops) - 1} without duplicates or gaps")
        return sorted(stops, key=lambda s: s.seq)


class RouteOut(RouteBase):
    id: int
    total_distance_km: float
    total_duration_min: float
    stop_count: int
    assigned_bus_count: int
    stops: list[RouteStopOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ── Buses ────────────────────────────────────────────────────────────────────

class BusBase(BaseModel):
    bus_code: str = Field(..., min_length=2, max_length=32, examples=["BUS-EV-09"])
    vehicle_type: VehicleType = Field(default="standard")
    capacity: int = Field(..., gt=0, le=200, examples=[50])
    seated_capacity: int | None = Field(default=None, gt=0, le=200, examples=[36])
    depot_stop_id: int | None = Field(default=None, description="Home depot stop ID")
    allowed_route_codes: list[str] = Field(default_factory=list, examples=[["R1", "R2"]])
    status: BusStatus = Field(default="active")
    operating_cost_per_km: float = Field(default=42.0, ge=0.0, le=500.0)
    co2_g_per_km: float = Field(default=820.0, ge=0.0, le=5000.0)
    max_range_km: float = Field(default=320.0, gt=0.0, le=2000.0)

    @field_validator("bus_code")
    @classmethod
    def normalize_bus_code(cls, v: str) -> str:
        code = v.strip().upper()
        if not code:
            raise ValueError("bus_code cannot be blank")
        return code

    @field_validator("allowed_route_codes")
    @classmethod
    def normalize_allowed_routes(cls, codes: list[str]) -> list[str]:
        return sorted({c.strip().upper() for c in codes if c and c.strip()})

    @model_validator(mode="after")
    def validate_capacities(self) -> BusBase:
        if self.seated_capacity is None:
            self.seated_capacity = max(1, int(round(self.capacity * 0.72)))
        elif self.seated_capacity > self.capacity:
            raise ValueError("seated_capacity cannot exceed total capacity")
        return self


class BusCreate(BusBase):
    pass


class BusUpdate(BaseModel):
    vehicle_type: VehicleType | None = None
    capacity: int | None = Field(default=None, gt=0, le=200)
    seated_capacity: int | None = Field(default=None, gt=0, le=200)
    depot_stop_id: int | None = None
    allowed_route_codes: list[str] | None = None
    status: BusStatus | None = None
    operating_cost_per_km: float | None = Field(default=None, ge=0.0, le=500.0)
    co2_g_per_km: float | None = Field(default=None, ge=0.0, le=5000.0)
    max_range_km: float | None = Field(default=None, gt=0.0, le=2000.0)

    @field_validator("allowed_route_codes")
    @classmethod
    def normalize_allowed_routes(cls, codes: list[str] | None) -> list[str] | None:
        if codes is None:
            return codes
        return sorted({c.strip().upper() for c in codes if c and c.strip()})


class BusStatusPatch(BaseModel):
    status: BusStatus = Field(..., examples=["maintenance"])


class BusOut(BaseModel):
    id: int
    bus_code: str
    vehicle_type: str
    capacity: int
    seated_capacity: int
    depot_stop_id: int | None
    depot_stop_code: str | None = None
    depot_stop_name: str | None = None
    allowed_route_codes: list[str]
    status: str
    operating_cost_per_km: float
    co2_g_per_km: float
    max_range_km: float
    scheduled_trips_count: int = 0
    created_at: datetime
    updated_at: datetime
