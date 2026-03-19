from django.contrib import admin
from .models import Category, Unit, Part, TechnicalSpecification, AlternatePart, PriceHistory


class TechnicalSpecificationInline(admin.TabularInline):
    model = TechnicalSpecification
    extra = 1


class PriceHistoryInline(admin.TabularInline):
    model = PriceHistory
    extra = 0
    readonly_fields = ['created_at']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'parent', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'code']


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ['name', 'symbol', 'category']
    list_filter = ['category']


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = ['eimco_part_number', 'name', 'category', 'supplier', 'make', 'unit_price', 'currency', 'is_active']
    list_filter = ['category', 'is_active', 'is_obsolete', 'currency']
    search_fields = ['eimco_part_number', 'part_number', 'name', 'model_code', 'make']
    inlines = [TechnicalSpecificationInline, PriceHistoryInline]
    date_hierarchy = 'created_at'


@admin.register(AlternatePart)
class AlternatePartAdmin(admin.ModelAdmin):
    list_display = ['primary_part', 'alternate_part', 'is_verified']
    list_filter = ['is_verified']
