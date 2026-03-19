"""
Service layer for Machines app.
"""
from __future__ import annotations

import logging
from typing import Any

from django.db import transaction
from django.db.models import QuerySet, Q, Count

from apps.accounts.models import User
from apps.machines.models import Machine

logger = logging.getLogger(__name__)


class MachineService:
    """Business logic for Machine CRUD operations."""

    @staticmethod
    def get_machines_with_counts() -> QuerySet[Machine]:
        """Return machines annotated with part association counts."""
        return Machine.objects.annotate(part_count=Count('part_associations')).order_by('name')

    @staticmethod
    def search_machines(queryset: QuerySet[Machine], query: str) -> QuerySet[Machine]:
        if not query:
            return queryset
        return queryset.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(machine_type__icontains=query)
        )

    @staticmethod
    @transaction.atomic
    def create_machine(form: Any, user: User) -> Machine:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        machine = form.save(commit=False)
        machine.created_by = user
        machine.save()
        log_action_direct(
            table_name='Machine',
            record_id=machine.pk,
            action='INSERT',
            new_values=model_to_dict_simple(machine),
            user=user,
        )
        logger.info("Machine created: %s by %s", machine.name, user)
        return machine

    @staticmethod
    @transaction.atomic
    def update_machine(form: Any, user: User) -> Machine:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        machine = form.instance
        old_values = model_to_dict_simple(machine)
        machine = form.save(commit=False)
        machine.updated_by = user
        machine.save()
        log_action_direct(
            table_name='Machine',
            record_id=machine.pk,
            action='UPDATE',
            old_values=old_values,
            new_values=model_to_dict_simple(machine),
            changed_fields=list(form.changed_data),
            user=user,
        )
        logger.info("Machine updated: %s by %s", machine.name, user)
        return machine

    @staticmethod
    @transaction.atomic
    def delete_machine(machine: Machine, user: User) -> str:
        from apps.core.audit import log_action_direct, model_to_dict_simple

        name = machine.name
        old_values = model_to_dict_simple(machine)
        log_action_direct(
            table_name='Machine',
            record_id=machine.pk,
            action='DELETE',
            old_values=old_values,
            user=user,
        )
        machine.delete()
        logger.info("Machine deleted: %s by %s", name, user)
        return name
