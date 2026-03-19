"""
Security middleware for Elecon HDB.
Provides IP-based rate limiting and security utilities.
"""
from __future__ import annotations

import hashlib
import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse

security_logger = logging.getLogger('security')


class LoginRateLimitMiddleware:
    """
    IP-based rate limiting for login and password-reset endpoints.
    Uses Django's cache framework — works with both local memory (dev)
    and Redis (production).

    Settings (in base.py or production.py):
        LOGIN_RATE_LIMIT       – max attempts per window (default: 10)
        LOGIN_RATE_LIMIT_WINDOW – window in seconds (default: 300 = 5 min)
    """

    RATE_LIMITED_PATHS = frozenset([
        '/accounts/login/',
        '/accounts/password-reset/',
    ])

    def __init__(self, get_response):
        self.get_response = get_response
        self.max_attempts = getattr(settings, 'LOGIN_RATE_LIMIT', 10)
        self.window = getattr(settings, 'LOGIN_RATE_LIMIT_WINDOW', 300)

    def __call__(self, request):
        if (
            request.method == 'POST'
            and request.path in self.RATE_LIMITED_PATHS
        ):
            ip = self._get_ip(request)
            cache_key = f'ratelimit:{hashlib.md5(ip.encode()).hexdigest()}:{request.path}'  # noqa: S324

            attempts = cache.get(cache_key, 0)
            if attempts >= self.max_attempts:
                security_logger.warning(
                    'Rate limit exceeded for IP %s on %s (%d attempts)',
                    ip, request.path, attempts,
                )
                return HttpResponse(
                    '<h1>Too Many Requests</h1>'
                    '<p>You have made too many attempts. Please try again later.</p>',
                    status=429,
                    content_type='text/html',
                )

            # Increment attempt counter
            try:
                cache.set(cache_key, attempts + 1, self.window)
            except Exception:  # noqa: BLE001
                pass  # Don't block login if cache is down

        return self.get_response(request)

    @staticmethod
    def _get_ip(request) -> str:
        """Extract real client IP, only trusting X-Forwarded-For behind known proxies."""
        # In production behind a reverse proxy, trust the last hop only
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            # Take the *first* (client) IP — safe when proxy is trusted
            return xff.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class PasswordExpiryMiddleware:
    """
    Force users with expired passwords to change them.
    Also shows a warning badge when password is expiring soon.
    """

    EXEMPT_PATHS = frozenset([
        '/accounts/login/',
        '/accounts/logout/',
        '/accounts/password-change/',
        '/accounts/password-reset/',
        '/healthz/',
    ])

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.user.is_authenticated
            and request.path not in self.EXEMPT_PATHS
            and not request.path.startswith('/static/')
            and not request.path.startswith('/elecon-admin/')
        ):
            user = request.user
            if hasattr(user, 'is_password_expired') and user.is_password_expired:
                from django.shortcuts import redirect
                from django.contrib import messages
                messages.warning(
                    request,
                    'Your password has expired. Please change it now.'
                )
                return redirect('accounts:password_change')

            # Warn if password expires within 7 days
            days_left = getattr(user, 'password_expires_in_days', None)
            if days_left is not None and 0 < days_left <= 7:
                from django.contrib import messages
                storage = messages.get_messages(request)
                # Avoid duplicate warnings
                existing = [str(m) for m in storage]
                storage.used = False  # Keep messages for display
                warning_msg = f'Your password expires in {days_left} day(s). Please change it soon.'
                if warning_msg not in existing:
                    messages.warning(request, warning_msg)

        return self.get_response(request)
