from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from .forms import AuditForm, ContainerForm, AuditOutputForm
from .models import Audit, Container, AuditOutput
from collections import defaultdict
from django.http import HttpResponse, HttpResponseRedirect
from datetime import date
from decimal import Decimal
from django.contrib import messages
from django.db.models import Sum
from django.views.decorators.http import require_POST
from django.conf import settings
import pandas as pd
from io import BytesIO


# ---------------------------------------------------------------------------
# Simple page views
# ---------------------------------------------------------------------------

def base(request):
    """Redirect root URL to home page."""
    return render(request, 'home.html')


def home(request):
    """Landing page listing primary navigation options."""
    return render(request, 'home.html')


def newaudit(request):
    """Create a new audit record and redirect to container entry."""
    if request.method == 'POST':
        form = AuditForm(request.POST)
        if form.is_valid():
            audit = form.save()
            return redirect(reverse('auditinput', args=[audit.uniqueRef]))
    else:
        form = AuditForm(initial={'date': date.today()})

    return render(request, 'newaudit.html', {'form': form})


def editaudits(request):
    """List all audits with edit/delete/export actions."""
    audits = Audit.objects.order_by('-date')
    admin_password_hash = settings.ADMIN_ACTION_HASH

    return render(request, 'editaudits.html', {
        'audits': audits,
        'admin_password_hash': admin_password_hash,
    })


# ---------------------------------------------------------------------------
# Audit input workflow
# ---------------------------------------------------------------------------

def auditinput(request, unique_ref: str):
    """Add a new container (bag/bin) to an existing audit."""
    audit = get_object_or_404(Audit, uniqueRef=unique_ref)

    if request.method == 'POST':
        form = ContainerForm(request.POST, request.FILES, audit=audit)
        if form.is_valid():
            container = form.save()
            return redirect('auditoutput', unique_ref=unique_ref, container_id=container.id)
    else:
        form = ContainerForm(audit=audit)

    return render(request, 'auditinput.html', {'form': form, 'audit': audit})


def auditoutput(request, unique_ref: str, container_id: int):
    """Record material weight breakdown for a single container.

    Automatically adds 44 g to Flexible Plastics (bag tare weight) and
    allocates any unaccounted weight to Other Waste.
    """
    container = get_object_or_404(Container, id=container_id)
    audit = get_object_or_404(Audit, uniqueRef=unique_ref)

    if request.method == 'POST':
        total_weight_added = Decimal(0)

        for output_type, _ in AuditOutput.OUTPUT_CHOICES:
            weight_str = request.POST.get(f'weight_{output_type}', '0')
            weight = Decimal(weight_str) if weight_str else Decimal(0)
            if weight > 0:
                AuditOutput.objects.create(container=container, type=output_type, weight=weight)
                total_weight_added += weight

        container_weight = Decimal(container.weight)

        # Auto-allocate 44 g tare for the plastic bag itself
        flexible_plastics, created = AuditOutput.objects.get_or_create(
            container=container, type='Flexible Plastics',
            defaults={'weight': Decimal(44)}
        )
        if not created:
            flexible_plastics.weight = Decimal(flexible_plastics.weight) + Decimal(44)
            flexible_plastics.save()

        total_weight_added += Decimal(44)

        # Remaining unaccounted weight → Other Waste
        remaining_weight = container_weight - total_weight_added
        if remaining_weight > 0:
            AuditOutput.objects.create(container=container, type='Other Waste', weight=remaining_weight)

        return redirect('auditcheck', unique_ref=unique_ref)

    output_choices = AuditOutput.OUTPUT_CHOICES
    return render(request, 'auditoutput.html', {
        'container': container,
        'audit': audit,
        'output_choices': output_choices,
    })


def auditcheck(request, unique_ref: str):
    """Review all containers in an audit; proceed to summary on POST."""
    audit = get_object_or_404(Audit, uniqueRef=unique_ref)
    containers = Container.objects.filter(audit=audit)

    if request.method == 'POST':
        all_forms_valid = True
        for container in containers:
            form = ContainerForm(request.POST, request.FILES, instance=container, prefix=str(container.id))
            if form.is_valid():
                form.save()
            else:
                all_forms_valid = False

        if all_forms_valid:
            return redirect('auditsummary', unique_ref=unique_ref)

    for container in containers:
        container.outputs = AuditOutput.objects.filter(container=container)
        container.form = ContainerForm(instance=container, prefix=str(container.id))

    return render(request, 'auditcheck.html', {'audit': audit, 'containers': containers})


