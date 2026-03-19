"""
Service layer for Parts app.
Separates business logic from views for testability and reusability.
"""
from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import QuerySet, Q

from apps.accounts.models import User
from apps.parts.models import Part, Category, PriceHistory, TechnicalSpecification

logger = logging.getLogger(__name__)


class PartService:
    """Business logic for Part CRUD and related operations."""

    @staticmethod
    def get_active_parts() -> QuerySet[Part]:
        """Return all active parts with related objects prefetched."""
        return (
            Part.objects
            .filter(is_active=True)
            .select_related('category', 'supplier')
        )

    @staticmethod
    def search_parts(queryset: QuerySet[Part], query: str) -> QuerySet[Part]:
        """Apply full-text search across multiple Part fields."""
        if not query:
            return queryset
        return queryset.filter(
            Q(eimco_part_number__icontains=query)
            | Q(part_number__icontains=query)
            | Q(name__icontains=query)
            | Q(model_code__icontains=query)
            | Q(make__icontains=query)
            | Q(description__icontains=query)
        )

    @staticmethod
    @transaction.atomic
    def create_part(
        data: dict[str, Any],
        specs_formset: Any,
        user: User,
    ) -> Part:
        """
        Create a part with its technical specifications in a single transaction.
        Automatically logs the audit trail.
        """
        from apps.core.audit import log_action_direct, model_to_dict_simple

        part = Part(**data)
        part.created_by = user
        part.save()

        if specs_formset:
            specs_formset.instance = part
            specs_formset.save()

        log_action_direct(
            table_name='Part',
            record_id=part.pk,
            action='INSERT',
            new_values=model_to_dict_simple(part),
            user=user,
        )
        logger.info("Part created: %s (pk=%d) by %s", part, part.pk, user)
        return part

    @staticmethod
    @transaction.atomic
    def update_part(
        part: Part,
        form: Any,
        specs_formset: Any,
        user: User,
    ) -> Part:
        """
        Update a part and its specs in a single transaction.
        Automatically tracks price changes and logs audit trail.
        """
        from apps.core.audit import log_action_direct, model_to_dict_simple

        old_values = model_to_dict_simple(part)
        old_price = part.unit_price

        part = form.save(commit=False)
        part.updated_by = user
        part.save()

        if specs_formset:
            specs_formset.save()

        # Auto-record price change if price changed
        new_price = part.unit_price
        if old_price != new_price and new_price is not None:
            PriceHistory.objects.create(
                part=part,
                old_price=old_price,
                new_price=new_price,
                currency=part.currency or 'INR',
                effective_date=part.updated_at.date(),
                changed_by=user,
                change_reason='Price updated via part edit',
            )
            logger.info(
                "Price change recorded for %s: %s → %s",
                part, old_price, new_price,
            )

        log_action_direct(
            table_name='Part',
            record_id=part.pk,
            action='UPDATE',
            old_values=old_values,
            new_values=model_to_dict_simple(part),
            changed_fields=list(form.changed_data),
            user=user,
        )
        return part

    @staticmethod
    @transaction.atomic
    def delete_part(part: Part, user: User) -> str:
        """Soft-delete a part by marking it inactive (preserves history)."""
        from apps.core.audit import log_action_direct, model_to_dict_simple

        name = str(part)
        old_values = model_to_dict_simple(part)
        part.is_active = False
        part.save(update_fields=['is_active', 'updated_at'])
        log_action_direct(
            table_name='Part',
            record_id=part.pk,
            action='DELETE',
            old_values=old_values,
            new_values={'is_active': False},
            changed_fields=['is_active'],
            user=user,
        )
        logger.info("Part soft-deleted: %s by %s", name, user)
        return name


class CategoryService:
    """Business logic for Category operations."""

    @staticmethod
    @transaction.atomic
    def create_category(form: Any, user: User) -> Category:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        category = form.save(commit=False)
        category.created_by = user
        category.save()
        log_action_direct(
            table_name='Category',
            record_id=category.pk,
            action='INSERT',
            new_values=model_to_dict_simple(category),
            user=user,
        )
        logger.info("Category created: %s by %s", category.name, user)
        return category

    @staticmethod
    @transaction.atomic
    def update_category(form: Any, user: User) -> Category:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        category = form.instance
        old_values = model_to_dict_simple(category)
        category = form.save(commit=False)
        category.updated_by = user
        category.save()
        log_action_direct(
            table_name='Category',
            record_id=category.pk,
            action='UPDATE',
            old_values=old_values,
            new_values=model_to_dict_simple(category),
            changed_fields=list(form.changed_data),
            user=user,
        )
        return category
