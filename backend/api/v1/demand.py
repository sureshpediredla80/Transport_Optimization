"""Passenger demand data & summary API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse
from backend.schemas.demand import (
    DemandBulkCreate,
    DemandListResponse,
    DemandSummaryResponse,
)
from backend.services.demand_service import DemandService

router = APIRouter(prefix="/demand", tags=["Passenger Demand"])


@router.get(
    "",
    response_model=DemandListResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Query historical passenger demand records",
)
def list_demand(
    route_code: str | None = Query(None, description="Filter by route code (e.g. R1)"),
    stop_code: str | None = Query(None, description="Filter by stop code (e.g. ST-MAJ)"),
    service_date: str | None = Query(None, description="Exact service date (YYYY-MM-DD)"),
    date_from: str | None = Query(None, description="Start date inclusive (YYYY-MM-DD)"),
    date_to: str | None = Query(None, description="End date inclusive (YYYY-MM-DD)"),
    window_start_min: int | None = Query(None, ge=0, lt=1440, description="Demand window start (min since midnight)"),
    limit: int = Query(200, ge=1, le=2000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DemandListResponse:
    return DemandService(db).list_demand(
        route_code=route_code,
        stop_code=stop_code,
        service_date=service_date,
        date_from=date_from,
        date_to=date_to,
        window_start_min=window_start_min,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/summary",
    response_model=DemandSummaryResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get aggregated passenger demand profile",
)
def demand_summary(
    route_code: str | None = Query(None, description="Optional route filter"),
    date_from: str | None = Query(None, description="Optional start date (YYYY-MM-DD)"),
    date_to: str | None = Query(None, description="Optional end date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> DemandSummaryResponse:
    """Returns hourly profile, per-route totals, peak hour, and top 10 busiest stops for charts & heatmaps."""
    return DemandService(db).get_summary(
        route_code=route_code,
        date_from=date_from,
        date_to=date_to,
    )


@router.post(
    "/bulk",
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}},
    summary="Ingest passenger demand records in bulk",
)
def create_demand_bulk(payload: DemandBulkCreate, db: Session = Depends(get_db)) -> dict:
    inserted = DemandService(db).create_records(payload)
    return {"inserted": inserted}
