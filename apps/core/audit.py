"""
Audit logging utility for Elecon HDB.
Creates AuditLog entries for all data modifications.
Provides both request-based and direct logging functions.
"""
from __future__ import annotations

import logging
from typing import Any

from apps.core.models import AuditLog

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str | None:
    """Extract client IP from request."""
    x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded:
        return x_forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_action(
    request,
    table_name: str,
    record_id: int,
    action: str,
    old_values: dict | None = None,
    new_values: dict | None = None,
    changed_fields: list | None = None,
) -> AuditLog:
    """
    Create an audit log entry from an HTTP request context.

    Args:
        request: HttpRequest object (for user and IP)
        table_name: Name of the affected table/model
        record_id: Primary key of the affected record
        action: One of 'INSERT', 'UPDATE', 'DELETE'
        old_values: Dict of old values (for UPDATE/DELETE)
        new_values: Dict of new values (for INSERT/UPDATE)
        changed_fields: List of field names that changed (for UPDATE)
    """
    return AuditLog.objects.create(
        table_name=table_name,
        record_id=record_id,
        action=action,
        old_values=old_values,
        new_values=new_values,
        changed_fields=changed_fields,
        user=request.user if request.user.is_authenticated else None,
        ip_address=get_client_ip(request),
    )


def log_action_direct(
    table_name: str,
    record_id: int,
    action: str,
    user: Any = None,
    ip_address: str | None = None,
    old_values: dict | None = None,
    new_values: dict | None = None,
    changed_fields: list | None = None,
) -> AuditLog:
    """
    Create an audit log entry without requiring an HTTP request.
    Used by the service layer and management commands.
    """
    return AuditLog.objects.create(
        table_name=table_name,
        record_id=record_id,
        action=action,
        old_values=old_values,
        new_values=new_values,
        changed_fields=changed_fields,
        user=user,
        ip_address=ip_address,
    )


def model_to_dict_simple(instance, fields: list[str] | None = None) -> dict[str, Any]:
    """Convert a model instance to a simple dict for audit logging."""
    data: dict[str, Any] = {}
    for field in instance._meta.fields:
        if fields and field.name not in fields:
            continue
        value = getattr(instance, field.name, None)
        if hasattr(value, 'pk'):
            data[field.name] = str(value)
        elif value is not None:
            data[field.name] = str(value)
        else:
            data[field.name] = None
    return data
