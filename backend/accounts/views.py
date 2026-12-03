import json
import re
from django.utils import timezone
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from .identity import normalize_phone
from organizations.access import create_foundation
from platform_admin.models import PlatformEvent
from .models import AccountProfile, User
from .throttle import allow_attempt
from .security import check_totp_locked, security_state, has_mfa_session
from django.views.decorators.debug import sensitive_post_parameters

def error(message, status=400):
    return JsonResponse({"message": message}, status=status)

def payload(request):
    if request.content_type != "application/json" or len(request.body) > 16384:
        raise ValueError()
    value = json.loads(request.body)
    if not isinstance(value, dict):
        raise ValueError()
    return value

def field(data, key, limit, required=True):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"Champ invalide : {key}.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"Champ obligatoire : {key}.")
    return value

def password_field(data):
    value = data.get("password")
    if not isinstance(value, str) or not value or len(value) > 128:
        raise ValueError("Mot de passe invalide.")
    return value

def account_data(user):
    if not user.is_authenticated or user.is_staff or user.is_superuser:
        return None
    profile = AccountProfile.objects.filter(user=user).first()
    if not profile:
        return None
    state = security_state(user)
    return {
        "id": str(user.pk),
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": profile.contact_phone if profile.kind=="employee" else user.username,
        "activity_name": profile.activity_name,
        "kind": profile.kind,
        "access": "pending",
        "phone_verified": bool(state and state.verified_phone == user.username),
        "email_verified": bool(state and user.email and state.verified_email == user.email),
        "email": user.email,
        "mfa_enabled": bool(state and state.totp_nonce),
        **({"employee_login":user.username,"must_change_password":profile.temporary_until is not None} if profile.kind=="employee" else {}),
    }

def rate_response(request, action, identity=""):
    result = allow_attempt(action, request.META.get("REMOTE_ADDR", "unknown"), identity)
    if result is None:
        return error("Service temporairement indisponible. Réessayez.", 503)
    if not result:
        response = error("Trop de tentatives. Réessayez dans quelques minutes.", 429)
        response["Retry-After"] = "300"
        return response
    return None

@never_cache
@require_GET
def session(request):
    if request.user.is_authenticated:
        state = security_state(request.user)
        if state and state.totp_nonce and not has_mfa_session(request, state):
            logout(request)
    return JsonResponse({"user": account_data(request.user), "csrf_token": get_token(request)})

@never_cache
@csrf_protect
@require_POST
def register(request):
    if request.user.is_authenticated:
        return error("Déconnectez-vous avant de créer un autre compte.", 409)
    limited = rate_response(request, "register")
    if limited is not None:
        return limited
    try:
        data = payload(request)
        phone = normalize_phone(field(data, "phone", 40))
        first_name = field(data, "first_name", 150)
        last_name = field(data, "last_name", 150)
        activity = field(data, "activity_name", 120)
        email = field(data, "email", 254, required=False)
        kind = field(data, "kind", 20)
        password = password_field(data)
        if kind not in ("independent","owner"):
            raise ValueError("Choisissez un type de compte.")
        if email:
            validate_email(email)
        user = User(username=phone, first_name=first_name, last_name=last_name, email=email)
        validate_password(password, user=user)
    except ValidationError as exc:
        return error(" ".join(exc.messages))
    except (ValueError, TypeError) as exc:
        return error(str(exc) if isinstance(exc, ValueError) and str(exc) and not isinstance(exc, json.JSONDecodeError) else "Formulaire invalide.")
    user.set_password(password)
    try:
        with transaction.atomic():
            user.save(force_insert=True)
            profile = AccountProfile.objects.create(user=user, activity_name=activity, kind=kind)
            create_foundation(user, profile)
            PlatformEvent.objects.create(action="customer.registered",target=user.pk)
    except IntegrityError:
        return error("Impossible de créer ce compte. Essayez de vous connecter ou contactez le support.", 409)
    # No verification, MFA bypass or subscription activation by self-registration.
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return JsonResponse({"user": account_data(user), "csrf_token": get_token(request)}, status=201)

@never_cache
@csrf_protect
@require_POST
def sign_in(request):
    if request.user.is_authenticated:
        return error("Vous êtes déjà connecté.", 409)
    try:
        data = payload(request)
        raw = field(data, "phone", 40).upper()
        phone = raw if re.fullmatch(r"WM-[0-9A-F]{10}",raw) else normalize_phone(raw)
        mode = data.get("login_mode","legacy")
        if mode not in ("legacy","employee","founder"):raise ValueError()
        password = password_field(data)
    except (ValueError, TypeError):
        return error("Numéro ou mot de passe invalide.", 400)
    # Resolve aliases before throttling so WM and phone share the same account budget.
    alias = mode=="employee" and not phone.startswith("WM-")
    candidates = list(AccountProfile.objects.filter(kind="employee",contact_phone=phone).values_list("user__username",flat=True)[:2]) if alias else []
    ambiguous = alias and len(candidates)!=1
    identity = candidates[0] if alias and not ambiguous else phone
    limited = rate_response(request, "login", identity)
    if limited is not None:
        return limited
    user = authenticate(request, username=("INVALID-EMPLOYEE-ALIAS" if ambiguous else identity), password=password)
    if ambiguous:return error("Identifiants incorrects. Vous pouvez aussi utiliser votre identifiant WM.",401)
    if user is None or account_data(user) is None:
        return error("Numéro ou mot de passe incorrect.", 401)
    # Recheck password hash under lock to prevent a reset/login race.
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        if not locked.is_active or locked.password != user.password or locked.session_generation != user.session_generation or locked.is_staff or locked.is_superuser:
            return error("Numéro ou mot de passe incorrect.", 401)
        profile=AccountProfile.objects.get(user=locked)
        if (mode=="employee" and profile.kind!="employee") or (mode=="founder" and profile.kind=="employee"):
            return error("Numéro ou mot de passe incorrect.",401)
        if alias and (profile.contact_phone!=phone or AccountProfile.objects.filter(kind="employee",contact_phone=phone).count()!=1):
            return error("Identifiants incorrects. Utilisez votre identifiant WM.",401)
        if profile.kind=="employee":
            if not locked.memberships.filter(active=True).exists():return error("Accès employé suspendu.",403)
            if profile.temporary_until and profile.temporary_until<=timezone.now():return error("Mot de passe provisoire expiré. Contactez votre responsable.",403)
        state = security_state(locked)
        if state and state.totp_nonce:
            code = data.get("otp", "")
            if not isinstance(code, str) or not check_totp_locked(locked, state, code):
                return JsonResponse({"message": "Saisissez un code valide de votre application d’authentification.", "code": "mfa_required"}, status=428)
        login(request, locked, backend="django.contrib.auth.backends.ModelBackend")
        if state and state.totp_nonce:
            request.session["mfa_nonce"] = state.totp_nonce
        return JsonResponse({"user": account_data(locked), "csrf_token": get_token(request)})

@never_cache
@csrf_protect
@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"user": None, "csrf_token": get_token(request)})
