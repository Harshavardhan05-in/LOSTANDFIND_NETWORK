"""
FindNest Request Correlation Context.

Stores per-request correlation ID and client IP in contextvars so backend
services and AuditService can record request telemetry automatically.
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar

_request_id_var: ContextVar[str | None] = ContextVar("findnest_request_id", default=None)
_client_ip_var: ContextVar[str | None] = ContextVar("findnest_client_ip", default=None)


def set_request_context(request_id: str | None = None, client_ip: str | None = None) -> None:
    """Populate request correlation ID and client IP for the active async context."""
    _request_id_var.set(request_id or str(uuid.uuid4()))
    _client_ip_var.set(client_ip)


def clear_request_context() -> None:
    """Clear correlation context after request completion."""
    _request_id_var.set(None)
    _client_ip_var.set(None)


def get_request_id() -> str | None:
    return _request_id_var.get()


def get_client_ip() -> str | None:
    return _client_ip_var.get()
