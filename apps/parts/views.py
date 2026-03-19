from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.conf import settings
from django.views.decorators.http import require_POST

from .models import Part, Category, TechnicalSpecification
from .forms import PartForm, PartFilterForm, TechnicalSpecificationFormSet, CategoryForm
from .services import PartService, CategoryService
from apps.suppliers.models import Supplier
from apps.machines.models import Machine
from apps.core.permissions import permission_required


@login_required
def dashboard(request):
    """Main dashboard view."""
    context = {
        'total_parts': Part.objects.filter(is_active=True).count(),
        'total_suppliers': Supplier.objects.filter(is_active=True).count(),
        'total_categories': Category.objects.filter(is_active=True).count(),
        'total_machines': Machine.objects.filter(is_active=True).count(),
        'recent_parts': Part.objects.select_related('category', 'supplier').order_by('-created_at')[:10],
        'category_stats': Category.objects.filter(is_active=True).annotate(
            part_count=Count('parts')
        ).order_by('-part_count')[:10],
    }
    return render(request, 'dashboard.html', context)


@login_required
def part_list(request):
    """List parts with search and filters."""
    form = PartFilterForm(request.GET)
    queryset = Part.objects.with_relations().all()

    if form.is_valid():
        query = form.cleaned_data.get('query')
        if query:
            queryset = queryset.filter(
                Q(eimco_part_number__icontains=query) |
                Q(part_number__icontains=query) |
                Q(name__icontains=query) |
                Q(model_code__icontains=query) |
                Q(make__icontains=query) |
                Q(description__icontains=query)
            )

        category = form.cleaned_data.get('category')
        if category:
            queryset = queryset.filter(category=category)

        supplier = form.cleaned_data.get('supplier')
        if supplier:
            queryset = queryset.filter(supplier__name__icontains=supplier)

        make = form.cleaned_data.get('make')
        if make:
            queryset = queryset.filter(make__icontains=make)

        machine = form.cleaned_data.get('machine')
        if machine:
            queryset = queryset.filter(machine_associations__machine=machine).distinct()

        spec_name = form.cleaned_data.get('spec_name')
        spec_value = form.cleaned_data.get('spec_value')
        if spec_name:
            spec_filter = Q(specifications__spec_name__icontains=spec_name)
            if spec_value:
                spec_filter &= Q(specifications__spec_value__icontains=spec_value)
            queryset = queryset.filter(spec_filter).distinct()

        min_price = form.cleaned_data.get('min_price')
        if min_price is not None:
            queryset = queryset.filter(unit_price__gte=min_price)

        max_price = form.cleaned_data.get('max_price')
        if max_price is not None:
            queryset = queryset.filter(unit_price__lte=max_price)

        is_active = form.cleaned_data.get('is_active')
        if is_active == 'true':
            queryset = queryset.filter(is_active=True)
        elif is_active == 'false':
            queryset = queryset.filter(is_active=False)

    # Sorting
    sort = request.GET.get('sort', '-created_at')
    allowed_sorts = ['eimco_part_number', '-eimco_part_number', 'name', '-name',
                     'unit_price', '-unit_price', 'category__name', '-category__name',
                     'created_at', '-created_at']
    if sort in allowed_sorts:
        queryset = queryset.order_by(sort)

    paginator = Paginator(queryset, settings.ITEMS_PER_PAGE)
    page = request.GET.get('page', 1)
    parts = paginator.get_page(page)

    context = {
        'parts': parts,
        'filter_form': form,
        'total_count': paginator.count,
    }

    if request.htmx:
        return render(request, 'parts/part_list_partial.html', context)
    return render(request, 'parts/part_list.html', context)


@login_required
def part_detail(request, pk):
    """View part details with specs."""
    part = get_object_or_404(
        Part.objects.with_relations()
        .prefetch_related('specifications', 'specifications__unit',
                          'alternates__alternate_part', 'price_history',
                          'machine_associations__machine'),
        pk=pk
    )
    context = {'part': part}
    return render(request, 'parts/part_detail.html', context)


@login_required
@permission_required('parts', 'create')
def part_create(request):
    """Create a new part."""
    if request.method == 'POST':
        form = PartForm(request.POST)
        spec_formset = TechnicalSpecificationFormSet(request.POST)
        if form.is_valid() and spec_formset.is_valid():
            part = PartService.create_part(
                data={k: v for k, v in form.cleaned_data.items()},
                specs_formset=spec_formset,
                user=request.user,
            )
            messages.success(request, f'Part "{part}" created successfully.')
            return redirect('parts:detail', pk=part.pk)
    else:
        form = PartForm()
        spec_formset = TechnicalSpecificationFormSet()

    context = {'form': form, 'spec_formset': spec_formset, 'title': 'Add New Part'}
    return render(request, 'parts/part_form.html', context)


@login_required
@permission_required('parts', 'update')
def part_edit(request, pk):
    """Edit an existing part."""
    part = get_object_or_404(Part.objects.with_relations(), pk=pk)
    if request.method == 'POST':
        form = PartForm(request.POST, instance=part)
        spec_formset = TechnicalSpecificationFormSet(request.POST, instance=part)
        if form.is_valid() and spec_formset.is_valid():
            part = PartService.update_part(
                part=part,
                form=form,
                specs_formset=spec_formset,
                user=request.user,
            )
            messages.success(request, f'Part "{part}" updated successfully.')
            return redirect('parts:detail', pk=part.pk)
    else:
        form = PartForm(instance=part)
        spec_formset = TechnicalSpecificationFormSet(instance=part)

    context = {'form': form, 'spec_formset': spec_formset, 'title': 'Edit Part', 'part': part}
    return render(request, 'parts/part_form.html', context)


@login_required
@permission_required('parts', 'delete')
def part_delete(request, pk):
    """Delete a part."""
    part = get_object_or_404(Part, pk=pk)
    if request.method == 'POST':
        name = PartService.delete_part(part=part, user=request.user)
        messages.success(request, f'Part "{name}" deleted.')
        return redirect('parts:list')
    return render(request, 'parts/part_confirm_delete.html', {'part': part})


# Category views
@login_required
def category_list(request):
    categories = Category.objects.annotate(part_count=Count('parts')).order_by('name')
    return render(request, 'parts/category_list.html', {'categories': categories})


@login_required
@permission_required('parts', 'create')
def category_create(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = CategoryService.create_category(form=form, user=request.user)
            messages.success(request, f'Category "{cat.name}" created.')
            return redirect('parts:category_list')
    else:
        form = CategoryForm()
    return render(request, 'parts/category_form.html', {'form': form, 'title': 'Add Category'})


@login_required
@permission_required('parts', 'update')
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            cat = CategoryService.update_category(form=form, user=request.user)
            messages.success(request, f'Category "{cat.name}" updated.')
            return redirect('parts:category_list')
    else:
        form = CategoryForm(instance=category)
    return render(request, 'parts/category_form.html', {'form': form, 'title': 'Edit Category', 'category': category})
