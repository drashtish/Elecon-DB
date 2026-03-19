from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum, Avg
from django.http import HttpResponse
from django.utils.html import escape as html_escape
import csv
import io

from apps.parts.models import Part, Category
from apps.suppliers.models import Supplier
from apps.machines.models import Machine
from apps.core.permissions import permission_required


def _sanitize_csv_value(value):
    """Prevent CSV formula injection by prefixing dangerous leading characters."""
    if value is None:
        return ''
    s = str(value)
    if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
        return f"'{s}"
    return s


def _sanitize_xlsx_value(value):
    """Sanitize value for Excel export — prevent formula injection."""
    if value is None:
        return ''
    s = str(value)
    if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
        return f"'{s}"
    return s


@login_required
def report_dashboard(request):
    """Reports overview page."""
    context = {
        'category_stats': Category.objects.filter(is_active=True).annotate(
            part_count=Count('parts'),
            total_value=Sum('parts__unit_price'),
            avg_price=Avg('parts__unit_price'),
        ).order_by('-part_count'),
        'supplier_stats': Supplier.objects.filter(is_active=True).annotate(
            part_count=Count('parts'),
            total_value=Sum('parts__unit_price'),
        ).order_by('-part_count')[:15],
        'total_parts': Part.objects.filter(is_active=True).count(),
        'total_suppliers': Supplier.objects.filter(is_active=True).count(),
        'total_categories': Category.objects.filter(is_active=True).count(),
        'total_machines': Machine.objects.filter(is_active=True).count(),
    }
    return render(request, 'reports/dashboard.html', context)