def edit_outputs(request, container_id: int):
    """Edit the material weight breakdown for an existing container."""
    container = get_object_or_404(Container, id=container_id)
    audit = container.audit

    if request.method == 'POST':
        total_weight_added = Decimal(0)

        container_weight_str = request.POST.get("container_weight", "0")
        container.weight = Decimal(container_weight_str) if container_weight_str else Decimal(0)
        container.save()

        AuditOutput.objects.filter(container=container).delete()

        for output_type, _ in AuditOutput.OUTPUT_CHOICES:
            weight_str = request.POST.get(f'weight_{output_type}', '0')
            weight = Decimal(weight_str) if weight_str else Decimal(0)
            if weight > 0:
                AuditOutput.objects.create(container=container, type=output_type, weight=weight)
                total_weight_added += weight

        remaining_weight = container.weight - total_weight_added
        if remaining_weight > 0:
            other_waste, _ = AuditOutput.objects.get_or_create(container=container, type='Other Waste')
            other_waste.weight = remaining_weight
            other_waste.save()
        else:
            AuditOutput.objects.filter(container=container, type='Other Waste').delete()

        return redirect('auditcheck', unique_ref=audit.uniqueRef)

    existing_outputs = AuditOutput.objects.filter(container=container)
    output_data = {
        output_type: next(
            (output.weight for output in existing_outputs if output.type == output_type),
            ""
        )
        for output_type, _ in AuditOutput.OUTPUT_CHOICES
    }

    output_choices = [
        {"type": output_type, "label": label, "value": output_data.get(output_type, "")}
        for output_type, label in AuditOutput.OUTPUT_CHOICES
    ]

    return render(request, 'edit_outputs.html', {
        'container': container,
        'audit': audit,
        'output_choices': output_choices,
        'container_weight': container.weight,
    })


@require_POST
def edit_audit(request, audit_id: int):
    """Update customer, auditor, and date fields for an existing audit.

    Uses AuditForm for validation so that invalid dates or empty fields
    cannot crash the app or corrupt the model.  On invalid input the
    request is silently redirected back — the modal has HTML5 `required`
    attributes that prevent most bad submissions client-side.
    """
    audit = get_object_or_404(Audit, id=audit_id)
    form = AuditForm(request.POST, instance=audit)
    if form.is_valid():
        form.save()
    # audit.uniqueRef is regenerated by Audit.save() when customer/date change
    return redirect('auditcheck', unique_ref=audit.uniqueRef)


@require_POST
def delete_audit(request, audit_id: int):
    """Permanently delete an audit and all associated containers/outputs."""
    audit = get_object_or_404(Audit, id=audit_id)
    audit.delete()
    return redirect('editaudits')


@require_POST
def delete_container(request, container_id: int):
    """Permanently delete a single container and its outputs from an audit."""
    container = get_object_or_404(Container, id=container_id)
    audit = container.audit
    container.delete()
    return redirect('auditcheck', unique_ref=audit.uniqueRef)


# ---------------------------------------------------------------------------
# Contamination analysis helpers
# ---------------------------------------------------------------------------

def get_contaminated_types(stream: str) -> list[str]:
    """Return the list of material types that are contaminants for a given stream."""
    contaminated: dict[str, list[str]] = {
        'DMR': [
            'Textiles', 'Food or Coffee', 'Coat Hangers', 'Paper Towels',
            'Paper Cups', 'Compostable Packaging', 'Haz Waste', 'Other Waste',
            'Glass', 'Flexible Plastics',
        ],
        'GW': ['Haz Waste', 'Other Waste'],
        'Coffee or Food': [
            'Paper', 'Cardboard', 'Paper Cups', 'Paper Towels', 'Cans',
            'Flexible Plastics', 'Textiles', 'PET', 'Coat Hangers',
            'Beverage Cartons', 'Compostable Packaging', 'Haz Waste',
            'Glass', 'Other Waste',
        ],
        'Cardboard': [
            'Paper', 'Paper Cups', 'Paper Towels', 'Cans', 'Flexible Plastics',
            'Textiles', 'Food or Coffee', 'PET', 'Coat Hangers',
            'Beverage Cartons', 'Compostable Packaging', 'Haz Waste',
            'Glass', 'Other Waste',
        ],
        # Single Stream is handled specially (all-but-max logic)
        'Single Stream': [],
    }
    return contaminated.get(stream, [])


