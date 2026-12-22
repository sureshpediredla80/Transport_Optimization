"""Routes CRUD API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.schemas.common import ErrorResponse, MessageResponse
from backend.schemas.network import RouteCreate, RouteOut, RouteUpdate
from backend.services.network_service import NetworkService

router = APIRouter(prefix="/routes", tags=["Routes"])


@router.get("", response_model=list[RouteOut], summary="List all transit routes")
def list_routes(
    is_active: bool | None = Query(None, description="Filter by active status"),
    db: Session = Depends(get_db),
) -> list[RouteOut]:
    return NetworkService(db).list_routes(is_active=is_active)


@router.get(
    "/{route_id}",
    response_model=RouteOut,
    responses={404: {"model": ErrorResponse}},
    summary="Get route details with ordered stops and Haversine distances",
)
def get_route(route_id: int, db: Session = Depends(get_db)) -> RouteOut:
    return NetworkService(db).get_route(route_id)


@router.post(
    "",
    response_model=RouteOut,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Create a new transit route",
)
def create_route(payload: RouteCreate, db: Session = Depends(get_db)) -> RouteOut:
    """Creates a route and computes per-segment road distances using Haversine × road circuity."""
    return NetworkService(db).create_route(payload)


@router.put(
    "/{route_id}",
    response_model=RouteOut,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update a route and optionally replace its stop sequence",
)
def update_route(route_id: int, payload: RouteUpdate, db: Session = Depends(get_db)) -> RouteOut:
    return NetworkService(db).update_route(route_id, payload)


@router.delete(
    "/{route_id}",
    response_model=MessageResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Delete a route",
)
def delete_route(route_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    NetworkService(db).delete_route(route_id)
    return MessageResponse(message=f"Route {route_id} deleted", id=route_id)
