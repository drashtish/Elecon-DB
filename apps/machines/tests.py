"""
Tests for machines app — models, services, views.
"""
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from .models import Machine, PartMachineAssociation
from .services import MachineService
from apps.parts.models import Part, Category
from apps.accounts.models import Role, Permission, RolePermission

User = get_user_model()


class MachineModelTest(TestCase):
    """Test Machine model."""

    def test_create_machine(self):
        machine = Machine.objects.create(
            name='SDL Underground Loader', code='SDL-01',
            machine_type='Loader', manufacturer='Eimco Elecon',
        )
        self.assertEqual(str(machine), 'SDL Underground Loader (SDL-01)')
        self.assertTrue(machine.is_active)

    def test_str_without_code(self):
        machine = Machine.objects.create(name='Test Machine')
        self.assertEqual(str(machine), 'Test Machine')


class PartMachineAssociationTest(TestCase):
    """Test part-machine linking."""

    def setUp(self):
        self.category = Category.objects.create(name='Pumps', code='PMP')
        self.part = Part.objects.create(
            part_number='P001', name='Test Pump', category=self.category,
        )
        self.machine = Machine.objects.create(name='Loader', code='LD-01')

    def test_create_association(self):
        assoc = PartMachineAssociation.objects.create(
            part=self.part, machine=self.machine, quantity_installed=2,
        )
        self.assertEqual(str(assoc), f'{self.part} in {self.machine}')


class MachineServiceTest(TestCase):
    """Test MachineService."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='machuser', password='testpass123!'
        )

    def test_get_machines_with_counts(self):
        Machine.objects.create(name='M1', code='M1')
        qs = MachineService.get_machines_with_counts()
        self.assertTrue(hasattr(qs.first(), 'part_count'))


class MachineViewTest(TestCase):
    """Test machine views."""

    def setUp(self):
        self.client = Client()
        self.role = Role.objects.create(name='MachineMgr')
        for action in ['create', 'read', 'update', 'delete']:
            perm = Permission.objects.create(
                name=f'{action} machines',
                codename=f'machines.{action}',
                resource='machines',
                action=action,
            )
            RolePermission.objects.create(role=self.role, permission=perm)
        self.user = User.objects.create_user(
            username='machmgr', password='testpass123!', role=self.role,
        )
        self.client.login(username='machmgr', password='testpass123!')

    def test_machine_list_renders(self):
        response = self.client.get(reverse('machines:list'))
        self.assertEqual(response.status_code, 200)

    def test_machine_detail_renders(self):
        machine = Machine.objects.create(name='Test', code='TST')
        response = self.client.get(reverse('machines:detail', args=[machine.pk]))
        self.assertEqual(response.status_code, 200)
