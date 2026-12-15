from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.views.decorators.http import require_POST
from .models import Complaint, ComplaintUpdate, Attachment
from .forms import ComplaintForm, ComplaintUpdateForm
from .services import assign_to_manager, update_status, set_due_date, notify_tenant, notify_assignee
from .choices import STATUS_CHOICES

User = get_user_model()
ASSIGNABLE = ['STAFF', 'MANAGER', 'ADMIN']

def is_manager(user): return hasattr(user, 'role') and user.role in ['MANAGER','ADMIN']
def is_tenant(user): return hasattr(user, 'role') and user.role == 'TENANT'

def visible_complaints(user):
    if is_manager(user): return Complaint.objects.all()
    if user.role == 'STAFF': return Complaint.objects.filter(assigned_to=user)
    return Complaint.objects.filter(tenant=user)

def can_update(user, complaint):
    return is_manager(user) or (user.role == 'STAFF' and complaint.assigned_to_id == user.id)

@login_required
def dashboard(request):
    qs = visible_complaints(request.user)
    stats = qs.order_by().values('status').annotate(total=Count('id'))
    recent = qs.order_by('-created_at')[:10]
    labels = dict(STATUS_CHOICES)
    stats = [{**s, 'label': labels.get(s['status'], s['status'])} for s in stats]
    return render(request, 'complaints/dashboard.html', {'stats': stats, 'recent': recent})

@login_required
@user_passes_test(is_tenant)
def complaint_create(request):
    if request.method == 'POST':
        form = ComplaintForm(request.POST, request.FILES)
        if form.is_valid():
            complaint = form.save(commit=False)
            complaint.tenant = request.user
            complaint.save()
            set_due_date(complaint)
            if form.cleaned_data['attachment']:
                Attachment.objects.create(complaint=complaint, file=form.cleaned_data['attachment'])
            messages.success(request, f"Complaint submitted: {complaint.tracking_number}")
            return redirect('complaints:detail', pk=complaint.pk)
    else:
        form = ComplaintForm()
    return render(request, 'complaints/complaint_form.html', {'form': form})

@login_required
def complaint_list(request):
    qs = visible_complaints(request.user).order_by('-created_at')
    status = request.GET.get('status', '')
    q = request.GET.get('q', '').strip()
    if status:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(tracking_number__icontains=q))
    return render(request, 'complaints/complaint_list.html',
                  {'complaints': qs, 'statuses': STATUS_CHOICES, 'status': status, 'q': q})

def _detail(request, complaint, form=None):
    managing = is_manager(request.user)
    return render(request, 'complaints/complaint_detail.html', {
        'complaint': complaint,
        'updates': complaint.updates.order_by('-created_at'),
        'form': form or ComplaintUpdateForm(initial={'status': complaint.status}),
        'can_update': can_update(request.user, complaint),
        'can_assign': managing,
        'assignees': User.objects.filter(role__in=ASSIGNABLE).order_by('role', 'username') if managing else [],
    })

@login_required
def complaint_detail(request, pk):
    complaint = get_object_or_404(visible_complaints(request.user), pk=pk)
    return _detail(request, complaint)

@login_required
@user_passes_test(is_manager)
@require_POST
def complaint_assign(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    assignee = User.objects.filter(pk=request.POST.get('assignee') or 0, role__in=ASSIGNABLE).first()
    if not assignee:
        messages.error(request, "Choose a person to assign.")
        return redirect('complaints:detail', pk=pk)
    was_new = complaint.status == 'NEW'
    assign_to_manager(complaint, assignee)
    if was_new:
        notify_tenant(complaint, 'email/complaint_ack.txt', 'Complaint acknowledged')
    notify_assignee(complaint)
    messages.success(request, f"Assigned to {assignee.get_full_name() or assignee.username}.")
    return redirect('complaints:detail', pk=pk)

@login_required
def complaint_update(request, pk):
    complaint = get_object_or_404(visible_complaints(request.user), pk=pk)
    if not can_update(request.user, complaint):
        raise PermissionDenied
    form = ComplaintUpdateForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        upd = form.save(commit=False)
        upd.complaint = complaint
        upd.actor = request.user
        upd.save()
        update_status(complaint, upd.status)
        template = 'email/complaint_resolved.txt' if upd.status == 'RES' else 'email/complaint_update.txt'
        notify_tenant(complaint, template, 'Complaint update')
        messages.success(request, "Status updated.")
        return redirect('complaints:detail', pk=pk)
    return _detail(request, complaint, form)

@login_required
def attachment_download(request, pk):
    item = get_object_or_404(Attachment, pk=pk)
    if not visible_complaints(request.user).filter(pk=item.complaint_id).exists():
        raise Http404
    return FileResponse(item.file.open('rb'), as_attachment=True)
