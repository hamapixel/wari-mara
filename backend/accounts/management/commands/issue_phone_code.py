from django.core.management.base import BaseCommand, CommandError
from accounts.identity import normalize_phone
from accounts.models import User, AccountProfile
from accounts.security import issue_code

class Command(BaseCommand):
    help = "Issue a one-time phone verification code for delivery via a trusted out-of-band channel."

    def add_arguments(self, parser):
        parser.add_argument("phone")

    def handle(self, *args, **options):
        try:
            phone = normalize_phone(options["phone"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        user = User.objects.filter(username=phone, is_active=True, is_staff=False, is_superuser=False).first()
        if not user or not AccountProfile.objects.filter(user=user).exists():
            raise CommandError("Compte client introuvable.")
        code = issue_code(user, "phone", phone)
        self.stdout.write("À transmettre uniquement au numéro déclaré par un canal indépendant et contrôlé.")
        self.stdout.write("Ne pas conserver cette sortie ni la partager avec un tiers.")
        self.stdout.write(code)
