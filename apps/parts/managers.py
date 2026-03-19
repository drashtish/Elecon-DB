"""
Custom QuerySet managers for Parts app.
Encapsulates common query patterns for reuse across views and services.
"""
from __future__ import annotations

from django.db import models
from django.db.models import QuerySet, Q, Count


class ActiveManager(models.Manager):
    """Manager that returns only active records by default."""

    def get_queryset(self) -> QuerySet:
        return super().get_queryset().filter(is_active=True)


class PartQuerySet(models.QuerySet):
    """Chainable query methods for Part."""

    def active(self) -> PartQuerySet:
        return self.filter(is_active=True)

    def obsolete(self) -> PartQuerySet:
        return self.filter(is_obsolete=True)

    def with_relations(self) -> PartQuerySet:
        return self.select_related('category', 'supplier')

    def with_specs(self) -> PartQuerySet:
        return self.prefetch_related('specifications', 'specifications__unit')

    def by_category(self, category_id: int) -> PartQuerySet:
        return self.filter(category_id=category_id)

    def by_supplier(self, supplier_name: str) -> PartQuerySet:
        return self.filter(supplier__name__icontains=supplier_name)

    def in_price_range(
        self,
        min_price: float | None = None,
        max_price: float | None = None,
    ) -> PartQuerySet:
        qs = self
        if min_price is not None:
            qs = qs.filter(unit_price__gte=min_price)
        if max_price is not None:
            qs = qs.filter(unit_price__lte=max_price)
        return qs

    def search(self, query: str) -> PartQuerySet:
        if not query:
            return self
        return self.filter(
            Q(eimco_part_number__icontains=query)
            | Q(part_number__icontains=query)
            | Q(name__icontains=query)
            | Q(model_code__icontains=query)
            | Q(make__icontains=query)
            | Q(description__icontains=query)
        )


class PartManager(models.Manager):
    """Custom manager that exposes PartQuerySet methods."""

    def get_queryset(self) -> PartQuerySet:
        return PartQuerySet(self.model, using=self._db)

    def active(self) -> PartQuerySet:
        return self.get_queryset().active()

    def with_relations(self) -> PartQuerySet:
        return self.get_queryset().with_relations()

    def search(self, query: str) -> PartQuerySet:
        return self.get_queryset().search(query)


class CategoryQuerySet(models.QuerySet):
    """Chainable query methods for Category."""

    def active(self) -> CategoryQuerySet:
        return self.filter(is_active=True)

    def with_part_counts(self) -> CategoryQuerySet:
        return self.annotate(part_count=Count('parts'))

    def top_level(self) -> CategoryQuerySet:
        return self.filter(parent__isnull=True)
