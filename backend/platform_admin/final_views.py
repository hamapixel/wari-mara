from functools import wraps
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST, require_GET
from accounts.models import User
from accounts.identity import normalize_phone
from accounts.views import error, field, payload, rate_response
from accounts.security import security_state
from .security import admin_session
from .models import PlatformEvent, CustomerReview, NotificationRead, AdminPreference, PlatformSettings
from .views import protected, event, paginate

NOTIFY = ("customer.registered","login.denied","customer.suspended","customer.reactivated","mfa.rotated","review.approved","review.rejected","review.pending","cash.collected","subscription.activated","cash.refunded","trial.granted","subscription.day7","subscription.day1","subscription.expired")

def mutation(fn):
    @never_cache
    @csrf_protect
    @require_POST
    @wraps(fn)
    def wrapped(request,*args,**kwargs):
        if not admin_session(request):
            return error("Session administrateur requise.",403)
        limited=rate_response(request,"platform-final-"+fn.__name__,str(request.user.pk))
        if limited is not None:
            return limited
        try:
            data=payload(request)
            with transaction.atomic():
                actor=User.objects.select_for_update().get(pk=request.user.pk)
                if actor.password!=request.user.password or actor.session_generation!=request.user.session_generation:
                    return error("Reconnectez-vous.",403)
                request.user=actor
                if not admin_session(request):
                    return error("Session administrateur requise.",403)
                return fn(request,data,*args,**kwargs)
        except (ValueError,TypeError,ValidationError):
            return error("Vérifiez les informations saisies.")
    return wrapped

@mutation
def review(request,data,user_id):
    status=field(data,"status",20)
    reason=field(data,"reason",240)
    if status not in ("pending","approved","rejected"):
        return error("Décision invalide.")
    target=User.objects.select_for_update().filter(pk=user_id,is_staff=False,is_superuser=False,account_profile__isnull=False).exclude(account_profile__kind="employee").first()
    if not target:
        return error("Client introuvable.",404)
    state=security_state(target)
    if status=="approved" and (not target.is_active or not state or state.verified_phone!=target.username):
        return error("Un compte autorisé et un téléphone vérifié sont requis pour approuver le dossier.",409)
    CustomerReview.objects.update_or_create(customer=target,defaults={"reviewer":request.user,"status":status,"reason":reason})
    event("review."+status,request.user,target.pk,reason)
    return JsonResponse({"ok":True,"status":status})

def notices(user):
    return PlatformEvent.objects.filter(action__in=NOTIFY).annotate(read=Exists(NotificationRead.objects.filter(administrator=user,event_id=OuterRef("pk"))))

@protected
def notification_count(request):
    return JsonResponse({"unread":notices(request.user).filter(read=False).count()})

@protected
def notifications(request):
    qs=notices(request.user)
    unread=qs.filter(read=False).count()
    if request.GET.get("unread")=="1":
        qs=qs.filter(read=False)
    result=paginate(request,qs,lambda e:{"id":str(e.pk),"action":e.action,"target":str(e.target) if e.target else None,"reason":e.reason,"date":e.created_at.isoformat(),"read":e.read})
    # The counter is fetched independently; no notification body includes credentials.
    return result

@mutation
def read_notification(request,data,event_id):
    target=PlatformEvent.objects.filter(pk=event_id,action__in=NOTIFY).first()
    if not target:
        return error("Notification introuvable.",404)
    NotificationRead.objects.get_or_create(administrator=request.user,event=target)
    return JsonResponse({"ok":True})

@mutation
def read_all(request,data):
    # Batch bounded reads; no unbounded list held in memory.
    ids=notices(request.user).filter(read=False).values_list("pk",flat=True)
    batch=[]
    for pk in ids.iterator(chunk_size=500):
        batch.append(NotificationRead(administrator=request.user,event_id=pk))
        if len(batch)==500:
            NotificationRead.objects.bulk_create(batch,ignore_conflicts=True)
            batch=[]
    if batch:
        NotificationRead.objects.bulk_create(batch,ignore_conflicts=True)
    return JsonResponse({"ok":True})

def settings_data(user):
    p=AdminPreference.objects.filter(administrator=user).first()
    s=PlatformSettings.objects.filter(pk=1).first()
    return {"theme":p.theme if p else "system","support_email":s.support_email if s else "","support_phone":s.support_phone if s else "","platform":"WariMara","currency":"XOF","timezone":"Africa/Bamako","session_minutes":30}

@protected
def preferences(request):
    return JsonResponse(settings_data(request.user))

@mutation
def save_theme(request,data):
    theme=field(data,"theme",10)
    if theme not in ("light","dark","system"):
        return error("Thème invalide.")
    AdminPreference.objects.update_or_create(administrator=request.user,defaults={"theme":theme})
    return JsonResponse(settings_data(request.user))

@mutation
def save_settings(request,data):
    email=field(data,"support_email",254,required=False)
    phone=field(data,"support_phone",40,required=False)
    if email:
        validate_email(email)
    if phone:
        phone=normalize_phone(phone)
    PlatformSettings.objects.update_or_create(pk=1,defaults={"support_email":email,"support_phone":phone})
    event("settings.updated",request.user)
    return JsonResponse(settings_data(request.user))

@never_cache
@require_GET
def public_support(request):
    s=PlatformSettings.objects.filter(pk=1).first()
    return JsonResponse({"support_email":s.support_email if s else "","support_phone":s.support_phone if s else ""})
