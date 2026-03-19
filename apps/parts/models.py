from django.db import models
from django.db.models import UniqueConstraint

from apps.core.models import TimeStampedModel
from apps.parts.managers import PartManager, CategoryQuerySet


class Category(TimeStampedModel):
    """Component categories (Pumps, Motors, Valves, etc.)."""
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='subcategories'
    )
    is_active = models.BooleanField(default=True)

    objects = CategoryQuerySet.as_manager()

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Unit(TimeStampedModel):
    """Units of measurement (Bar, LPM, CC/Rev, etc.)."""
    name = models.CharField(max_length=50, unique=True)
    symbol = models.CharField(max_length=20)
    category = models.CharField(
        max_length=50,
        help_text="Unit category: pressure, flow, displacement, etc.",
    )

    class Meta:
        ordering = ['category', 'name']
        verbose_name = 'Unit'
        verbose_name_plural = 'Units'

    def __str__(self):
        return f"{self.name} ({self.symbol})"


class Part(TimeStampedModel):
    """Main hydraulic component/part record."""
    part_number = models.CharField(max_length=100, db_index=True)
    eimco_part_number = models.CharField(max_length=100, blank=True, db_index=True)
    manufacturer_part_number = models.CharField(max_length=100, blank=True)
    name = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name='parts'
    )
    supplier = models.ForeignKey(
        'suppliers.Supplier', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='parts'
    )
    make = models.CharField(max_length=200, blank=True)
    model_code = models.CharField(max_length=300, blank=True)
    application = models.CharField(max_length=300, blank=True)

    # Pricing
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default='INR', blank=True)

    # Ordering
    minimum_order_quantity = models.IntegerField(default=1)
    lead_time_days = models.IntegerField(null=True, blank=True)
    last_order_date = models.DateField(null=True, blank=True)
    last_order_number = models.CharField(max_length=100, blank=True)

    # Status
    is_active = models.BooleanField(default=True)
    is_obsolete = models.BooleanField(default=False)
    replacement_part = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='replaces'
    )

    objects = PartManager()

    class Meta:
        verbose_name = 'Part'
        verbose_name_plural = 'Parts'
        indexes = [
            models.Index(fields=['make'], name='idx_part_make'),
            models.Index(fields=['is_active'], name='idx_part_active'),
            models.Index(fields=['category', 'is_active'], name='idx_part_cat_active'),
        ]

    def __str__(self) -> str:
        return f"{self.eimco_part_number or self.part_number} - {self.name}"


class TechnicalSpecification(models.Model):
    """Flexible key-value technical specs for parts."""
    part = models.ForeignKey(
        Part, on_delete=models.CASCADE, related_name='specifications'
    )
    spec_name = models.CharField(max_length=100, db_index=True)
    spec_value = models.CharField(max_length=255)
    numeric_value = models.DecimalField(
        max_digits=15, decimal_places=4, null=True, blank=True
    )
    unit = models.ForeignKey(
        Unit, on_delete=models.SET_NULL, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['spec_name']
        verbose_name = 'Technical Specification'
        verbose_name_plural = 'Technical Specifications'
        constraints = [
            UniqueConstraint(fields=['part', 'spec_name'], name='unique_part_spec'),
        ]

    def __str__(self) -> str:
        return f"{self.spec_name}: {self.spec_value}"


class AlternatePart(models.Model):
    """Cross-reference for interchangeable parts."""
    primary_part = models.ForeignKey(
        Part, on_delete=models.CASCADE, related_name='alternates'
    )
    alternate_part = models.ForeignKey(
        Part, on_delete=models.CASCADE, related_name='alternate_for'
    )
    compatibility_notes = models.TextField(blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True
    )

    class Meta:
        verbose_name = 'Alternate Part'
        verbose_name_plural = 'Alternate Parts'
        constraints = [
            UniqueConstraint(
                fields=['primary_part', 'alternate_part'],
                name='unique_alternate_pair',
            ),
        ]

    def __str__(self) -> str:
        return f"{self.primary_part} <-> {self.alternate_part}"


class PriceHistory(models.Model):
    """Track price changes over time."""
    part = models.ForeignKey(
        Part, on_delete=models.CASCADE, related_name='price_history'
    )
    old_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    new_price = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='INR')
    effective_date = models.DateField()
    changed_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True
    )
    change_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-effective_date']
        verbose_name_plural = 'Price histories'

    def __str__(self):
        return f"{self.part} - {self.old_price} -> {self.new_price}"
