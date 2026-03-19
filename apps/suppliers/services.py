"""
Service layer for Suppliers app.
"""
from __future__ import annotations

import logging
from typing import Any

from django.db import transaction
from django.db.models import QuerySet, Q, Count

from apps.accounts.models import User
from apps.suppliers.models import Supplier

logger = logging.getLogger(__name__)


class SupplierService:
    """Business logic for Supplier CRUD operations."""

    @staticmethod
    def get_suppliers_with_counts() -> QuerySet[Supplier]:
        """Return suppliers annotated with part counts (avoids N+1)."""
        return Supplier.objects.annotate(part_count=Count('parts'))

    @staticmethod
    def search_suppliers(queryset: QuerySet[Supplier], query: str) -> QuerySet[Supplier]:
        if not query:
            return queryset
        return queryset.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(city__icontains=query)
        )

    @staticmethod
    @transaction.atomic
    def create_supplier(form: Any, user: User) -> Supplier:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        supplier = form.save(commit=False)
        supplier.created_by = user
        supplier.save()
        log_action_direct(
            table_name='Supplier',
            record_id=supplier.pk,
            action='INSERT',
            new_values=model_to_dict_simple(supplier),
            user=user,
        )
        logger.info("Supplier created: %s by %s", supplier.name, user)
        return supplier

    @staticmethod
    @transaction.atomic
    def update_supplier(form: Any, user: User) -> Supplier:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        supplier = form.instance
        old_values = model_to_dict_simple(supplier)
        supplier = form.save(commit=False)
        supplier.updated_by = user
        supplier.save()
        log_action_direct(
            table_name='Supplier',
            record_id=supplier.pk,
            action='UPDATE',
            old_values=old_values,
            new_values=model_to_dict_simple(supplier),
            changed_fields=list(form.changed_data),
            user=user,
        )
        logger.info("Supplier updated: %s by %s", supplier.name, user)
        return supplier

    @staticmethod
    @transaction.atomic
    def delete_supplier(supplier: Supplier, user: User) -> str:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        name = supplier.name
        old_values = model_to_dict_simple(supplier)
        log_action_direct(
            table_name='Supplier',
            record_id=supplier.pk,
            action='DELETE',
            old_values=old_values,
            user=user,
        )
        supplier.delete()
        logger.info("Supplier deleted: %s by %s", name, user)
        return name
