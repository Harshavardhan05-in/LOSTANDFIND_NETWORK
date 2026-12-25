"""
FindNest Custom Exceptions Module.

Defines application-specific exception classes and registers FastAPI
exception handlers for consistent error responses.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


# ── Custom Exception Classes ─────────────────────────────────────────────


class FindNestError(Exception):
    """Base exception class for all FindNest errors."""

    def __init__(
        self,
        message: str = "An unexpected error occurred.",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Any = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(self.message)


class NotFoundError(FindNestError):
    """Raised when a requested resource is not found."""

    def __init__(
        self,
        message: str = "The requested resource was not found.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class UnauthorizedError(FindNestError):
    """Raised when authentication fails or credentials are invalid."""

    def __init__(
        self,
        message: str = "Authentication required.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class ForbiddenError(FindNestError):
    """Raised when the user lacks permission to perform an action."""

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class ConflictError(FindNestError):
    """Raised when there is a conflict with existing data."""

    def __init__(
        self,
        message: str = "A conflict occurred with the current state of the resource.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class ValidationError(FindNestError):
    """Raised when request data fails validation."""

    def __init__(
        self,
        message: str = "Validation failed.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details=details,
        )


class PaymentError(FindNestError):
    """Raised when a payment-related operation fails."""

    def __init__(
        self,
        message: str = "Payment processing failed.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            details=details,
        )


class RateLimitError(FindNestError):
    """Raised when a client exceeds the allowed request rate."""

    def __init__(
        self,
        message: str = "Too many requests. Please try again later.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=details,
        )


class StorageError(FindNestError):
    """Raised when an image storage or remote asset operation fails."""

    def __init__(
        self,
        message: str = "Image storage operation failed.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details,
        )


class ConfigurationError(FindNestError):
    """Raised when an essential service configuration is invalid or missing."""

    def __init__(
        self,
        message: str = "Invalid service configuration.",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details,
        )


# ── Exception Handlers ──────────────────────────────────────────────────


def register_exception_handlers(app: FastAPI) -> None:
    """Register custom exception handlers with the FastAPI application.

    Args:
        app: The FastAPI application instance.
    """

    @app.exception_handler(FindNestError)
    async def findnest_error_handler(
        request: Request, exc: FindNestError
    ) -> JSONResponse:
        """Handle all FindNest custom exceptions."""
        content: dict[str, Any] = {
            "success": False,
            "message": exc.message,
        }
        if exc.details is not None:
            content["details"] = exc.details
        return JSONResponse(
            status_code=exc.status_code,
            content=content,
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Handle unhandled exceptions with a generic 500 response."""
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "message": "An internal server error occurred.",
            },
        )
