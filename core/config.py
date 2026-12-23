"""Application configuration loaded from environment variables / .env."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SMART TRANSIT – AI Powered Public Transport Optimizer"
    app_version: str = "1.0.0"
    env: str = "development"
    debug: bool = True

    db_path: str = "data/smart_transit.db"
    model_dir: str = "models"
    auto_seed: bool = True

    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173"
    )

    road_circuity_factor: float = 1.28
    default_deadhead_speed_kmh: float = 24.0
    default_service_speed_kmh: float = 22.0

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.db_path)
        if p.is_absolute():
            return p
        if os.getenv("VERCEL") and self.db_path == "data/smart_transit.db":
            return Path("/tmp/smart_transit.db")
        return PROJECT_ROOT / p

    @property
    def resolved_model_dir(self) -> Path:
        p = Path(self.model_dir)
        if p.is_absolute():
            return p
        if os.getenv("VERCEL") and self.model_dir == "models":
            return Path("/tmp/models")
        return PROJECT_ROOT / p

    @property
    def sqlite_url(self) -> str:
        return f"sqlite:///{self.resolved_db_path.as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        # Never allow wildcard when credentials are enabled
        return [o for o in origins if o != "*"]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
