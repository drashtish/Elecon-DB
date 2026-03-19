"""
Management command to import hydraulic parts data from Excel file.
Maps each sheet to a Category and imports parts with technical specs.
"""
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_date

from apps.parts.models import Category, Part, TechnicalSpecification
from apps.suppliers.models import Supplier
from apps.machines.models import Machine, PartMachineAssociation


# Common columns that map directly to Part model fields (not technical specs)
COMMON_COLUMNS = {
    'Sr. No.', 'Eimco Part No.', 'Machine', 'Supplier Code', 'Supplier Name',
    'Make', 'Model Code', 'Application', 'Unit Price', 'Currency', 'Number',
    'Order Date', 'Part Number', 'Description', 'Item', 'Item Description',
    'Remarks', 'Column1', 'Column2', 'Supplier', 'Supplier Site',
    'Type', 'Type of Motor', 'Type of Pump', 'Type of Cylinder',
}

# Sheet name -> Category mapping (sheet name to category lookup)
SHEET_CATEGORY_MAP = {
    'Joystick': 'Joystick',
    'Accumulator Charge Valve': 'Control Valves',
    'Brake Valve': 'Control Valves',
    'Motors': 'Motors',
    'Pumps': 'Pumps',
    'Air cooler': 'Air Cooler',
    'Filters': 'Filters',
    'Valve Block': 'Valves',
    'Accumulator': 'Accumulator',
    'Rotary Actuator': 'Valves',
    'Hydraulic Cylinders': 'Hydraulic Cylinders',
    'Orifice': 'Fittings',
    'Valve': 'Valves',
    'Control Valves': 'Control Valves',
    'Steering Control': 'Controller',
    'Drifter': 'Drifter',
    'Flow Divider': 'Flow Divider',
    'Controller': 'Controller',
    'Water': 'Water',
    'Hand Pump': 'Hand Pump',
    'PNEUMATIC': 'Pneumatic',
    'Gauges': 'Gauges',
    'Gauge Adaptor': 'Gauge Adaptor',
}

# Sheets to skip (non-standard structure, reference tables)
SKIP_SHEETS = {'Fittings', 'Suction Flanges', 'Suppliers'}


def clean_val(val):
    """Clean a value: convert NaN/None to empty string."""
    if pd.isna(val):
        return ''
    return str(val).strip()


def parse_price(val):
    """Parse a price value into Decimal."""
    s = clean_val(val)
    if not s:
        return None
    # Remove commas, currency symbols, spaces
    s = re.sub(r'[₹$€,\s]', '', s)
    try:
        d = Decimal(s)
        return d if d > 0 else None
    except (InvalidOperation, ValueError):
        return None


def parse_order_date(val):
    """Parse order date from various formats."""
    s = clean_val(val)
    if not s:
        return None
    try:
        # Try pandas timestamp first
        ts = pd.Timestamp(val)
        if pd.isna(ts):
            return None
        return ts.date()
    except Exception:
        pass
    # Try YYYY-MM-DD
    d = parse_date(s[:10])
    return d


