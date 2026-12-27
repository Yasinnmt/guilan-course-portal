"""Domain exception hierarchy for service-layer errors."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Base exception carrying an i18n translation key and context arguments."""

    status_code: int = 400

    def __init__(self, message_key: str, **context: Any) -> None:
        super().__init__(message_key)
        self.message_key = message_key
        self.context = context


class ValidationError(DomainError):
    """Raised when domain input validation fails."""

    status_code: int = 400


class EnrollmentError(DomainError):
    """Raised when an academic enrollment rule is violated."""

    status_code: int = 400


class AuthorizationError(DomainError):
    """Raised when an authenticated actor lacks permission for a resource."""

    status_code: int = 403


class NotFoundError(DomainError):
    """Raised when a requested domain entity does not exist."""

    status_code: int = 404
