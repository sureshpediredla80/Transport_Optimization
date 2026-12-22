"""Fleet Allocation run API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.allocation import (
    FleetAllocationRunCreate,
    FleetAllocationRunDetailOut,
    FleetAllocationRunOut,
)
from backend.schemas.common import ErrorResponse
from backend.services.allocation_service import AllocationService

router = APIRouter(prefix="/allocations", tags=["Fleet Allocation"])


@router.get("", response_model=list[FleetAllocationRunOut], summary="List fleet allocation runs")
def list_allocation_runs(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[FleetAllocationRunOut]:
    return AllocationService(db).list_runs(limit=limit)


@router.get(
    "/{run_id}",
    response_model=FleetAllocationRunDetailOut,
    responses={404: {"model": ErrorResponse}},
    summary="Get fleet allocation run details and decisions",
)
def get_allocation_run(run_id: int, db: Session = Depends(get_db)) -> FleetAllocationRunDetailOut:
    return AllocationService(db).get_run(run_id)


@router.post(
    "",
    response_model=FleetAllocationRunDetailOut,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}},
    summary="Record a new fleet allocation plan",
)
def create_allocation_run(
    payload: FleetAllocationRunCreate,
    db: Session = Depends(get_db),
) -> FleetAllocationRunDetailOut:
    return AllocationService(db).create_run(payload)
