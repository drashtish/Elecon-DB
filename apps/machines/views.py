from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.conf import settings

from .models import Machine
from .forms import MachineForm
from .services import MachineService
from apps.core.permissions import permission_required


@login_required
def machine_list(request):
    queryset = MachineService.get_machines_with_counts()

    query = request.GET.get('q', '')
    if query:
        queryset = MachineService.search_machines(queryset, query)

    paginator = Paginator(queryset, settings.ITEMS_PER_PAGE)
    page = request.GET.get('page', 1)
    machines = paginator.get_page(page)

    context = {'machines': machines, 'query': query, 'total_count': paginator.count}
    if request.headers.get('HX-Request'):
        return render(request, 'machines/machine_list_partial.html', context)
    return render(request, 'machines/machine_list.html', context)


@login_required
def machine_detail(request, pk):
    machine = get_object_or_404(Machine, pk=pk)
    parts = machine.part_associations.select_related('part', 'part__category').all()
    context = {'machine': machine, 'part_associations': parts}
    return render(request, 'machines/machine_detail.html', context)


@login_required
@permission_required('machines', 'create')
def machine_create(request):
    if request.method == 'POST':
        form = MachineForm(request.POST)
        if form.is_valid():
            machine = MachineService.create_machine(form=form, user=request.user)
            messages.success(request, f'Machine "{machine.name}" created.')
            return redirect('machines:detail', pk=machine.pk)
    else:
        form = MachineForm()
    return render(request, 'machines/machine_form.html', {'form': form, 'title': 'Add Machine'})


@login_required
@permission_required('machines', 'update')
def machine_edit(request, pk):
    machine = get_object_or_404(Machine, pk=pk)
    if request.method == 'POST':
        form = MachineForm(request.POST, instance=machine)
        if form.is_valid():
            machine = MachineService.update_machine(form=form, user=request.user)
            messages.success(request, f'Machine "{machine.name}" updated.')
            return redirect('machines:detail', pk=machine.pk)
    else:
        form = MachineForm(instance=machine)
    return render(request, 'machines/machine_form.html', {'form': form, 'title': 'Edit Machine', 'machine': machine})


@login_required
@permission_required('machines', 'delete')
def machine_delete(request, pk):
    machine = get_object_or_404(Machine, pk=pk)
    if request.method == 'POST':
        name = MachineService.delete_machine(machine=machine, user=request.user)
        messages.success(request, f'Machine "{name}" deleted.')
        return redirect('machines:list')
    return render(request, 'machines/machine_confirm_delete.html', {'machine': machine})
