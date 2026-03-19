from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['table_name', 'record_id', 'action', 'user', 'created_at']
    list_filter = ['action', 'table_name', 'created_at']
    search_fields = ['table_name', 'record_id']
    readonly_fields = ['table_name', 'record_id', 'action', 'old_values', 'new_values', 'changed_fields', 'user', 'ip_address', 'created_at']
    date_hierarchy = 'created_at'
