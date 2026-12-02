import getpass
import secrets
import sys
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from accounts.identity import normalize_phone
from accounts.models import User, AccountSecurity
from platform_admin.security import configured, match_step
from platform_admin.qr import show_enrollment

class Command(BaseCommand):
    help="Provision a new dedicated platform administrator, with mandatory TOTP enrollment."

    def add_arguments(self,parser):
        parser.add_argument("phone")
        parser.add_argument("--manual", action="store_true", help="Afficher la clé de saisie manuelle au lieu du QR.")

    def handle(self,*args,**options):
        if not configured():
            raise CommandError("Configurez d’abord PLATFORM_FACTOR_KEY dans .env.")
        if not sys.stdin.isatty():
            raise CommandError("Un terminal interactif privé est obligatoire.")
        try:
            phone=normalize_phone(options["phone"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        if User.objects.filter(username=phone).exists():
            raise CommandError("Numéro déjà utilisé. Utilisez un compte administrateur distinct.")
        user=User(username=phone,first_name="Administration",is_staff=True,is_superuser=True)
        password=getpass.getpass("Mot de passe (12 caractères minimum) : ")
        if password!=getpass.getpass("Confirmez le mot de passe : "):
            raise CommandError("Mots de passe différents.")
        try:
            validate_password(password,user=user)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        nonce=secrets.token_hex(32)
        show_enrollment(self.stdout, user, nonce, manual=options["manual"])
        step=match_step(user.pk,nonce,getpass.getpass("Code de votre application : "))
        if step is None:
            raise CommandError("Code invalide. Aucun compte créé.")
        user.set_password(password)
        try:
            with transaction.atomic():
                user.save(force_insert=True)
                AccountSecurity.objects.create(user=user,totp_nonce=nonce,last_totp_step=step)
        except IntegrityError as exc:
            raise CommandError("Numéro déjà utilisé.") from exc
        self.stdout.write(self.style.SUCCESS("Superadministrateur créé. Utilisez un nouveau code TOTP à la connexion."))