def compute_contamination(container: Container) -> tuple[float, float]:
    """Calculate contaminated weight and contamination percentage for a container.

    Single Stream uses a special rule: all materials except the heaviest are
    treated as contamination (plus Food/Coffee, Haz Waste, and Other Waste).

    Returns:
        (contamination_weight_grams, contamination_percent)
    """
    outputs = AuditOutput.objects.filter(container=container)

    def weight_of(type_name: str) -> float:
        return sum(o.weight or 0 for o in outputs if o.type == type_name)

    stream = container.container_stream
    contamination_weight: float = 0

    if stream == 'DMR':
        contamination_weight = sum(weight_of(t) for t in get_contaminated_types('DMR'))

    elif stream == 'GW':
        contamination_weight = weight_of('Haz Waste') + weight_of('Other Waste')

    elif stream == 'Coffee or Food':
        contamination_weight = sum(weight_of(t) for t in get_contaminated_types('Coffee or Food'))

    elif stream == 'Cardboard':
        contamination_weight = sum(weight_of(t) for t in get_contaminated_types('Cardboard'))

    elif stream == 'Single Stream':
        values = [
            weight_of('Paper'), weight_of('Paper Cups'), weight_of('Paper Towels'),
            weight_of('Cans'), weight_of('Flexible Plastics'), weight_of('Coat Hangers'),
            weight_of('Beverage Cartons'), weight_of('Compostable Packaging'),
            weight_of('PET'), weight_of('Textiles'), weight_of('Glass'),
        ]
        recyclable_values = list(values)
        max_value = max(recyclable_values)
        recyclable_values.remove(max_value)
        contamination_weight = (
            sum(recyclable_values)
            + weight_of('Food or Coffee')
            + weight_of('Haz Waste')
            + weight_of('Other Waste')
        )

    total_weight = container.weight
    contamination_percent = (contamination_weight / total_weight) * 100 if total_weight else 0
    return contamination_weight, contamination_percent


def classify_outputs(outputs, stream_type: str) -> tuple[list, list]:
    """Split a container's outputs into correct and contaminated lists.

    For Single Stream the dominant material (by weight) is treated as correct;
    everything else is contaminated.

    Returns:
        (correct_outputs, contaminated_outputs)  — each item is a dict with
        keys 'type' and 'weight'.
    """
    contaminated_types = get_contaminated_types(stream_type)
    correct_output: list[dict] = []
    contaminated_output: list[dict] = []

    if stream_type == 'Single Stream':
        values = {o.type: o.weight for o in outputs}
        max_value = max(values.values(), default=0)
        max_type = next((k for k, v in values.items() if v == max_value), None)

        for output in outputs:
            data = {'type': output.type, 'weight': output.weight}
            if output.type == max_type:
                correct_output.append(data)
            else:
                contaminated_output.append(data)
    else:
        for output in outputs:
            data = {'type': output.type, 'weight': output.weight}
            if output.type in contaminated_types:
                contaminated_output.append(data)
            else:
                correct_output.append(data)

    return correct_output, contaminated_output


def compute_audit_context(audit: Audit) -> dict:
    """Build the full analytics context dict used by the summary report.

    Calculates per-container contamination, cumulative weights, GW recycling
    potential, and DMR contamination breakdown across all containers in the audit.
    """
    containers = Container.objects.filter(audit=audit)
    containers_outputs: list[dict] = []
    container_counts: dict[str, int] = {}
    stream_counts: dict[str, int] = {}
    cumulative_total_weight: float = 0
    cumulative_total_weight_exgw: float = 0
    cumulative_contaminated_weight: float = 0
    cumulative_total_gw_weight: float = 0
    gw_correct_output_weight: float = 0
    output_summary: dict[str, float] = {}
    output_types = [choice[0] for choice in AuditOutput.OUTPUT_CHOICES]
    output_totals: dict[str, float] = {output_type: 0.0 for output_type in output_types}
    dmr_total_weight: float = 0
    dmr_correct_weight: float = 0
    dmr_contamination_summary: dict[str, float] = {}

    for container in containers:
        outputs = AuditOutput.objects.filter(container=container)
        container_stream = container.container_stream
        contamination_weight, _ = compute_contamination(container)

        correct_output, contaminated_output = classify_outputs(outputs, container_stream)

        container_counts[container.container_type] = container_counts.get(container.container_type, 0) + 1
        stream_counts[container_stream] = stream_counts.get(container_stream, 0) + 1

        for output in outputs:
            output_summary[output.type] = output_summary.get(output.type, 0) + (output.weight or 0)

        contamination_percent = (contamination_weight / container.weight) * 100 if container.weight else 0
        cumulative_total_weight += container.weight

        if container_stream == 'GW':
            cumulative_total_gw_weight += container.weight
            gw_correct_output_weight += sum(item['weight'] for item in correct_output)
        else:
            cumulative_total_weight_exgw += container.weight
            cumulative_contaminated_weight += contamination_weight
            if container_stream == 'DMR':
                dmr_total_weight += container.weight
                dmr_correct_weight += sum(
                    item['weight'] for item in correct_output if item['type'] != 'Contaminated'
                )
                for output in contaminated_output:
                    dmr_contamination_summary[output['type']] = (
                        dmr_contamination_summary.get(output['type'], 0) + output['weight']
                    )

        containers_outputs.append({
            'container': container,
            'output': outputs,
            'contamination_weight': contamination_weight,
            'contamination_percent': contamination_percent,
            'correctoutput': correct_output,
            'contaminatedoutput': contaminated_output,
        })

    overall_contamination_percentage = (
        (cumulative_contaminated_weight / cumulative_total_weight_exgw * 100)
        if cumulative_total_weight_exgw else 0
    )
    gw_recycling_potential = (
        (gw_correct_output_weight / cumulative_total_gw_weight * 100)
        if cumulative_total_gw_weight else 0
    )

    return {
        'containers_outputs': containers_outputs,
        'cumulative_total_weight': cumulative_total_weight,
        'cumulative_total_weight_exgw': cumulative_total_weight_exgw,
        'cumulative_contaminated_weight': cumulative_contaminated_weight,
        'overall_contamination_percentage': overall_contamination_percentage,
        'output_totals': output_totals,
        'container_counts': container_counts,
        'stream_counts': stream_counts,
        'output_summary': [{'type': k, 'weight': v} for k, v in output_summary.items()],
        'cumulative_total_gw_weight': cumulative_total_gw_weight,
        'gw_recycling_potential': gw_recycling_potential,
        'dmr_total_weight': dmr_total_weight,
        'dmr_correct_weight': dmr_correct_weight,
        'dmr_contamination_summary': [{'type': k, 'weight': v} for k, v in dmr_contamination_summary.items()],
        'has_gw_containers': any(c.container_stream == 'GW' for c in containers),
        'has_dmr_containers': any(c.container_stream == 'DMR' for c in containers),
    }


