from django.contrib import admin
from .models import Supplier


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'city', 'country', 'is_active', 'parts_count']
    list_filter = ['is_active', 'country']
    search_fields = ['name', 'code', 'city']
