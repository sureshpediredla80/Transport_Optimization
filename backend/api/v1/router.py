"""Aggregated v1 API router."""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.v1 import allocations, buses, dashboard, demand, forecast, health, optimize, routes, simulation, stops

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(stops.router)
api_router.include_router(routes.router)
api_router.include_router(buses.router)
api_router.include_router(demand.router)
api_router.include_router(forecast.router)
api_router.include_router(optimize.router)
api_router.include_router(simulation.router)
api_router.include_router(allocations.router)