@login_required
@permission_required('parts', 'read')
def export_parts_csv(request):
    """Export all parts to CSV with formula injection protection."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="parts_export.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Eimco Part No', 'Part Number', 'Name', 'Category', 'Supplier',
        'Make', 'Model Code', 'Application', 'Unit Price', 'Currency',
        'Active', 'Last Order Date'
    ])

    parts = Part.objects.select_related('category', 'supplier').all()
    for part in parts:
        writer.writerow([
            _sanitize_csv_value(part.eimco_part_number),
            _sanitize_csv_value(part.part_number),
            _sanitize_csv_value(part.name),
            _sanitize_csv_value(part.category.name if part.category else ''),
            _sanitize_csv_value(part.supplier.name if part.supplier else ''),
            _sanitize_csv_value(part.make),
            _sanitize_csv_value(part.model_code),
            _sanitize_csv_value(part.application),
            part.unit_price,
            part.currency,
            'Yes' if part.is_active else 'No',
            part.last_order_date or '',
        ])

    return response


@login_required
@permission_required('parts', 'read')
def export_parts_pdf(request):
    """Export all parts to PDF with proper HTML escaping."""
    try:
        from xhtml2pdf import pisa
    except ImportError:
        from django.contrib import messages
        messages.error(request, 'PDF export requires xhtml2pdf. Install it with: pip install xhtml2pdf')
        from django.shortcuts import redirect
        return redirect('reports:dashboard')

    parts = Part.objects.select_related('category', 'supplier').all()

    html_content = """
    <html>
    <head>
        <style>
            body {{ font-family: Helvetica, Arial, sans-serif; font-size: 10px; color: #1e293b; }}
            h1 {{ color: #E8611A; font-size: 18px; border-bottom: 2px solid #E8611A; padding-bottom: 8px; }}
            .meta {{ color: #64748b; font-size: 9px; margin-bottom: 15px; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
            th {{ background-color: #f8f9fa; color: #64748b; font-weight: bold; font-size: 8px;
                 text-transform: uppercase; letter-spacing: 0.5px; padding: 6px 4px;
                 border-bottom: 2px solid #e2e5ea; text-align: left; }}
            td {{ padding: 5px 4px; border-bottom: 1px solid #f0f1f3; font-size: 9px; }}
            tr:nth-child(even) {{ background-color: #fafbfc; }}
            .active {{ color: #16a34a; font-weight: bold; }}
            .inactive {{ color: #dc2626; font-weight: bold; }}
        </style>
    </head>
    <body>
        <h1>Elecon HDB — Parts Export</h1>
        <p class="meta">Generated on {date} | Total: {count} parts</p>
        <table>
            <thead>
                <tr>
                    <th>Eimco Part No</th><th>Part Number</th><th>Name</th>
                    <th>Category</th><th>Supplier</th><th>Price</th>
                    <th>Currency</th><th>Status</th>
                </tr>
            </thead>
            <tbody>
    """.format(
        date=__import__('datetime').datetime.now().strftime('%d %b %Y, %H:%M'),
        count=parts.count()
    )

    for part in parts:
        status_class = 'active' if part.is_active else 'inactive'
        status_text = 'Active' if part.is_active else 'Inactive'
        html_content += """
            <tr>
                <td>{eimco}</td>
                <td>{part_num}</td>
                <td>{name}</td>
                <td>{category}</td>
                <td>{supplier}</td>
                <td>{price}</td>
                <td>{currency}</td>
                <td class="{status_class}">{status_text}</td>
            </tr>
        """.format(
            eimco=html_escape(part.eimco_part_number or '—'),
            part_num=html_escape(part.part_number or '—'),
            name=html_escape(part.name),
            category=html_escape(part.category.name if part.category else '—'),
            supplier=html_escape(part.supplier.name if part.supplier else '—'),
            price=html_escape(str(part.unit_price or '—')),
            currency=html_escape(part.currency),
            status_class=status_class,
            status_text=status_text,
        )

    html_content += """
            </tbody>
        </table>
    </body>
    </html>
    """

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="parts_export.pdf"'

    pisa_status = pisa.CreatePDF(io.StringIO(html_content), dest=response)
    if pisa_status.err:
        return HttpResponse('Error generating PDF', status=500)
    return response


@login_required
@permission_required('parts', 'read')
def export_parts_xlsx(request):
    """Export all parts to native Excel (.xlsx) format."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    import datetime

    wb = Workbook()
    ws = wb.active
    ws.title = 'Parts Export'

    # Header styling
    header_font = Font(bold=True, color='FFFFFF', size=10)
    header_fill = PatternFill(start_color='E8611A', end_color='E8611A', fill_type='solid')
    header_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    thin_border = Border(
        bottom=Side(style='thin', color='DEE2E6'),
    )

    headers = [
        'Eimco Part No', 'Part Number', 'Name', 'Category', 'Supplier',
        'Make', 'Model Code', 'Application', 'Unit Price', 'Currency',
        'Active', 'Last Order Date',
    ]
    col_widths = [18, 15, 35, 18, 25, 15, 12, 25, 14, 10, 8, 14]

    for col_idx, (header, width) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    # Data rows
    parts = Part.objects.select_related('category', 'supplier').all()
    for row_idx, part in enumerate(parts, 2):
        ws.cell(row=row_idx, column=1, value=_sanitize_xlsx_value(part.eimco_part_number))
        ws.cell(row=row_idx, column=2, value=_sanitize_xlsx_value(part.part_number))
        ws.cell(row=row_idx, column=3, value=_sanitize_xlsx_value(part.name))
        ws.cell(row=row_idx, column=4, value=_sanitize_xlsx_value(part.category.name if part.category else ''))
        ws.cell(row=row_idx, column=5, value=_sanitize_xlsx_value(part.supplier.name if part.supplier else ''))
        ws.cell(row=row_idx, column=6, value=_sanitize_xlsx_value(part.make))
        ws.cell(row=row_idx, column=7, value=_sanitize_xlsx_value(part.model_code))
        ws.cell(row=row_idx, column=8, value=_sanitize_xlsx_value(part.application))
        ws.cell(row=row_idx, column=9, value=float(part.unit_price) if part.unit_price else None)
        ws.cell(row=row_idx, column=10, value=part.currency)
        ws.cell(row=row_idx, column=11, value='Yes' if part.is_active else 'No')
        ws.cell(row=row_idx, column=12, value=str(part.last_order_date) if part.last_order_date else '')

        # Alternate row shading
        if row_idx % 2 == 0:
            for col_idx in range(1, len(headers) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = PatternFill(
                    start_color='F8F9FA', end_color='F8F9FA', fill_type='solid'
                )

    # Freeze header row and add auto-filter
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = f'A1:{get_column_letter(len(headers))}{ws.max_row}'

    # Write to response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="parts_export_{datetime.date.today()}.xlsx"'
    wb.save(response)
    return response
