"""Dashboard statistics, alerts, scenarios, and map topology endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.dashboard import (
    AlertOut,
    DashboardStatsResponse,
    MapTopologyResponse,
    ScenarioOut,
)
from backend.services.allocation_service import AllocationService
from backend.services.dashboard_service import DashboardService
from backend.services.network_service import NetworkService

router = APIRouter(tags=["Dashboard"])


@router.get(
    "/dashboard/stats",
    response_model=DashboardStatsResponse,
    summary="Get admin dashboard KPI statistics",
)
def get_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStatsResponse:
    """Returns fleet counts, route/stop counts, passenger averages, peak hour, hourly profile, and active alerts."""
    return DashboardService(db).get_stats()


@router.get(
    "/alerts",
    response_model=list[AlertOut],
    summary="List operational risk alerts",
)
def list_alerts(
    severity: Literal["high", "medium", "low"] | None = Query(None),
    run_id: int | None = Query(None, ge=1),
    unresolved_only: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[AlertOut]:
    return AllocationService(db).list_alerts(
        severity=severity,
        run_id=run_id,
        unresolved_only=unresolved_only,
        limit=limit,
    )


@router.get(
    "/scenarios",
    response_model=list[ScenarioOut],
    summary="List available disruption & what-if scenarios",
)
def list_scenarios(db: Session = Depends(get_db)) -> list[ScenarioOut]:
    return AllocationService(db).list_scenarios()


@router.get(
    "/map/topology",
    response_model=MapTopologyResponse,
    summary="Get map routes, stops, and demand intensity for Leaflet",
)
def get_map_topology(db: Session = Depends(get_db)) -> MapTopologyResponse:
    return NetworkService(db).get_map_topology()
