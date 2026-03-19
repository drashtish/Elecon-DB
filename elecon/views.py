"""
Custom error handler views and global search for Elecon HDB.
"""
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Value, CharField


@login_required
def global_search(request):
    """Unified search across parts, suppliers, and machines."""
    query = request.GET.get('q', '').strip()
    results = {'parts': [], 'suppliers': [], 'machines': [], 'query': query, 'total': 0}

    if query and len(query) >= 2:
        from apps.parts.models import Part
        from apps.suppliers.models import Supplier
        from apps.machines.models import Machine

        results['parts'] = Part.objects.select_related('category', 'supplier').filter(
            Q(eimco_part_number__icontains=query) |
            Q(part_number__icontains=query) |
            Q(name__icontains=query) |
            Q(make__icontains=query) |
            Q(model_code__icontains=query) |
            Q(description__icontains=query) |
            Q(application__icontains=query)
        )[:20]

        results['suppliers'] = Supplier.objects.filter(
            Q(name__icontains=query) |
            Q(code__icontains=query) |
            Q(city__icontains=query) |
            Q(contact_person__icontains=query)
        )[:10]

        results['machines'] = Machine.objects.filter(
            Q(name__icontains=query) |
            Q(code__icontains=query) |
            Q(machine_type__icontains=query) |
            Q(manufacturer__icontains=query)
        )[:10]

        results['total'] = len(results['parts']) + len(results['suppliers']) + len(results['machines'])

    return render(request, 'search_results.html', results)


def bad_request(request, exception=None):
    return render(request, 'errors/400.html', status=400)


def permission_denied(request, exception=None):
    return render(request, 'errors/403.html', status=403)


def page_not_found(request, exception=None):
    return render(request, 'errors/404.html', status=404)


def server_error(request):
    return render(request, 'errors/500.html', status=500)
