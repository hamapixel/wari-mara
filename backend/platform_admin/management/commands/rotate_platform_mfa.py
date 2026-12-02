import getpass
import secrets
import sys
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from accounts.identity import normalize_phone
from accounts.models import User, AccountSecurity
from platform_admin.security import configured, match_step
from platform_admin.qr import show_enrollment
from platform_admin.models import PlatformEvent

class Command(BaseCommand):
    help = "Rotate a dedicated platform administrator TOTP key from a private server terminal."

    def add_arguments(self, parser):
        parser.add_argument("phone")
        parser.add_argument("--manual", action="store_true", help="Afficher la clé de saisie manuelle au lieu du QR.")

    def handle(self, *args, **options):
        if not configured() or not sys.stdin.isatty():
            raise CommandError("Configuration et terminal interactif privé requis.")
        try:
            phone = normalize_phone(options["phone"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        user = User.objects.filter(username=phone, is_active=True, is_staff=True, is_superuser=True).first()
        if not user:
            raise CommandError("Administrateur introuvable.")
        password = getpass.getpass("Mot de passe administrateur : ")
        if not user.check_password(password):
            raise CommandError("Mot de passe incorrect.")
        nonce = secrets.token_hex(32)
        show_enrollment(self.stdout, user, nonce, manual=options["manual"])
        step = match_step(user.pk, nonce, getpass.getpass("Code de la nouvelle clé : "))
        if step is None:
            raise CommandError("Code invalide. Ancienne clé inchangée.")
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            if not locked.is_active or not locked.is_staff or not locked.is_superuser or locked.password != user.password:
                raise CommandError("Compte modifié. Recommencez.")
            state, _ = AccountSecurity.objects.get_or_create(user=locked)
            state.totp_nonce = nonce
            state.last_totp_step = step
            state.enrollment_nonce = ""
            state.enrollment_expires = None
            state.save(update_fields=["totp_nonce","last_totp_step","enrollment_nonce","enrollment_expires"])
            PlatformEvent.objects.create(actor=locked,action="mfa.rotated")
        self.stdout.write(self.style.SUCCESS("Clé renouvelée. Anciennes sessions et ancienne clé révoquées. Attendez un nouveau code."))
