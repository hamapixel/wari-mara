import time
import secrets
from functools import wraps
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Value, Count, Exists, OuterRef
from django.db.models.functions import Concat
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from accounts.identity import normalize_phone
from accounts.models import User, AccountProfile
from accounts.security import security_state
from accounts.views import error, field, password_field, payload, rate_response
from organizations.models import Organization
from .models import PlatformEvent, CustomerReview, NotificationRead, AdminPreference, PlatformSettings
from subscriptions.service import access_data
from .security import configured, allowed_user, admin_session, match_step

def event(action, actor=None, target=None, reason=""):
    PlatformEvent.objects.create(action=action,actor=actor,target=target,reason=reason)

def actor_data(user):
    return {"name":user.get_full_name() or "Superadministrateur"}

@never_cache
@require_GET
def session(request):
    valid=admin_session(request)
    if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser) and not valid:
        logout(request)
    return JsonResponse({"admin":actor_data(request.user) if valid else None,
                         
                         "configured":configured(),"csrf_token":get_token(request)})

@never_cache
@csrf_protect
@require_POST
def sign_in(request):
    if not configured():
        return error("Administration non configurée.",503)
    if request.user.is_authenticated:
        return error("Déconnectez la session actuelle avant de continuer.",409)
    limited=rate_response(request,"platform-login")
    if limited is not None:
        return limited
    try:
        data=payload(request)
        phone=normalize_phone(field(data,"phone",40))
        password=password_field(data)
        otp=field(data,"otp",6)
    except (ValueError,TypeError):
        return error("Identifiants ou code de sécurité invalides.",400)
    limited=rate_response(request,"platform-identity",phone)
    if limited is not None:
        return limited
    user=authenticate(request,username=phone,password=password)
    if not user or not allowed_user(user):
        event("login.denied")
        return error("Identifiants ou code de sécurité invalides.",401)
    with transaction.atomic():
        locked=User.objects.select_for_update().get(pk=user.pk)
        state=security_state(locked)
        if not allowed_user(locked) or locked.password!=user.password or locked.session_generation!=user.session_generation or not state or not state.totp_nonce:
            event("login.denied")
            return error("Identifiants ou code de sécurité invalides.",401)
        step=match_step(locked.pk,state.totp_nonce,otp,state.last_totp_step)
        if step is None:
            event("login.denied")
            return error("Identifiants ou code de sécurité invalides.",401)
        state.last_totp_step=step
        state.save(update_fields=["last_totp_step"])
        login(request,locked,backend="django.contrib.auth.backends.ModelBackend")
        request.session["portal_realm"]="platform"
        request.session["platform_nonce"]=state.totp_nonce
        request.session["platform_issued"]=int(time.time())
        request.session.set_expiry(1800)
        event("login.success",locked)
        return JsonResponse({"admin":actor_data(locked),"csrf_token":get_token(request)})

def protected(fn):
    @never_cache
    @require_GET
    @wraps(fn)
    def wrapped(request, *args, **kwargs):
        if not admin_session(request):
            return error("Session administrateur requise.",403)
        return fn(request, *args, **kwargs)
    return wrapped

@never_cache
@csrf_protect
@require_POST
def sign_out(request):
    if not admin_session(request):
        return error("Session administrateur requise.",403)
    event("logout",request.user)
    logout(request)
    return JsonResponse({"admin":None,"csrf_token":get_token(request)})

def serialize_customer(p):
    u=p.user
    state=getattr(u,"security",None)
    return {"id":str(u.pk),"name":u.get_full_name(),"phone":u.username,"activity":p.activity_name,
            "kind":p.kind,"verified":bool(state and state.verified_phone==u.username),
            "review":getattr(getattr(u,"platform_review",None),"status","pending"),"mfa":bool(state and state.totp_nonce),"enabled":u.is_active,"date":p.created_at.isoformat()}

def customers():
    return AccountProfile.objects.filter(user__is_staff=False,user__is_superuser=False).exclude(kind="employee")

@protected
def dashboard(request):
    qs=customers()
    verified=qs.filter(user__security__verified_phone=models_username()).count()
    return JsonResponse({"customers":qs.count(),"organizations":Organization.objects.count(),
                         "verified":verified,"unverified":qs.count()-verified,
                         "disabled":qs.filter(user__is_active=False).count()})

def models_username():
    from django.db.models import F
    return F("user__username")

def paginate(request,qs,serialize):
    q=request.GET.get("q","").strip()
    raw=request.GET.get("page","1")
    if len(q)>120 or not raw.isascii() or not raw.isdigit() or len(raw)>8 or int(raw)<1:
        return error("Recherche ou page invalide.")
    p=Paginator(qs,10)
    page=p.get_page(int(raw))
    return JsonResponse({"items":[serialize(x) for x in page.object_list],"total":p.count,"page":page.number,"pages":p.num_pages})

