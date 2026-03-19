"""
Management command to seed initial data:
- Roles and permissions for RBAC
- Part categories from Excel sheet names
- Common units of measurement
"""
from django.core.management.base import BaseCommand
from apps.accounts.models import Role, Permission, RolePermission
from apps.parts.models import Category, Unit


CATEGORIES = [
    ('PMP', 'Pumps'),
    ('MTR', 'Motors'),
    ('VLV', 'Valves'),
    ('CYL', 'Hydraulic Cylinders'),
    ('CVL', 'Control Valves'),
    ('FLT', 'Filters'),
    ('JOY', 'Joystick'),
    ('DRF', 'Drifter'),
    ('FDV', 'Flow Divider'),
    ('CTR', 'Controller'),
    ('FIT', 'Fittings'),
    ('WTR', 'Water'),
    ('HDP', 'Hand Pump'),
    ('PNE', 'Pneumatic'),
    ('SUC', 'Suction Flanges'),
    ('GAD', 'Gauge Adaptor'),
    ('GAU', 'Gauges'),
    ('ACL', 'Air Cooler'),
    ('PFH', 'PFH'),
    ('CLR', 'Cooler'),
    ('ACC', 'Accumulator'),
    ('HSE', 'Hose'),
]

UNITS = [
    ('Bar', 'bar', 'pressure'),
    ('PSI', 'psi', 'pressure'),
    ('MPa', 'MPa', 'pressure'),
    ('Litres per minute', 'LPM', 'flow'),
    ('Gallons per minute', 'GPM', 'flow'),
    ('CC per revolution', 'cc/rev', 'displacement'),
    ('ml per revolution', 'ml/r', 'displacement'),
    ('Millimetre', 'mm', 'length'),
    ('Inch', 'in', 'length'),
    ('Kilowatt', 'kW', 'power'),
    ('Horsepower', 'HP', 'power'),
    ('RPM', 'rpm', 'speed'),
    ('Newton-metre', 'Nm', 'torque'),
    ('Kilogram', 'kg', 'weight'),
    ('Degree Celsius', '°C', 'temperature'),
    ('Litre', 'L', 'volume'),
]

ROLES = [
    ('Administrator', 'Full system access'),
    ('Manager', 'Can view, create, edit all data'),
    ('Engineer', 'Can view and edit parts/specs'),
    ('Viewer', 'Read-only access'),
]

RESOURCES = ['parts', 'suppliers', 'machines', 'categories', 'reports', 'users']
ACTIONS = ['create', 'read', 'update', 'delete']

ROLE_PERMISSIONS = {
    'Administrator': [(r, a) for r in RESOURCES for a in ACTIONS],
    'Manager': [(r, a) for r in RESOURCES for a in ACTIONS if not (r == 'users' and a in ('create', 'delete'))],
    'Engineer': [(r, a) for r in ['parts', 'suppliers', 'machines', 'categories'] for a in ['read', 'create', 'update']]
               + [('reports', 'read')],
    'Viewer': [(r, 'read') for r in RESOURCES],
}


class Command(BaseCommand):
    help = 'Seed initial categories, units, roles, and permissions'

    def handle(self, *args, **options):
        # Categories
        for code, name in CATEGORIES:
            obj, created = Category.objects.get_or_create(code=code, defaults={'name': name})
            self.stdout.write(f"  {'Created' if created else 'Exists'}: Category {name}")

        # Units
        for name, symbol, category in UNITS:
            obj, created = Unit.objects.get_or_create(name=name, defaults={'symbol': symbol, 'category': category})
            self.stdout.write(f"  {'Created' if created else 'Exists'}: Unit {name}")

        # Permissions
        for resource in RESOURCES:
            for action in ACTIONS:
                codename = f'{resource}.{action}'
                Permission.objects.get_or_create(
                    codename=codename,
                    defaults={'name': f'Can {action} {resource}', 'resource': resource, 'action': action}
                )

        # Roles
        for role_name, desc in ROLES:
            role, _ = Role.objects.get_or_create(name=role_name, defaults={'description': desc})
            for resource, action in ROLE_PERMISSIONS.get(role_name, []):
                codename = f'{resource}.{action}'
                try:
                    perm = Permission.objects.get(codename=codename)
                    RolePermission.objects.get_or_create(role=role, permission=perm)
                except Permission.DoesNotExist:
                    pass
            self.stdout.write(f"  Role '{role_name}' configured with permissions")

        self.stdout.write(self.style.SUCCESS(
            f"\nDone! Created {Category.objects.count()} categories, "
            f"{Unit.objects.count()} units, {Role.objects.count()} roles, "
            f"{Permission.objects.count()} permissions."
        ))
