"""Stops CRUD API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse, MessageResponse
from backend.schemas.network import StopCreate, StopOut, StopUpdate, ZoneType
from backend.services.network_service import NetworkService

router = APIRouter(prefix="/stops", tags=["Stops"])


@router.get("", response_model=list[StopOut], summary="List all transit stops")
def list_stops(
    zone_type: ZoneType | None = Query(None, description="Filter by land-use zone type"),
    is_depot: bool | None = Query(None, description="Filter by depot stops"),
    db: Session = Depends(get_db),
) -> list[StopOut]:
    return NetworkService(db).list_stops(zone_type=zone_type, is_depot=is_depot)


@router.get(
    "/{stop_id}",
    response_model=StopOut,
    responses={404: {"model": ErrorResponse}},
    summary="Get stop by ID",
)
def get_stop(stop_id: int, db: Session = Depends(get_db)) -> StopOut:
    return NetworkService(db).get_stop(stop_id)


@router.post(
    "",
    response_model=StopOut,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse}},
    summary="Create a new transit stop",
)
def create_stop(payload: StopCreate, db: Session = Depends(get_db)) -> StopOut:
    return NetworkService(db).create_stop(payload)


@router.put(
    "/{stop_id}",
    response_model=StopOut,
    responses={404: {"model": ErrorResponse}},
    summary="Update an existing stop",
)
def update_stop(stop_id: int, payload: StopUpdate, db: Session = Depends(get_db)) -> StopOut:
    return NetworkService(db).update_stop(stop_id, payload)


@router.delete(
    "/{stop_id}",
    response_model=MessageResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Delete a stop (fails if referenced by any route)",
)
def delete_stop(stop_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    NetworkService(db).delete_stop(stop_id)
    return MessageResponse(message=f"Stop {stop_id} deleted", id=stop_id)
