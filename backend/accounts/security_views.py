import secrets
from datetime import timedelta
from functools import wraps
from django.conf import settings
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .identity import normalize_phone
from .models import AccountSecurity, AccountProfile, User
from .security import issue_code, consume_code, enrollment_key, match_step, check_totp_locked, security_state, has_mfa_session
from .views import account_data, error, field, password_field, payload, rate_response

def reply(request, message="", **extra):
    return JsonResponse({"user": account_data(request.user), "csrf_token": get_token(request), "message": message, **extra})

def secured(action, authenticated=True):
    def decorator(fn):
        @never_cache
        @csrf_protect
        @require_POST
        @wraps(fn)
        def wrapped(request):
            identity = str(request.user.pk) if request.user.is_authenticated else ""
            limited = rate_response(request, action, identity)
            if limited is not None:
                return limited
            if authenticated:
                if account_data(request.user) is None:
                    return error("Connectez-vous.", 401)
                if request.user.account_profile.kind=="employee":return error("Pour votre compte professionnel, contactez votre responsable.",403)
                state = security_state(request.user)
                if state and state.totp_nonce and not has_mfa_session(request, state):
                    logout(request)
                    return error("Reconnectez-vous avec votre code de sécurité.", 401)
            try:
                data = payload(request)
                return fn(request, data)
            except (ValueError, TypeError):
                return error("Vérifiez les informations saisies.")
            except ValidationError as exc:
                return error(" ".join(exc.messages))
        return wrapped
    return decorator

def locked_user(request):
    user = User.objects.select_for_update().get(pk=request.user.pk)
    if not user.is_active or user.password != request.user.password or user.session_generation != request.user.session_generation or user.is_staff or user.is_superuser:
        raise ValueError()
    state, _ = AccountSecurity.objects.get_or_create(user=user)
    if state.totp_nonce and not has_mfa_session(request, state):
        raise ValueError()
    return user, state

def deliver(user, purpose, destination):
    # Only called for the registered destination; credentials are configuration-only.
    if not settings.AUTH_MAIL_ENABLED:
        return False
    try:
        with transaction.atomic():
            code = issue_code(user, purpose, destination)
            send_mail("WariMara — Code de sécurité",
                      f"Votre code WariMara : {code}. Valable 10 minutes. Ne le communiquez à personne.",
                      settings.DEFAULT_FROM_EMAIL, [destination], fail_silently=False)
        return True
    except Exception:
        # Do not log codes, addresses or SMTP credentials here.
        return False

@secured("email-send")
def send_email_code(request, data):
    if not request.user.email:
        return error("Aucune adresse e-mail enregistrée.")
    if not deliver(request.user, "email", request.user.email):
        return error("Envoi indisponible. Contactez le support.", 503)
    return reply(request, "Code envoyé à votre adresse e-mail.")

@secured("email-confirm")
@transaction.atomic
def confirm_email(request, data):
    user, state = locked_user(request)
    if not user.email or not consume_code(user, "email", user.email, field(data, "code", 8)):
        return error("Code invalide ou expiré.")
    state.verified_email = user.email
    state.save(update_fields=["verified_email"])
    return reply(request, "Adresse e-mail vérifiée.")

@secured("phone-confirm")
@transaction.atomic
def confirm_phone(request, data):
    user, state = locked_user(request)
    if not consume_code(user, "phone", user.username, field(data, "code", 8)):
        return error("Code invalide ou expiré.")
    state.verified_phone = user.username
    state.save(update_fields=["verified_phone"])
    return reply(request, "Numéro de téléphone vérifié.")

@secured("reset-send", authenticated=False)
def send_reset(request, data):
    if request.user.is_authenticated:
        return error("Déconnectez-vous avant cette opération.", 409)
    phone = normalize_phone(field(data, "phone", 40))
    limited = rate_response(request, "reset-identity", phone)
    if limited is not None:
        return limited
    user = User.objects.filter(username=phone, is_active=True, is_staff=False, is_superuser=False).first()
    state = security_state(user) if user else None
    if user and state and user.email and state.verified_email == user.email:
        deliver(user, "reset", user.email)
    return reply(request, "Si une adresse vérifiée est associée au compte, un code vous sera envoyé.")

