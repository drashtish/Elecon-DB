"""
RBAC permission utilities for Elecon HDB.
Provides decorators and helpers to enforce role-based access control.
"""
from functools import wraps
from django.http import HttpResponseForbidden
from django.shortcuts import render


def permission_required(resource, action):
    """
    Decorator that checks if the logged-in user has a specific permission.
    Usage: @permission_required('parts', 'create')
    
    Permission codenames follow the pattern: resource.action
    e.g., 'parts.create', 'suppliers.update', 'machines.delete'
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            codename = f'{resource}.{action}'
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login
                return redirect_to_login(request.get_full_path())
            if request.user.has_perm_code(codename):
                return view_func(request, *args, **kwargs)
            return render(request, 'errors/403.html', {
                'required_permission': codename,
                'user_role': getattr(request.user, 'role', None),
            }, status=403)
        return _wrapped_view
    return decorator


def user_permissions(request):
    """
    Context processor that injects the current user's permissions into
    every template context. Templates can use:
      {% if perms.parts.create %} ... {% endif %}
    """
    if not request.user.is_authenticated:
        return {'perms': {}}
    
    user_perms = request.user.get_permissions()
    
    # Build a nested dict: perms.parts.create, perms.suppliers.delete, etc.
    perms_dict = {}
    for codename in user_perms:
        parts = codename.split('.')
        if len(parts) == 2:
            resource, action = parts
            if resource not in perms_dict:
                perms_dict[resource] = {}
            perms_dict[resource][action] = True
    
    return {
        'user_perms': perms_dict,
        'user_role': getattr(request.user, 'role', None),
    }
