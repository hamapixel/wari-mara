import json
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
from .models import AccountProfile, User
from .throttle import allow_attempt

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
    return {
        "id": str(user.pk),
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": user.username,
        "activity_name": profile.activity_name,
        "kind": profile.kind,
        "access": "pending",
        "phone_verified": False,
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
        if kind not in AccountProfile.Kind.values:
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
            AccountProfile.objects.create(user=user, activity_name=activity, kind=kind)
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
        phone = normalize_phone(field(data, "phone", 40))
        password = password_field(data)
    except (ValueError, TypeError):
        return error("Numéro ou mot de passe invalide.", 400)
    limited = rate_response(request, "login", phone)
    if limited is not None:
        return limited
    user = authenticate(request, username=phone, password=password)
    if user is None or account_data(user) is None:
        return error("Numéro ou mot de passe incorrect.", 401)
    # This endpoint grants only a pending customer session, never a privileged session.
    login(request, user)
    return JsonResponse({"user": account_data(user), "csrf_token": get_token(request)})

@never_cache
@csrf_protect
@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"user": None, "csrf_token": get_token(request)})