def auditsummary(request, unique_ref: str):
    """Render the full printable contamination report for an audit."""
    audit = get_object_or_404(Audit, uniqueRef=unique_ref)
    context = compute_audit_context(audit)
    context['audit'] = audit
    return render(request, 'auditsummary.html', context)


# ---------------------------------------------------------------------------
# Container analysis views
# ---------------------------------------------------------------------------

def containerslist(request):
    """Show all containers across all audits, most recent audit first."""
    containers = Container.objects.order_by('-audit')
    return render(request, 'containerslist.html', {'containers': containers})


def containeranalisys(request, id: int):
    """Detail view for a single container showing contamination breakdown."""
    container = get_object_or_404(Container, id=id)
    contamination_weight, contamination_percent = compute_contamination(container)
    outputs = AuditOutput.objects.filter(container=container)
    correct_outputs, contaminated_outputs = classify_outputs(outputs, container.container_stream)

    return render(request, 'containeranalisys.html', {
        'container': container,
        'contaminated_outputs': contaminated_outputs,
        'correct_outputs': correct_outputs,
        'contamination_weight': contamination_weight,
        'contamination_percent': contamination_percent,
    })


def containeranalisysdone(request, id: int):
    """Post-analysis view for a single container (analysis already complete)."""
    container = get_object_or_404(Container, id=id)
    contamination_weight, contamination_percent = compute_contamination(container)
    outputs = AuditOutput.objects.filter(container=container)
    correct_outputs, contaminated_outputs = classify_outputs(outputs, container.container_stream)

    return render(request, 'containeranalisysdone.html', {
        'container': container,
        'contaminated_outputs': contaminated_outputs,
        'correct_outputs': correct_outputs,
        'contamination_weight': contamination_weight,
        'contamination_percent': contamination_percent,
    })


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_audit_excel(request, unique_ref: str):
    """Export all container data for an audit as an Excel (.xlsx) file."""
    audit = get_object_or_404(Audit, uniqueRef=unique_ref)
    containers = Container.objects.filter(audit=audit).prefetch_related('auditoutput_set')

    data = []
    for container in containers:
        row = [container.container_type, container.container_stream, container.weight]
        outputs = {choice[0]: 0 for choice in AuditOutput.OUTPUT_CHOICES}
        for output in container.auditoutput_set.all():
            if output.weight is not None:
                outputs[output.type] += output.weight
        row.extend(outputs.values())
        data.append(row)

    columns = (
        ['Container Type', 'Container Stream', 'Container Weight']
        + [choice[0] for choice in AuditOutput.OUTPUT_CHOICES]
    )
    df = pd.DataFrame(data, columns=columns)

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{unique_ref}_audit.xlsx"'

    with pd.ExcelWriter(response, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Audit Data')

    return response
