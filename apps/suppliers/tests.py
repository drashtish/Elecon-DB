"""
Tests for suppliers app — models, services, views.
"""
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from .models import Supplier
from .services import SupplierService
from apps.accounts.models import Role, Permission, RolePermission

User = get_user_model()


class SupplierModelTest(TestCase):
    """Test Supplier model."""

    def test_create_supplier(self):
        supplier = Supplier.objects.create(
            name='Bosch Rexroth', code='BREX',
            city='Ahmedabad', country='India',
        )
        self.assertEqual(str(supplier), 'Bosch Rexroth')
        self.assertTrue(supplier.is_active)

    def test_parts_count_property(self):
        supplier = Supplier.objects.create(name='Test', code='TST')
        self.assertEqual(supplier.parts_count, 0)


class SupplierServiceTest(TestCase):
    """Test SupplierService."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='svcuser', password='testpass123!'
        )

    def test_get_suppliers_with_counts(self):
        Supplier.objects.create(name='S1', code='S1')
        qs = SupplierService.get_suppliers_with_counts()
        self.assertTrue(hasattr(qs.first(), 'part_count'))

    def test_search_suppliers(self):
        Supplier.objects.create(name='Bosch', code='B1', city='Delhi')
        Supplier.objects.create(name='Parker', code='P1', city='Mumbai')
        qs = Supplier.objects.all()
        results = SupplierService.search_suppliers(qs, 'Bosch')
        self.assertEqual(results.count(), 1)


class SupplierViewTest(TestCase):
    """Test supplier views."""

    def setUp(self):
        self.client = Client()
        self.role = Role.objects.create(name='SupplierMgr')
        for action in ['create', 'read', 'update', 'delete']:
            perm = Permission.objects.create(
                name=f'{action} suppliers',
                codename=f'suppliers.{action}',
                resource='suppliers',
                action=action,
            )
            RolePermission.objects.create(role=self.role, permission=perm)
        self.user = User.objects.create_user(
            username='supmgr', password='testpass123!', role=self.role,
        )
        self.client.login(username='supmgr', password='testpass123!')

    def test_supplier_list_renders(self):
        response = self.client.get(reverse('suppliers:list'))
        self.assertEqual(response.status_code, 200)

    def test_supplier_detail_renders(self):
        supplier = Supplier.objects.create(name='Test', code='TST')
        response = self.client.get(reverse('suppliers:detail', args=[supplier.pk]))
        self.assertEqual(response.status_code, 200)
