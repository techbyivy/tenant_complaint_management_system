from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

ESCALATION_RULES = {
    'LOW': 72,   # hours
    'MED': 48,
    'HIGH': 24,
}

def set_due_date(complaint):
    """Set the due date based on complaint priority."""
    hours = ESCALATION_RULES.get(complaint.priority, 48)
    complaint.due_at = timezone.now() + timezone.timedelta(hours=hours)
    complaint.save(update_fields=['due_at'])

def assign_to_manager(complaint, assignee):
    """Assign a complaint; a new complaint becomes acknowledged."""
    complaint.assigned_to = assignee
    if complaint.status == 'NEW':
        complaint.status = 'ACK'
        complaint.acknowledged_at = timezone.now()
    complaint.save()

def notify_assignee(complaint):
    if complaint.assigned_to and complaint.assigned_to.email:
        send_mail(f"New assignment: {complaint.tracking_number}",
                  f"{complaint.title}\n\n{complaint.description}", None,
                  [complaint.assigned_to.email], fail_silently=True)

def update_status(complaint, status):
    """Update the complaint status and set resolved timestamp if resolved."""
    complaint.status = status
    if status == 'RES':
        complaint.resolved_at = timezone.now()
    complaint.save()


def notify_tenant(complaint, template, subject):
    """Email the tenant. A mail failure never blocks the request."""
    if complaint.tenant.email:
        body = render_to_string(template, {'complaint': complaint, 'tenant': complaint.tenant})
        send_mail(f"{subject} ({complaint.tracking_number})", body, None,
                  [complaint.tenant.email], fail_silently=True)
