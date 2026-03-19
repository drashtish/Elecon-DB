from django.contrib import admin
from .models import Machine, PartMachineAssociation


class PartMachineInline(admin.TabularInline):
    model = PartMachineAssociation
    extra = 1


@admin.register(Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'machine_type', 'manufacturer', 'is_active']
    list_filter = ['is_active', 'machine_type']
    search_fields = ['name', 'code', 'manufacturer']
    inlines = [PartMachineInline]
