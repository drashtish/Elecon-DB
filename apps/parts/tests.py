"""
Tests for parts app — models, managers, services, views.
"""
from decimal import Decimal

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from .models import Part, Category, TechnicalSpecification, AlternatePart, PriceHistory
from .services import PartService, CategoryService
from apps.suppliers.models import Supplier
from apps.accounts.models import Role, Permission, RolePermission

User = get_user_model()


class CategoryModelTest(TestCase):
    """Test Category model."""

    def test_create_category(self):
        cat = Category.objects.create(name='Pumps', code='PMP')
        self.assertEqual(str(cat), 'Pumps')
        self.assertTrue(cat.is_active)

    def test_active_manager(self):
        Category.objects.create(name='Active Cat', code='ACT', is_active=True)
        Category.objects.create(name='Inactive Cat', code='INA', is_active=False)
        active = Category.objects.active()
        self.assertEqual(active.count(), 1)

    def test_with_part_counts(self):
        cat = Category.objects.create(name='Valves', code='VLV')
        Part.objects.create(part_number='P001', name='Test Valve', category=cat)
        qs = Category.objects.with_part_counts()
        self.assertEqual(qs.get(pk=cat.pk).part_count, 1)


class PartModelTest(TestCase):
    """Test Part model."""

    def setUp(self):
        self.category = Category.objects.create(name='Pumps', code='PMP')

    def test_create_part(self):
        part = Part.objects.create(
            part_number='P001',
            name='Hydraulic Pump',
            category=self.category,
            unit_price=Decimal('1500.00'),
        )
        self.assertTrue(part.is_active)
        self.assertFalse(part.is_obsolete)

    def test_str_with_eimco_number(self):
        part = Part.objects.create(
            part_number='P001',
            eimco_part_number='EIM-001',
            name='Test Part',
            category=self.category,
        )
        self.assertIn('EIM-001', str(part))

    def test_custom_manager_active(self):
        Part.objects.create(
            part_number='P001', name='Active', category=self.category, is_active=True,
        )
        Part.objects.create(
            part_number='P002', name='Inactive', category=self.category, is_active=False,
        )
        self.assertEqual(Part.objects.active().count(), 1)

    def test_custom_manager_search(self):
        Part.objects.create(
            part_number='HYD-001', name='Hydraulic Motor',
            category=self.category, make='Rexroth',
        )
        Part.objects.create(
            part_number='ELE-001', name='Electric Motor',
            category=self.category, make='Siemens',
        )
        results = Part.objects.search('Rexroth')
        self.assertEqual(results.count(), 1)

    def test_custom_manager_with_relations(self):
        Part.objects.create(
            part_number='P001', name='Test', category=self.category,
        )
        # Should not raise — verifies select_related works
        part = Part.objects.with_relations().first()
        self.assertIsNotNone(part.category)

    def test_custom_manager_price_range(self):
        Part.objects.create(
            part_number='P001', name='Cheap', category=self.category,
            unit_price=Decimal('100'),
        )
        Part.objects.create(
            part_number='P002', name='Expensive', category=self.category,
            unit_price=Decimal('10000'),
        )
        results = Part.objects.get_queryset().in_price_range(min_price=500)
        self.assertEqual(results.count(), 1)


class TechnicalSpecificationTest(TestCase):
    """Test TechnicalSpecification model."""

    def setUp(self):
        self.category = Category.objects.create(name='Pumps', code='PMP')
        self.part = Part.objects.create(
            part_number='P001', name='Test Pump', category=self.category,
        )

    def test_create_spec(self):
        spec = TechnicalSpecification.objects.create(
            part=self.part, spec_name='Pressure', spec_value='350 Bar',
        )
        self.assertEqual(str(spec), 'Pressure: 350 Bar')

    def test_unique_spec_per_part(self):
        TechnicalSpecification.objects.create(
            part=self.part, spec_name='Flow', spec_value='100 LPM',
        )
        with self.assertRaises(Exception):
            TechnicalSpecification.objects.create(
                part=self.part, spec_name='Flow', spec_value='200 LPM',
            )


class PriceHistoryTest(TestCase):
    """Test PriceHistory model."""

    def test_create_price_history(self):
        cat = Category.objects.create(name='Pumps', code='PMP')
        part = Part.objects.create(
            part_number='P001', name='Test', category=cat,
            unit_price=Decimal('1500'),
        )
        ph = PriceHistory.objects.create(
            part=part,
            old_price=Decimal('1000'),
            new_price=Decimal('1500'),
            effective_date='2026-01-01',
        )
        self.assertEqual(str(ph), f'{part} - 1000 -> 1500')


class PartServiceTest(TestCase):
    """Test PartService business logic."""

    def setUp(self):
        self.category = Category.objects.create(name='Pumps', code='PMP')
        self.user = User.objects.create_user(
            username='serviceuser', password='testpass123!'
        )

    def test_create_part_via_service(self):
        part = PartService.create_part(
            data={
                'part_number': 'SVC-001',
                'name': 'Service Part',
                'category': self.category,
            },
            specs_formset=None,
            user=self.user,
        )
        self.assertEqual(part.created_by, self.user)
        self.assertEqual(Part.objects.count(), 1)
        # Verify audit log was created
        from apps.core.models import AuditLog
        self.assertTrue(
            AuditLog.objects.filter(table_name='Part', action='INSERT').exists()
        )

    def test_delete_part_via_service(self):
        part = Part.objects.create(
            part_number='DEL-001', name='To Delete', category=self.category,
        )
        name = PartService.delete_part(part=part, user=self.user)
        # Soft-delete: part still exists but is_active=False
        part.refresh_from_db()
        self.assertFalse(part.is_active)
        self.assertIn('DEL-001', name)


class PartViewTest(TestCase):
    """Test part views."""

    def setUp(self):
        self.client = Client()
        # Create user with permissions
        self.role = Role.objects.create(name='PartManager')
        for action in ['create', 'read', 'update', 'delete']:
            perm = Permission.objects.create(
                name=f'{action} parts',
                codename=f'parts.{action}',
                resource='parts',
                action=action,
            )
            RolePermission.objects.create(role=self.role, permission=perm)
        self.user = User.objects.create_user(
            username='partmgr', password='testpass123!', role=self.role,
        )
        self.category = Category.objects.create(name='Pumps', code='PMP')
        self.client.login(username='partmgr', password='testpass123!')

    def test_part_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('parts:list'))
        self.assertEqual(response.status_code, 302)

    def test_part_list_renders(self):
        response = self.client.get(reverse('parts:list'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'parts/part_list.html')

    def test_part_detail_renders(self):
        part = Part.objects.create(
            part_number='P001', name='Test', category=self.category,
        )
        response = self.client.get(reverse('parts:detail', args=[part.pk]))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_renders(self):
        response = self.client.get(reverse('parts:dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_category_list_renders(self):
        response = self.client.get(reverse('parts:category_list'))
        self.assertEqual(response.status_code, 200)
