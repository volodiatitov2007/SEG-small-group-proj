"""Views for running allocations."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from allocations import services
from allocations.models import Project


@login_required
@require_POST
def start_run(request, project_id):
    """Run an allocation on the project's latest cohort under the chosen policy, then show the run."""
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    cohort = project.cohorts.order_by('-uploaded_at', '-pk').first()
    if cohort is None:
        messages.error(request, 'Upload a cohort CSV before running an allocation.')
        return redirect('project_detail', project_id=project.id)
    policy = _chosen_policy(project, request.POST.get('policy'))
    if policy is None:
        messages.error(request, 'Choose one of this project\'s policies before running an allocation.')
        return redirect('project_detail', project_id=project.id)
    run = services.run_allocation(cohort, policy)
    return redirect('run_detail', run_id=run.id)


def _chosen_policy(project, policy_id):
    """Return the project's policy with this id, or None if it is missing or belongs to another project."""
    try:
        policy_id = int(policy_id)
    except (TypeError, ValueError):
        return None
    return project.policies.filter(pk=policy_id).first()
