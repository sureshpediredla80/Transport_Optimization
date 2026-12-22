"""Dynamic Fleet Allocation Optimization API endpoints (Google OR-Tools)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse
from backend.schemas.optimization import OptimizeFleetRequest, OptimizeFleetResponse
from backend.services.optimization_service import OptimizationService

router = APIRouter(prefix="/optimize", tags=["Dynamic Optimization"])


@router.post(
    "/fleet",
    response_model=OptimizeFleetResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Optimize dynamic bus-to-route fleet allocation using Google OR-Tools",
)
def optimize_fleet(
    payload: OptimizeFleetRequest = OptimizeFleetRequest(),
    db: Session = Depends(get_db),
) -> OptimizeFleetResponse:
    """Reads predicted passenger demand and available buses/capacities, solves CP-SAT allocation (with greedy fallback if infeasible), and returns existing vs. optimized plans."""
    return OptimizationService(db).optimize_fleet(payload)


@router.post(
    "/runs/{run_id}/apply",
    responses={404: {"model": ErrorResponse}},
    summary="Mark an optimization run as the active applied fleet plan",
)
def apply_optimization_run(run_id: int, db: Session = Depends(get_db)) -> dict:
    return OptimizationService(db).mark_run_applied(run_id)