@secured("reset-confirm", authenticated=False)
@transaction.atomic
def confirm_reset(request, data):
    if request.user.is_authenticated:
        return error("Déconnectez-vous avant cette opération.", 409)
    phone = normalize_phone(field(data, "phone", 40))
    limited = rate_response(request, "reset-confirm-identity", phone)
    if limited is not None:
        return limited
    user = User.objects.select_for_update().filter(username=phone, is_active=True, is_staff=False, is_superuser=False).first()
    state = security_state(user) if user else None
    if not user or not state or not user.email or state.verified_email != user.email:
        return error("Code invalide ou expiré.")
    new_password = password_field(data)
    validate_password(new_password, user=user)
    if not consume_code(user, "reset", user.email, field(data, "code", 8)):
        return error("Code invalide ou expiré.")
    # A reset cannot remove MFA. A bad second factor consumes the email code;
    # request a new code rather than permitting unlimited retries.
    if not check_totp_locked(user, state, field(data, "otp", 6, required=False)):
        return error("Code de sécurité invalide. Demandez un nouveau code de récupération.")
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return reply(request, "Mot de passe modifié. Reconnectez-vous.")

@secured("mfa-start")
@transaction.atomic
def start_mfa(request, data):
    user, state = locked_user(request)
    if state.totp_nonce:
        return error("La double authentification est déjà activée.", 409)
    if not user.check_password(password_field(data)):
        return error("Mot de passe incorrect.", 401)
    if state.verified_phone != user.username:
        return error("Vérifiez d’abord votre numéro de téléphone.", 409)
    state.enrollment_nonce = secrets.token_hex(32)
    state.enrollment_expires = timezone.now()+timedelta(minutes=10)
    state.save(update_fields=["enrollment_nonce", "enrollment_expires"])
    return reply(request, "Ajoutez cette clé à votre application d’authentification.", enrollment_key=enrollment_key(user.pk, state.enrollment_nonce))

@secured("mfa-confirm")
@transaction.atomic
def confirm_mfa(request, data):
    user, state = locked_user(request)
    if state.totp_nonce or not state.enrollment_nonce or not state.enrollment_expires or state.enrollment_expires <= timezone.now():
        return error("Configuration expirée ou déjà terminée.", 409)
    step = match_step(user.pk, state.enrollment_nonce, field(data, "otp", 6))
    if step is None:
        return error("Code de sécurité invalide.")
    state.totp_nonce = state.enrollment_nonce
    state.enrollment_nonce = ""
    state.enrollment_expires = None
    state.last_totp_step = step
    state.save(update_fields=["totp_nonce", "enrollment_nonce", "enrollment_expires", "last_totp_step"])
    request.session.cycle_key()
    request.session["mfa_nonce"] = state.totp_nonce
    return reply(request, "Double authentification activée.")


@never_cache
@csrf_protect
@require_POST
@transaction.atomic
def employee_password(request):
    if account_data(request.user) is None:return error("Connectez-vous.",401)
    limited=rate_response(request,"employee-password",str(request.user.pk))
    if limited is not None:return limited
    try:
        data=payload(request)
        u=User.objects.select_for_update().get(pk=request.user.pk)
        p=AccountProfile.objects.select_for_update().filter(user=u,kind="employee").first()
        if not p or not u.is_active or u.password!=request.user.password or not u.memberships.filter(active=True).exists():
            return error("Accès refusé.",403)
        if p.temporary_until and p.temporary_until<=timezone.now():return error("Mot de passe provisoire expiré.",403)
        current=data.get("current_password")
        if not isinstance(current,str) or not current or len(current)>128:raise ValueError()
        new=password_field(data)
        if not u.check_password(current):return error("Mot de passe actuel incorrect.",401)
        if new==current:return error("Choisissez un autre mot de passe.")
        from django.contrib.auth.password_validation import get_default_password_validators, MinimumLengthValidator
        validators=[MinimumLengthValidator(min_length=8) if isinstance(v,MinimumLengthValidator) else v for v in get_default_password_validators()]
        validate_password(new,user=u,password_validators=validators)
        u.set_password(new)
        u.save(update_fields=["password"])
        p.temporary_until=None
        p.save(update_fields=["temporary_until"])
        update_session_auth_hash(request,u)
        request.user=u
        return reply(request,"Mot de passe personnel enregistré.")
    except (ValueError,TypeError):return error("Informations invalides.")
    except ValidationError as exc:return error(" ".join(exc.messages))