class Command(BaseCommand):
    help = 'Import parts data from Hydraulic Data Bank Excel file'

    def add_arguments(self, parser):
        parser.add_argument(
            'excel_file', nargs='?', default='Hydraulic Data Bank.xlsx',
            help='Path to the Excel file (default: Hydraulic Data Bank.xlsx)'
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Preview import without saving to database'
        )
        parser.add_argument(
            '--sheet', type=str, default=None,
            help='Import only a specific sheet'
        )

    @transaction.atomic
    def handle(self, *args, **options):
        excel_path = Path(options['excel_file'])
        if not excel_path.exists():
            raise CommandError(f'Excel file not found: {excel_path}')

        dry_run = options['dry_run']
        single_sheet = options.get('sheet')

        self.stdout.write(f"Reading {excel_path}...")
        xl = pd.ExcelFile(excel_path)

        # Counters
        total_parts = 0
        total_specs = 0
        total_suppliers = 0
        total_machines = 0
        errors = []

        for sheet_name in xl.sheet_names:
            if sheet_name in SKIP_SHEETS:
                self.stdout.write(f"  ⊘ Skipping '{sheet_name}' (non-standard structure)")
                continue

            if single_sheet and sheet_name != single_sheet:
                continue

            if sheet_name not in SHEET_CATEGORY_MAP:
                self.stdout.write(self.style.WARNING(
                    f"  ⚠ No category mapping for '{sheet_name}', skipping"
                ))
                continue

            category_name = SHEET_CATEGORY_MAP[sheet_name]
            try:
                category = Category.objects.get(name=category_name)
            except Category.DoesNotExist:
                # Create with a code derived from name
                code = category_name[:3].upper()
                category, _ = Category.objects.get_or_create(
                    name=category_name,
                    defaults={'code': code}
                )

            # Parse sheet — handle "Air cooler" which has header in row 1
            if sheet_name == 'Air cooler':
                df = xl.parse(sheet_name, header=1)
            else:
                df = xl.parse(sheet_name)

            # Clean column names (strip whitespace and newlines)
            df.columns = [str(c).replace('\n', ' ').strip() for c in df.columns]

            # Skip sheets with all "Unnamed" columns (except special-handled ones)
            named_cols = [c for c in df.columns if not c.startswith('Unnamed')]
            if len(named_cols) < 2 and sheet_name not in ('Gauge Adaptor',):
                self.stdout.write(f"  ⊘ Skipping '{sheet_name}' (too few named columns)")
                continue

            # Special handling for Gauge Adaptor sheet
            if sheet_name == 'Gauge Adaptor':
                for idx, row in df.iterrows():
                    try:
                        eimco_pn = clean_val(row.get('Unnamed: 0', ''))
                        if not eimco_pn:
                            continue
                        female = clean_val(row.get('Female', ''))
                        male = clean_val(row.get('Male', ''))
                        # Skip rows with unresolved Excel formula errors
                        if '#ERROR!' in female or '#ERROR!' in male:
                            self.stdout.write(self.style.WARNING(
                                f"  ⚠ Skipping row {idx} in '{sheet_name}' (unresolved VLOOKUP formula)"
                            ))
                            continue
                        name = f"Gauge Adaptor {female} to {male}".strip()
                        if not dry_run:
                            part, created = Part.objects.update_or_create(
                                eimco_part_number=eimco_pn,
                                category=category,
                                defaults={
                                    'part_number': eimco_pn,
                                    'name': name[:300],
                                    'application': f"Female: {female}, Male: {male}",
                                }
                            )
                            if female:
                                TechnicalSpecification.objects.update_or_create(
                                    part=part, spec_name='Female Thread',
                                    defaults={'spec_value': female[:255]}
                                )
                                sheet_specs += 1
                            if male:
                                TechnicalSpecification.objects.update_or_create(
                                    part=part, spec_name='Male Thread',
                                    defaults={'spec_value': male[:255]}
                                )
                                sheet_specs += 1
                        sheet_parts += 1
                    except Exception as e:
                        errors.append(f"  Row {idx} in '{sheet_name}': {e}")
                total_parts += sheet_parts
                total_specs += sheet_specs
                status = "DRY RUN" if dry_run else "imported"
                self.stdout.write(self.style.SUCCESS(
                    f"  ✓ {sheet_name}: {sheet_parts} parts, {sheet_specs} specs ({status})"
                ))
                continue

            sheet_parts = 0
            sheet_specs = 0

            for idx, row in df.iterrows():
                try:
                    # Get Eimco Part Number (primary identifier)
                    eimco_pn = clean_val(row.get('Eimco Part No.', row.get('Item', '')))
                    if not eimco_pn:
                        continue  # Skip rows without part number

                    # Skip rows with unresolved Excel formula errors
                    row_values = ' '.join(str(v) for v in row.values if v is not None)
                    if '#ERROR!' in row_values:
                        self.stdout.write(self.style.WARNING(
                            f"  ⚠ Skipping row {idx} in '{sheet_name}' (unresolved formula)"
                        ))
                        continue

                    # Get or create Supplier
                    supplier_name = clean_val(
                        row.get('Supplier Name', row.get('Supplier', ''))
                    )
                    supplier = None
                    if supplier_name:
                        supplier_code = clean_val(row.get('Supplier Code', ''))[:50] or supplier_name[:10].upper().replace(' ', '')
                        # First try to find by name
                        try:
                            supplier = Supplier.objects.get(name=supplier_name)
                        except Supplier.DoesNotExist:
                            # Try to create; handle code conflicts with savepoint
                            try:
                                with transaction.atomic():
                                    supplier = Supplier.objects.create(
                                        name=supplier_name,
                                        code=supplier_code,
                                        city=clean_val(row.get('Supplier Site', '')),
                                    )
                                    total_suppliers += 1
                            except Exception:
                                # Code conflict — try to find by code, or create with unique code
                                try:
                                    supplier = Supplier.objects.get(code=supplier_code)
                                except Supplier.DoesNotExist:
                                    import uuid
                                    supplier = Supplier.objects.create(
                                        name=supplier_name,
                                        code=f"{supplier_code[:40]}_{uuid.uuid4().hex[:8]}",
                                        city=clean_val(row.get('Supplier Site', '')),
                                    )
                                    total_suppliers += 1

                    # Determine part name
                    application = clean_val(row.get('Application', ''))
                    description = clean_val(row.get('Description', ''))
                    item_desc = clean_val(row.get('Item Description', ''))
                    part_type = clean_val(
                        row.get('Type', row.get('Type of Motor',
                            row.get('Type of Pump',
                                row.get('Type of Cylinder', ''))))
                    )
                    name = (
                        item_desc or application or description
                        or part_type or f"{sheet_name} - {eimco_pn}"
                    )

                    # Price
                    unit_price = parse_price(row.get('Unit Price'))
                    currency = clean_val(row.get('Currency', '')) or 'INR'

                    # Order info
                    order_date = parse_order_date(row.get('Order Date'))
                    order_number = clean_val(row.get('Number', ''))

                    if dry_run:
                        self.stdout.write(
                            f"    [DRY] {eimco_pn} | {name[:50]} | "
                            f"{supplier_name[:30]} | {unit_price} {currency}"
                        )
                        sheet_parts += 1
                        continue

                    # Create or update Part
                    part, created = Part.objects.update_or_create(
                        eimco_part_number=eimco_pn,
                        category=category,
                        defaults={
                            'part_number': clean_val(row.get('Part Number', '')) or eimco_pn,
                            'name': name[:300],
                            'description': description[:1000] if description else '',
                            'supplier': supplier,
                            'make': clean_val(row.get('Make', ''))[:200],
                            'model_code': clean_val(row.get('Model Code', ''))[:300],
                            'application': application[:300],
                            'unit_price': unit_price,
                            'currency': currency[:3],
                            'last_order_date': order_date,
                            'last_order_number': str(order_number)[:100],
                        }
                    )
                    sheet_parts += 1

                    # Handle Machine association
                    machine_val = clean_val(row.get('Machine', ''))
                    if machine_val:
                        # Machine values can be like "912", "611-ISL, W/o CR", "AL520"
                        machine_code = machine_val.split(',')[0].strip()[:50]
                        machine, _ = Machine.objects.get_or_create(
                            code=machine_code,
                            defaults={'name': machine_code}
                        )
                        PartMachineAssociation.objects.get_or_create(
                            part=part, machine=machine
                        )
                        total_machines += 1

                    # Technical specs — any column not in COMMON_COLUMNS
                    for col in df.columns:
                        if col in COMMON_COLUMNS or col.startswith('Unnamed'):
                            continue
                        spec_val = clean_val(row.get(col))
                        if not spec_val:
                            continue

                        spec_name = col.replace('  ', ' ')

                        # Try to extract numeric value
                        numeric_val = None
                        try:
                            # Extract first number from string
                            nums = re.findall(r'[-+]?\d*\.?\d+', spec_val)
                            if nums:
                                numeric_val = Decimal(nums[0])
                        except (InvalidOperation, ValueError):
                            pass

                        TechnicalSpecification.objects.update_or_create(
                            part=part,
                            spec_name=spec_name,
                            defaults={
                                'spec_value': spec_val[:255],
                                'numeric_value': numeric_val,
                            }
                        )
                        sheet_specs += 1

                except Exception as e:
                    errors.append(f"  Row {idx} in '{sheet_name}': {e}")

            total_parts += sheet_parts
            total_specs += sheet_specs
            status = "DRY RUN" if dry_run else "imported"
            self.stdout.write(self.style.SUCCESS(
                f"  ✓ {sheet_name}: {sheet_parts} parts, {sheet_specs} specs ({status})"
            ))

        # Summary
        self.stdout.write('\n' + '='*60)
        self.stdout.write(self.style.SUCCESS(
            f"Import {'preview' if dry_run else 'complete'}!\n"
            f"  Parts: {total_parts}\n"
            f"  Technical Specs: {total_specs}\n"
            f"  New Suppliers: {total_suppliers}\n"
            f"  Machine Associations: {total_machines}"
        ))
        if errors:
            self.stdout.write(self.style.WARNING(f"\n{len(errors)} errors:"))
            for e in errors[:20]:
                self.stdout.write(self.style.WARNING(e))
            if len(errors) > 20:
                self.stdout.write(self.style.WARNING(f"  ... and {len(errors)-20} more"))
