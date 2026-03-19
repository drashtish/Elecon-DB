from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.conf import settings

from .models import Supplier
from .forms import SupplierForm
from .services import SupplierService
from apps.core.permissions import permission_required


@login_required
def supplier_list(request):
    queryset = SupplierService.get_suppliers_with_counts()

    query = request.GET.get('q', '')
    if query:
        queryset = SupplierService.search_suppliers(queryset, query)

    sort = request.GET.get('sort', 'name')
    allowed_sorts = ['name', '-name', 'city', '-city', 'part_count', '-part_count']
    if sort in allowed_sorts:
        queryset = queryset.order_by(sort)

    paginator = Paginator(queryset, settings.ITEMS_PER_PAGE)
    page = request.GET.get('page', 1)
    suppliers = paginator.get_page(page)

    context = {'suppliers': suppliers, 'query': query, 'total_count': paginator.count}
    if request.headers.get('HX-Request'):
        return render(request, 'suppliers/supplier_list_partial.html', context)
    return render(request, 'suppliers/supplier_list.html', context)


@login_required
def supplier_detail(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    parts = supplier.parts.select_related('category').all()[:20]
    context = {'supplier': supplier, 'parts': parts}
    return render(request, 'suppliers/supplier_detail.html', context)


@login_required
@permission_required('suppliers', 'create')
def supplier_create(request):
    if request.method == 'POST':
        form = SupplierForm(request.POST)
        if form.is_valid():
            supplier = SupplierService.create_supplier(form=form, user=request.user)
            messages.success(request, f'Supplier "{supplier.name}" created.')
            return redirect('suppliers:detail', pk=supplier.pk)
    else:
        form = SupplierForm()
    return render(request, 'suppliers/supplier_form.html', {'form': form, 'title': 'Add Supplier'})


@login_required
@permission_required('suppliers', 'update')
def supplier_edit(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    if request.method == 'POST':
        form = SupplierForm(request.POST, instance=supplier)
        if form.is_valid():
            supplier = SupplierService.update_supplier(form=form, user=request.user)
            messages.success(request, f'Supplier "{supplier.name}" updated.')
            return redirect('suppliers:detail', pk=supplier.pk)
    else:
        form = SupplierForm(instance=supplier)
    return render(request, 'suppliers/supplier_form.html', {'form': form, 'title': 'Edit Supplier', 'supplier': supplier})


@login_required
@permission_required('suppliers', 'delete')
def supplier_delete(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    if request.method == 'POST':
        name = SupplierService.delete_supplier(supplier=supplier, user=request.user)
        messages.success(request, f'Supplier "{name}" deleted.')
        return redirect('suppliers:list')
    return render(request, 'suppliers/supplier_confirm_delete.html', {'supplier': supplier})
