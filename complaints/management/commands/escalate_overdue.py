from django.core.management.base import BaseCommand
from complaints.tasks import auto_escalate_overdue


class Command(BaseCommand):
    help = 'Escalate overdue complaints'

    def handle(self, *args, **options):
        auto_escalate_overdue()
