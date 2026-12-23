"""FastAPI application entrypoint for SMART TRANSIT."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from backend.api.v1.router import api_router
from backend.db.seed import seed_if_empty
from backend.db.session import SessionLocal, init_db
from core.config import get_settings
from core.exceptions import AppError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("smart_transit")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    log.info("Initializing SQLite database at %s", settings.resolved_db_path)
    init_db()
    if settings.auto_seed:
        with SessionLocal() as db:
            seeded = seed_if_empty(db)
            if seeded:
                log.info("Seeded sample city transit network into SQLite database.")
    yield


def _error_payload(code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def create_app(*, run_lifespan: bool = True) -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Modular REST API powering **SMART TRANSIT – AI Powered Public Transport Optimizer**. "
            "Provides SQLite-backed CRUD management for stops, routes, and heterogeneous bus fleets, "
            "historical passenger demand ingestion & analytics, fleet allocation tracking, and admin KPIs.\n\n"
            "Upcoming modules plug directly into this backend: Scikit-learn Demand Forecasting, "
            "Google OR-Tools CP-SAT Dynamic Fleet Allocation, and WebSocket Real-Time Simulation."
        ),
        openapi_tags=[
            {"name": "Health", "description": "Service and database readiness checks."},
            {"name": "Dashboard", "description": "Admin KPIs, risk alerts, scenarios, and map topology."},
            {"name": "Stops", "description": "CRUD operations for transit stops and depots."},
            {"name": "Routes", "description": "CRUD operations for routes with ordered Haversine segments."},
            {"name": "Buses", "description": "CRUD operations for the heterogeneous bus fleet."},
            {"name": "Passenger Demand", "description": "Historical demand records, bulk ingestion, and profiles."},
            {"name": "Demand Forecasting", "description": "Scikit-learn ML demand training, evaluation, and multi-interval predictions."},
            {"name": "Dynamic Optimization", "description": "Google OR-Tools CP-SAT dynamic bus fleet allocation & fallback."},
            {"name": "Demand Simulation", "description": "Interactive peak-period demand simulation, overcrowding detection & reallocation."},
            {"name": "Fleet Allocation", "description": "Fleet sizing and trip-level allocation run records."},
        ],
        lifespan=lifespan if run_lifespan else None,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=r"https://.*\.vercel\.app",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Centralized Error Handlers ───────────────────────────────────────────
    @app.exception_handler(AppError)
    async def app_error_handler(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_req: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", []))
            errors.append({"field": loc, "message": err.get("msg", "Invalid value")})
        return JSONResponse(
            status_code=422,
            content=_error_payload("REQUEST_VALIDATION_ERROR", "Invalid request payload or parameters.", {"errors": errors}),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(_req: Request, exc: IntegrityError) -> JSONResponse:
        log.warning("Database integrity error: %s", exc.orig)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_payload("DB_CONFLICT", "Database constraint violated (duplicate or referenced record)."),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_req: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("INTERNAL_SERVER_ERROR", "An unexpected internal error occurred."),
        )

    # ── Root & API Routers ───────────────────────────────────────────────────
    @app.get("/", tags=["Health"], summary="API root info")
    def root() -> dict:
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "redoc": "/redoc",
            "api_prefix": "/api/v1",
        }

    app.include_router(api_router)
    return app


app = create_app()
