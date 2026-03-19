"""
Tests for accounts app — user model, login, lockout, admin views.
"""
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from .models import User, Role, Permission, RolePermission, LoginHistory


class UserModelTest(TestCase):
    """Test custom User model."""

    def test_create_user(self):
        user = User.objects.create_user(
            username='testuser', email='test@example.com', password='testpass123!'
        )
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_create_superuser(self):
        admin = User.objects.create_superuser(
            username='admin', password='adminpass123!'
        )
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_staff)

    def test_str_representation(self):
        user = User.objects.create_user(
            username='john', first_name='John', last_name='Doe',
            password='testpass123!'
        )
        self.assertEqual(str(user), 'John Doe')

    def test_str_fallback_to_username(self):
        user = User.objects.create_user(username='john', password='testpass123!')
        self.assertEqual(str(user), 'john')


class AccountLockoutTest(TestCase):
    """Test account lockout mechanism."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='lockme', password='testpass123!'
        )

    def test_is_not_locked_by_default(self):
        self.assertFalse(self.user.is_locked)

    def test_failed_login_increments_counter(self):
        self.user.record_failed_login()
        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 1)

    def test_account_locks_after_max_attempts(self):
        for _ in range(5):
            self.user.record_failed_login()
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_locked)
        self.assertIsNotNone(self.user.locked_until)

    def test_successful_login_resets_counter(self):
        self.user.failed_login_attempts = 3
        self.user.save()
        self.user.reset_failed_logins()
        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)

    def test_expired_lock_is_not_locked(self):
        self.user.locked_until = timezone.now() - timedelta(minutes=1)
        self.user.save()
        self.assertFalse(self.user.is_locked)


class LoginViewTest(TestCase):
    """Test login flow."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='loginuser', password='correctpass123!'
        )

    def test_login_page_renders(self):
        response = self.client.get(reverse('accounts:login'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/login.html')

    def test_successful_login(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'loginuser', 'password': 'correctpass123!',
        })
        self.assertEqual(response.status_code, 302)  # redirect on success

    def test_failed_login(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'loginuser', 'password': 'wrongpass',
        })
        self.assertEqual(response.status_code, 200)  # stays on login page

    def test_login_creates_history_record(self):
        self.client.post(reverse('accounts:login'), {
            'username': 'loginuser', 'password': 'correctpass123!',
        })
        self.assertTrue(
            LoginHistory.objects.filter(
                username_attempted='loginuser', success=True
            ).exists()
        )


class AdminUserManagementTest(TestCase):
    """Test admin-only user management views."""

    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            username='admin', password='adminpass123!'
        )
        self.regular_user = User.objects.create_user(
            username='regular', password='regularpass123!'
        )
        self.client.login(username='admin', password='adminpass123!')

    def test_user_list_accessible_by_admin(self):
        response = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(response.status_code, 200)

    def test_user_list_forbidden_for_regular_user(self):
        self.client.logout()
        self.client.login(username='regular', password='regularpass123!')
        response = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(response.status_code, 403)

    def test_create_user(self):
        response = self.client.post(reverse('accounts:user_create'), {
            'username': 'newuser',
            'email': 'new@test.com',
            'first_name': 'New',
            'last_name': 'User',
            'password1': 'ComplexPass!23',
            'password2': 'ComplexPass!23',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_toggle_user_active(self):
        self.client.post(
            reverse('accounts:user_toggle_active', args=[self.regular_user.pk])
        )
        self.regular_user.refresh_from_db()
        self.assertFalse(self.regular_user.is_active)

    def test_toggle_requires_post(self):
        response = self.client.get(
            reverse('accounts:user_toggle_active', args=[self.regular_user.pk])
        )
        self.assertEqual(response.status_code, 405)  # Method Not Allowed

    def test_cannot_toggle_self(self):
        """Admin should not be able to deactivate themselves."""
        response = self.client.post(
            reverse('accounts:user_toggle_active', args=[self.admin.pk])
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)  # Should still be active

    def test_password_change_page(self):
        """Authenticated users should be able to access password change page."""
        response = self.client.get(reverse('accounts:password_change'))
        self.assertEqual(response.status_code, 200)


class RateLimitTest(TestCase):
    """Test IP-based login rate limiting."""

    def test_rate_limit_blocks_after_threshold(self):
        from django.conf import settings
        limit = settings.LOGIN_RATE_LIMIT
        for i in range(limit):
            self.client.post(reverse('accounts:login'), {
                'username': 'nonexistent', 'password': 'wrong',
            })
        # One more should be blocked
        response = self.client.post(reverse('accounts:login'), {
            'username': 'nonexistent', 'password': 'wrong',
        })
        self.assertEqual(response.status_code, 429)
