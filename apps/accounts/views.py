from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.sessions.models import Session
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from django.conf import settings
from django.views.decorators.http import require_POST

import logging

from .models import User, LoginHistory
from .forms import LoginForm, UserForm, UserCreateForm, AdminPasswordResetForm
from apps.core.models import AuditLog
from apps.core.audit import get_client_ip, log_action_direct
from apps.core.mixins import admin_required

security_logger = logging.getLogger('security')


# ─── Auth Views ──────────────────────────────────────────────────────────

class CustomLoginView(auth_views.LoginView):
    form_class = LoginForm
    template_name = 'accounts/login.html'

    def form_valid(self, form):
        """Successful login: check lockout, record history, reset counters."""
        user = form.get_user()
        ip = get_client_ip(self.request)

        # Check if account is locked
        if user.is_locked:
            remaining = (user.locked_until - timezone.now()).seconds // 60
            messages.error(
                self.request,
                f'Account is locked. Try again in {remaining + 1} minute(s).'
            )
            LoginHistory.objects.create(
                user=user,
                username_attempted=user.username,
                ip_address=ip,
                user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
                success=False,
            )
            security_logger.warning(
                'Locked account login attempt: user=%s ip=%s',
                user.username, ip,
            )
            return self.form_invalid(form)

        # Successful login
        user.reset_failed_logins()
        LoginHistory.objects.create(
            user=user,
            username_attempted=user.username,
            ip_address=ip,
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            success=True,
        )
        security_logger.info('Login success: user=%s ip=%s', user.username, ip)

        # ── Single-device login: invalidate all other sessions ──
        response = super().form_valid(form)
        current_session_key = self.request.session.session_key
        for session in Session.objects.filter(expire_date__gte=timezone.now()):
            try:
                data = session.get_decoded()
                if (
                    data.get('_auth_user_id') == str(user.pk)
                    and session.session_key != current_session_key
                ):
                    session.delete()
            except Exception:
                continue
        security_logger.info(
            'Single-device enforcement: cleared other sessions for user=%s',
            user.username,
        )
        return response

    def form_invalid(self, form):
        """Failed login: increment counter, record history."""
        username = form.data.get('username', '')
        ip = get_client_ip(self.request)
        try:
            user = User.objects.get(username=username)
            if not user.is_locked:
                user.record_failed_login()
                if user.is_locked:
                    security_logger.warning(
                        'Account locked after repeated failures: user=%s ip=%s',
                        username, ip,
                    )
            LoginHistory.objects.create(
                user=user,
                username_attempted=username,
                ip_address=ip,
                user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
                success=False,
            )
        except User.DoesNotExist:
            LoginHistory.objects.create(
                username_attempted=username,
                ip_address=ip,
                user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
                success=False,
            )
        security_logger.warning('Login failed: username=%s ip=%s', username, ip)
        return super().form_invalid(form)


class CustomLogoutView(auth_views.LogoutView):
    next_page = '/accounts/login/'
    http_method_names = ['post']  # Require POST for logout (CSRF-safe)


class CustomPasswordChangeView(auth_views.PasswordChangeView):
    """Allow authenticated users to change their own password."""
    template_name = 'accounts/password_change.html'
    success_url = '/accounts/profile/'

    def form_valid(self, form):
        response = super().form_valid(form)
        security_logger.info(
            'Password changed by user %s', self.request.user.username,
        )
        messages.success(self.request, 'Your password has been changed successfully.')
        return response


# ─── Profile ─────────────────────────────────────────────────────────────

@login_required
def profile(request):
    login_history = LoginHistory.objects.filter(user=request.user)[:10]
    return render(request, 'accounts/profile.html', {'login_history': login_history})


# ─── User Management (Admin Only) ────────────────────────────────────────
# admin_required is now imported from apps.core.mixins


@login_required
@admin_required
def user_list(request):
    """List all users."""
    users = User.objects.select_related('role').all()
    query = request.GET.get('q', '')
    if query:
        users = users.filter(
            Q(username__icontains=query) | Q(email__icontains=query) |
            Q(first_name__icontains=query) | Q(last_name__icontains=query)
        )
    paginator = Paginator(users, settings.ITEMS_PER_PAGE)
    page = request.GET.get('page', 1)
    users_page = paginator.get_page(page)
    context = {
        'users': users_page,
        'query': query,
        'total_count': paginator.count,
    }
    if request.headers.get('HX-Request'):
        return render(request, 'accounts/user_list_partial.html', context)
    return render(request, 'accounts/user_list.html', context)


