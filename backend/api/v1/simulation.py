"""Interactive Demand Simulation API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse
from backend.schemas.simulation import (
    SimulationRunRequest,
    SimulationRunResponse,
    SimulationSessionSummary,
)
from backend.services.simulation_service import SimulationService

router = APIRouter(prefix="/simulation", tags=["Demand Simulation"])


@router.get("/presets", summary="List supported peak periods and congestion factors")
def list_simulation_presets(db: Session = Depends(get_db)) -> list[dict]:
    return SimulationService(db).get_presets()


@router.post(
    "/run",
    response_model=SimulationRunResponse,
    summary="Run interactive demand simulation & optional dynamic fleet reallocation",
)
def run_demand_simulation(
    payload: SimulationRunRequest = SimulationRunRequest(),
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    """Simulates multi-route passenger demand across peak periods with operator demand/bus overrides, detects overcrowded routes, triggers OR-Tools reallocation, and compares original vs. optimized allocations."""
    return SimulationService(db).run_simulation(payload)


@router.get(
    "/sessions",
    response_model=list[SimulationSessionSummary],
    summary="List saved simulation sessions",
)
def list_simulation_sessions(
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[SimulationSessionSummary]:
    return SimulationService(db).list_sessions(limit=limit)


@router.get(
    "/sessions/{session_id}",
    response_model=SimulationRunResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Retrieve a saved simulation session result",
)
def get_simulation_session(session_id: int, db: Session = Depends(get_db)) -> SimulationRunResponse:
    return SimulationService(db).get_session(session_id)
