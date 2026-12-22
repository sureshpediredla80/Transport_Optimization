"""Domain exception hierarchy mapped to uniform HTTP error envelopes."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base error for domain/service failures."""

    status_code: int = 400
    code: str = "BAD_REQUEST"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"


class ValidationDomainError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class ConstraintViolationError(AppError):
    status_code = 400
    code = "CONSTRAINT_VIOLATION"