@login_required
@admin_required
def user_create(request):
    """Create a new user."""
    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            user = form.save()
            log_action_direct(
                table_name='User',
                record_id=user.pk,
                action='INSERT',
                new_values={'username': user.username, 'email': user.email,
                            'role': str(user.role) if user.role else None},
                user=request.user,
            )
            security_logger.info(
                'User created: %s by admin %s', user.username, request.user.username,
            )
            messages.success(request, f'User "{user.username}" created successfully.')
            return redirect('accounts:user_list')
    else:
        form = UserCreateForm()
    return render(request, 'accounts/user_form.html', {'form': form, 'title': 'Create User'})


@login_required
@admin_required
def user_edit(request, pk):
    """Edit an existing user."""
    user_obj = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=user_obj)
        if form.is_valid():
            form.save()
            log_action_direct(
                table_name='User',
                record_id=user_obj.pk,
                action='UPDATE',
                changed_fields=list(form.changed_data),
                user=request.user,
            )
            messages.success(request, f'User "{user_obj.username}" updated.')
            return redirect('accounts:user_list')
    else:
        form = UserForm(instance=user_obj)
    return render(request, 'accounts/user_form.html', {
        'form': form,
        'title': f'Edit User: {user_obj.username}',
        'edit_user': user_obj,
    })


@login_required
@admin_required
@require_POST
def user_toggle_active(request, pk):
    """Activate/deactivate a user (with self-toggle guard)."""
    user_obj = get_object_or_404(User, pk=pk)
    if user_obj == request.user:
        messages.error(request, 'You cannot deactivate your own account.')
        return redirect('accounts:user_list')
    # Prevent deactivating the last superuser
    if user_obj.is_superuser and user_obj.is_active:
        active_superusers = User.objects.filter(is_superuser=True, is_active=True).count()
        if active_superusers <= 1:
            messages.error(request, 'Cannot deactivate the last active superuser.')
            return redirect('accounts:user_list')
    user_obj.is_active = not user_obj.is_active
    user_obj.save(update_fields=['is_active'])
    status = 'activated' if user_obj.is_active else 'deactivated'
    log_action_direct(
        table_name='User',
        record_id=user_obj.pk,
        action='UPDATE',
        new_values={'is_active': user_obj.is_active},
        changed_fields=['is_active'],
        user=request.user,
    )
    security_logger.info(
        'User %s %s by admin %s', user_obj.username, status, request.user.username,
    )
    messages.success(request, f'User "{user_obj.username}" {status}.')
    return redirect('accounts:user_list')


@login_required
@admin_required
def user_reset_password(request, pk):
    """Admin resets a user's password (with audit logging)."""
    user_obj = get_object_or_404(User, pk=pk)
    # Prevent non-superusers from resetting superuser passwords
    if user_obj.is_superuser and not request.user.is_superuser:
        messages.error(request, 'Only superusers can reset superuser passwords.')
        return redirect('accounts:user_list')
    if request.method == 'POST':
        form = AdminPasswordResetForm(request.POST)
        if form.is_valid():
            user_obj.set_password(form.cleaned_data['new_password1'])
            user_obj.failed_login_attempts = 0
            user_obj.locked_until = None
            user_obj.save()
            log_action_direct(
                table_name='User',
                record_id=user_obj.pk,
                action='UPDATE',
                new_values={'password': '***reset***', 'failed_login_attempts': 0,
                            'locked_until': None},
                changed_fields=['password', 'failed_login_attempts', 'locked_until'],
                user=request.user,
            )
            security_logger.info(
                'Password reset for %s by admin %s',
                user_obj.username, request.user.username,
            )
            messages.success(request, f'Password for "{user_obj.username}" has been reset.')
            return redirect('accounts:user_list')
    else:
        form = AdminPasswordResetForm()
    return render(request, 'accounts/user_reset_password.html', {
        'form': form,
        'reset_user': user_obj,
    })


# ─── Audit Log (Admin Only) ──────────────────────────────────────────────

@login_required
@admin_required
def audit_log_view(request):
    """View recent audit log entries."""
    logs = AuditLog.objects.select_related('user').all()

    # Filters
    table = request.GET.get('table', '')
    action = request.GET.get('action', '')
    if table:
        logs = logs.filter(table_name__icontains=table)
    if action:
        logs = logs.filter(action=action)

    paginator = Paginator(logs, 50)
    page = request.GET.get('page', 1)
    logs_page = paginator.get_page(page)
    return render(request, 'accounts/audit_log.html', {
        'logs': logs_page,
        'filter_table': table,
        'filter_action': action,
    })
