from django.contrib import admin
from .models import User, Role, Permission, RolePermission, LoginHistory


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'department', 'is_active', 'is_staff']
    list_filter = ['is_active', 'is_staff', 'role', 'department']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    list_editable = ['is_active']
    readonly_fields = ['failed_login_attempts', 'locked_until', 'date_joined', 'last_login']


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['name', 'description', 'created_at']
    search_fields = ['name']


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ['codename', 'name', 'resource', 'action']
    list_filter = ['resource', 'action']
    search_fields = ['name', 'codename']


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ['role', 'permission']
    list_filter = ['role']


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    list_display = ['username_attempted', 'user', 'success', 'ip_address', 'timestamp']
    list_filter = ['success', 'timestamp']
    search_fields = ['username_attempted']
    readonly_fields = ['user', 'username_attempted', 'ip_address', 'user_agent', 'success', 'timestamp']
