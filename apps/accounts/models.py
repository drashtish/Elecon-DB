from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Role(models.Model):
    """User roles for RBAC."""
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Permission(models.Model):
    """Granular permissions for resources."""
    name = models.CharField(max_length=100, unique=True)
    codename = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    resource = models.CharField(max_length=50)  # e.g., 'parts', 'suppliers'
    action = models.CharField(max_length=20)    # e.g., 'create', 'read', 'update', 'delete'

    class Meta:
        ordering = ['resource', 'action']

    def __str__(self):
        return self.codename


class RolePermission(models.Model):
    """Junction table linking roles to permissions."""
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='role_permissions')
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name='role_permissions')

    class Meta:
        verbose_name = 'Role Permission'
        verbose_name_plural = 'Role Permissions'
        constraints = [
            models.UniqueConstraint(
                fields=['role', 'permission'],
                name='unique_role_permission',
            ),
        ]

    def __str__(self) -> str:
        return f"{self.role.name} - {self.permission.codename}"


class User(AbstractUser):
    """Custom user model with role-based access and lockout support."""
    role = models.ForeignKey(
        Role, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='users'
    )
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=100, blank=True)

    # Account lockout fields
    failed_login_attempts = models.IntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    # Password expiry
    password_changed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['username']

    def __str__(self):
        return f"{self.get_full_name() or self.username}"

    def has_perm_code(self, codename):
        """Check if user has a specific permission by codename."""
        if self.is_superuser:
            return True
        if not self.role:
            return False
        return self.role.role_permissions.filter(
            permission__codename=codename
        ).exists()

    def get_permissions(self):
        """Get all permission codenames for this user."""
        if self.is_superuser:
            return set(Permission.objects.values_list('codename', flat=True))
        if not self.role:
            return set()
        return set(
            self.role.role_permissions.values_list(
                'permission__codename', flat=True
            )
        )

    @property
    def is_locked(self):
        """Check if the account is currently locked."""
        if self.locked_until and self.locked_until > timezone.now():
            return True
        return False

    @property
    def is_password_expired(self):
        """Check if password has exceeded the expiry period."""
        from django.conf import settings
        expiry_days = getattr(settings, 'PASSWORD_EXPIRY_DAYS', 90)
        if not self.password_changed_at:
            return False  # Never set → not expired (new accounts)
        delta = timezone.now() - self.password_changed_at
        return delta.days >= expiry_days

    @property
    def password_expires_in_days(self):
        """Return number of days until password expires. None if no expiry set."""
        from django.conf import settings
        expiry_days = getattr(settings, 'PASSWORD_EXPIRY_DAYS', 90)
        if not self.password_changed_at:
            return None
        delta = timezone.now() - self.password_changed_at
        remaining = expiry_days - delta.days
        return max(remaining, 0)

    def set_password(self, raw_password):
        """Override to track when password was last changed."""
        super().set_password(raw_password)
        self.password_changed_at = timezone.now()

    def record_failed_login(self):
        """Increment failed login counter and lock if threshold exceeded."""
        from django.conf import settings
        self.failed_login_attempts += 1
        max_attempts = getattr(settings, 'ACCOUNT_LOCKOUT_ATTEMPTS', 5)
        if self.failed_login_attempts >= max_attempts:
            lock_minutes = getattr(settings, 'ACCOUNT_LOCKOUT_DURATION_MINUTES', 30)
            self.locked_until = timezone.now() + timezone.timedelta(minutes=lock_minutes)
        self.save(update_fields=['failed_login_attempts', 'locked_until'])

    def reset_failed_logins(self):
        """Reset failed login counter on successful login."""
        self.failed_login_attempts = 0
        self.locked_until = None
        self.save(update_fields=['failed_login_attempts', 'locked_until'])


class LoginHistory(models.Model):
    """Track login attempts for auditing."""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='login_history',
        null=True, blank=True
    )
    username_attempted = models.CharField(max_length=150)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    success = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name_plural = 'Login histories'

    def __str__(self):
        status = 'Success' if self.success else 'Failed'
        return f"{self.username_attempted} - {status} - {self.timestamp}"
