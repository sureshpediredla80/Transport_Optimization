"""Repository for ML ModelVersion metadata and stored DemandForecasts."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.schema import ModelVersion


class ModelRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_models(self, model_type: str = "demand") -> list[ModelVersion]:
        stmt = (
            select(ModelVersion)
            .where(ModelVersion.model_type == model_type)
            .order_by(ModelVersion.trained_at.desc(), ModelVersion.id.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_active_model(self, model_type: str = "demand") -> ModelVersion | None:
        stmt = (
            select(ModelVersion)
            .where(ModelVersion.model_type == model_type, ModelVersion.is_active.is_(True))
            .order_by(ModelVersion.id.desc())
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_model(self, model_id: int) -> ModelVersion | None:
        return self.db.get(ModelVersion, model_id)

    def activate_model(self, model: ModelVersion) -> ModelVersion:
        for prev in self.list_models(model.model_type):
            prev.is_active = prev.id == model.id
        self.db.commit()
        self.db.refresh(model)
        return model
