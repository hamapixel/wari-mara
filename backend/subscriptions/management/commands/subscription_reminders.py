from django.core.management.base import BaseCommand
from subscriptions.reminders import generate_reminders

class Command(BaseCommand):
    help="Generate idempotent internal subscription expiry reminders."
    def handle(self,*args,**options):
        self.stdout.write(str(generate_reminders())+" rappel(s) créé(s).")
