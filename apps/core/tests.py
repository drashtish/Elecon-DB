"""
Tests for core app — audit logging, permissions, mixins.
"""
from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model

from apps.core.models import AuditLog
from apps.core.audit import log_action_direct, model_to_dict_simple
from apps.core.permissions import permission_required
from apps.accounts.models import Role, Permission, RolePermission

User = get_user_model()


class AuditLogModelTest(TestCase):
    """Test AuditLog model."""

    def test_create_audit_log(self):
        log = AuditLog.objects.create(
            table_name='Part',
            record_id=1,
            action='INSERT',
            new_values={'name': 'Test Part'},
        )
        self.assertEqual(log.table_name, 'Part')
        self.assertEqual(log.action, 'INSERT')
        self.assertIsNotNone(log.created_at)

    def test_audit_log_str(self):
        log = AuditLog(table_name='Part', record_id=42, action='UPDATE')
        self.assertEqual(str(log), 'UPDATE on Part (#42)')


class AuditLogDirectTest(TestCase):
    """Test the log_action_direct utility."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='auditor', password='testpass123!'
        )

    def test_log_action_direct_creates_entry(self):
        log = log_action_direct(
            table_name='Supplier',
            record_id=5,
            action='DELETE',
            user=self.user,
            old_values={'name': 'Old Supplier'},
        )
        self.assertEqual(AuditLog.objects.count(), 1)
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.action, 'DELETE')

    def test_log_action_direct_without_user(self):
        log = log_action_direct(
            table_name='Machine',
            record_id=10,
            action='INSERT',
        )
        self.assertIsNone(log.user)


class ModelToDictTest(TestCase):
    """Test model_to_dict_simple utility."""

    def test_converts_model_to_dict(self):
        user = User.objects.create_user(
            username='dictuser', email='dict@test.com', password='testpass123!'
        )
        result = model_to_dict_simple(user, fields=['username', 'email'])
        self.assertEqual(result['username'], 'dictuser')
        self.assertEqual(result['email'], 'dict@test.com')
        self.assertNotIn('password', result)


class RBACPermissionTest(TestCase):
    """Test role-based access control."""

    def setUp(self):
        self.role = Role.objects.create(name='Editor')
        self.perm = Permission.objects.create(
            name='Create Parts',
            codename='parts.create',
            resource='parts',
            action='create',
        )
        RolePermission.objects.create(role=self.role, permission=self.perm)
        self.user = User.objects.create_user(
            username='editor', password='testpass123!', role=self.role,
        )

    def test_user_has_permission(self):
        self.assertTrue(self.user.has_perm_code('parts.create'))

    def test_user_missing_permission(self):
        self.assertFalse(self.user.has_perm_code('parts.delete'))

    def test_superuser_has_all_permissions(self):
        superuser = User.objects.create_superuser(
            username='admin', password='adminpass123!'
        )
        self.assertTrue(superuser.has_perm_code('anything.goes'))

    def test_user_without_role_has_no_permissions(self):
        user = User.objects.create_user(
            username='norole', password='testpass123!'
        )
        self.assertFalse(user.has_perm_code('parts.create'))

    def test_get_permissions_returns_set(self):
        perms = self.user.get_permissions()
        self.assertIsInstance(perms, set)
        self.assertIn('parts.create', perms)


class HealthCheckTest(TestCase):
    """Test health check endpoint."""

    def test_health_check_returns_200(self):
        from django.test import Client
        client = Client()
        response = client.get('/healthz/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'healthy')
        self.assertEqual(data['database'], 'ok')
