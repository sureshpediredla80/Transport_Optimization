"""Buses CRUD API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse, MessageResponse
from backend.schemas.network import (
    BusCreate,
    BusOut,
    BusStatus,
    BusStatusPatch,
    BusUpdate,
    VehicleType,
)
from backend.services.network_service import NetworkService

router = APIRouter(prefix="/buses", tags=["Buses"])


@router.get("", response_model=list[BusOut], summary="List all buses in the fleet")
def list_buses(
    status_filter: BusStatus | None = Query(None, alias="status", description="Filter by operational status"),
    vehicle_type: VehicleType | None = Query(None, description="Filter by bus vehicle type"),
    route_code: str | None = Query(None, description="Filter buses allowed on a route code"),
    db: Session = Depends(get_db),
) -> list[BusOut]:
    return NetworkService(db).list_buses(
        status=status_filter,
        vehicle_type=vehicle_type,
        route_code=route_code,
    )


@router.get(
    "/{bus_id}",
    response_model=BusOut,
    responses={404: {"model": ErrorResponse}},
    summary="Get bus details by ID",
)
def get_bus(bus_id: int, db: Session = Depends(get_db)) -> BusOut:
    return NetworkService(db).get_bus(bus_id)


@router.post(
    "",
    response_model=BusOut,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Register a new bus",
)
def create_bus(payload: BusCreate, db: Session = Depends(get_db)) -> BusOut:
    return NetworkService(db).create_bus(payload)


@router.put(
    "/{bus_id}",
    response_model=BusOut,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update bus details",
)
def update_bus(bus_id: int, payload: BusUpdate, db: Session = Depends(get_db)) -> BusOut:
    return NetworkService(db).update_bus(bus_id, payload)


@router.patch(
    "/{bus_id}/status",
    response_model=BusOut,
    responses={404: {"model": ErrorResponse}},
    summary="Quickly update bus operational status",
)
def patch_bus_status(bus_id: int, payload: BusStatusPatch, db: Session = Depends(get_db)) -> BusOut:
    return NetworkService(db).set_bus_status(bus_id, payload.status)


@router.delete(
    "/{bus_id}",
    response_model=MessageResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Remove a bus from the fleet",
)
def delete_bus(bus_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    NetworkService(db).delete_bus(bus_id)
    return MessageResponse(message=f"Bus {bus_id} deleted", id=bus_id)
