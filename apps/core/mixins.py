"""
Reusable mixins for Elecon HDB views.
Provides audit logging, permission checking, and common patterns for CBVs.
"""
from __future__ import annotations

import logging
from functools import wraps
from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import HttpResponseForbidden
from django.shortcuts import render

logger = logging.getLogger(__name__)


# ── CBV Mixins ──────────────────────────────────────────────────────────


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin: only superusers or staff can access."""

    def test_func(self) -> bool:
        return self.request.user.is_superuser or self.request.user.is_staff

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            return render(self.request, 'errors/403.html', status=403)
        return super().handle_no_permission()


class PermissionRequiredMixin(LoginRequiredMixin):
    """
    CBV mixin that checks Elecon RBAC permissions.
    Set `required_resource` and `required_action` on the view class.

    Example:
        class PartCreateView(PermissionRequiredMixin, CreateView):
            required_resource = 'parts'
            required_action = 'create'
    """

    required_resource: str = ''
    required_action: str = ''

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        codename = f'{self.required_resource}.{self.required_action}'
        if not request.user.has_perm_code(codename):
            return render(request, 'errors/403.html', {
                'required_permission': codename,
                'user_role': getattr(request.user, 'role', None),
            }, status=403)

        return super().dispatch(request, *args, **kwargs)




def admin_required(view_func):
    """Decorator: only superusers or staff can access. Properly uses @wraps."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_superuser or request.user.is_staff):
            return render(request, 'errors/403.html', status=403)
        return view_func(request, *args, **kwargs)
    return _wrapped
