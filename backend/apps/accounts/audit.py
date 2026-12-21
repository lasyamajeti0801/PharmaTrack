"""Audit trail recording helpers for authentication and RBAC events."""

from __future__ import annotations

from typing import Any

from rest_framework.request import Request

from .models import AuditLog, User


def extract_client_ip(request: Request) -> str | None:
    """Safely extract client IP address from request headers or socket."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip() or None
    remote_addr = request.META.get("REMOTE_ADDR")
    return str(remote_addr) if remote_addr else None


def record_audit_event(
    *,
    request: Request | None,
    event_type: str,
    actor: User | None = None,
    actor_email: str = "",
    success: bool = True,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Persist an immutable AuditLog entry."""
    ip_address = extract_client_ip(request) if request is not None else None
    user_agent = (
        str(request.META.get("HTTP_USER_AGENT", ""))[:255] if request is not None else ""
    )
    resolved_email = actor.email if actor is not None else actor_email
    return AuditLog.objects.create(
        actor=actor,
        actor_email=resolved_email,
        event_type=event_type,
        success=success,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata=metadata or {},
    )