@protected
def customer_list(request):
    q=request.GET.get("q","").strip()
    if len(q)>120:
        return error("Recherche trop longue.")
    qs=customers().select_related("user","user__security","user__platform_review").order_by("-created_at","id")
    if q:
        qs=qs.annotate(full_name=Concat("user__first_name",Value(" "),"user__last_name")).filter(Q(full_name__icontains=q)|Q(activity_name__icontains=q)|Q(user__username__icontains=q.replace(" ","")))
    review=request.GET.get("review","")
    if review not in ("","pending","approved","rejected"):
        return error("Filtre invalide.")
    if review=="pending":
        qs=qs.filter(Q(user__platform_review__isnull=True)|Q(user__platform_review__status="pending"))
    elif review:
        qs=qs.filter(user__platform_review__status=review)
    event("customers.read",request.user)
    return paginate(request,qs,serialize_customer)

@protected
def organization_list(request):
    q=request.GET.get("q","").strip()
    if len(q)>120:
        return error("Recherche trop longue.")
    qs=Organization.objects.select_related("founder").annotate(member_count=Count("memberships",filter=Q(memberships__active=True))).order_by("-created_at","id")
    if q:
        qs=qs.filter(Q(name__icontains=q)|Q(founder__username__icontains=q.replace(" ","")))
    event("organizations.read",request.user)
    return paginate(request,qs,lambda o:{"id":str(o.pk),"name":o.name,"kind":o.kind,
                    "founder":o.founder.get_full_name(),"members":o.member_count,
                    **access_data(o),"date":o.created_at.isoformat()})

@protected
def audit(request):
    q=request.GET.get("q","").strip()
    qs=PlatformEvent.objects.select_related("actor")
    if q:
        qs=qs.filter(action__icontains=q)
    return paginate(request,qs,lambda e:{"id":str(e.pk),"action":e.action,"actor":e.actor.get_full_name() if e.actor else None,"date":e.created_at.isoformat(),"target":str(e.target) if e.target else None,"reason":e.reason})

@protected
def customer_detail(request,user_id):
    p=customers().select_related("user","user__security","user__platform_review").filter(user_id=user_id).first()
    if not p:
        return error("Client introuvable.",404)
    u=p.user
    state=getattr(u,"security",None)
    event("customer.detail",request.user,u.pk)
    return JsonResponse({"customer":serialize_customer(p),"email":u.email,
        "email_verified":bool(state and u.email and state.verified_email==u.email),
        "organizations":u.memberships.filter(active=True).count(),
        "review_reason":getattr(getattr(u,"platform_review",None),"reason",""),
        "events":[{"action":e.action,"reason":e.reason,"date":e.created_at.isoformat()} for e in PlatformEvent.objects.filter(target=u.pk,action__in=["customer.suspended","customer.reactivated","review.approved","review.rejected","review.pending"])[:10]]})

@protected
def organization_detail(request,org_id):
    o=Organization.objects.select_related("founder","founder__security").filter(pk=org_id).first()
    if not o:
        return error("Organisation introuvable.",404)
    event("organization.detail",request.user,o.pk)
    state=getattr(o.founder,"security",None)
    return JsonResponse({"id":str(o.pk),"name":o.name,"kind":o.kind,"founder":o.founder.get_full_name(),
        "phone":o.founder.username,"verified":bool(state and state.verified_phone==o.founder.username),
        "founder_enabled":o.founder.is_active,"members":o.memberships.filter(active=True).count(),
        "roles":o.roles.count(),**access_data(o),"date":o.created_at.isoformat()})

@never_cache
@csrf_protect
@require_POST
def customer_status(request,user_id):
    if not admin_session(request):
        return error("Session administrateur requise.",403)
    limited=rate_response(request,"platform-status",str(request.user.pk))
    if limited is not None:
        return limited
    try:
        data=payload(request)
        enabled=data.get("enabled")
        reason=field(data,"reason",240)
        if type(enabled) is not bool:
            raise ValueError()
    except (ValueError,TypeError):
        return error("Statut et motif obligatoires.")
    with transaction.atomic():
        # Same lock order as login, factor rotation and account security actions.
        actor=User.objects.select_for_update().get(pk=request.user.pk)
        if actor.password!=request.user.password or actor.session_generation!=request.user.session_generation:
            return error("Reconnectez-vous.",403)
        request.user=actor
        if not admin_session(request):
            return error("Session administrateur requise.",403)
        target=User.objects.select_for_update().filter(pk=user_id,is_staff=False,is_superuser=False,account_profile__isnull=False).exclude(account_profile__kind="employee").first()
        if not target:
            return error("Client introuvable.",404)
        if target.is_active!=enabled:
            target.is_active=enabled
            target.session_generation=secrets.token_hex(32)
            target.save(update_fields=["is_active","session_generation"])
            event("customer.reactivated" if enabled else "customer.suspended",actor,target.pk,reason)
        return JsonResponse({"ok":True,"enabled":target.is_active})
