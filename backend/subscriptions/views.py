from datetime import timedelta
from uuid import UUID
from django.db import IntegrityError, transaction
from django.db.models import Sum, Q
from django.http import JsonResponse
from django.utils import timezone
from accounts.models import User
from accounts.views import error, field
from organizations.models import Organization
from platform_admin.views import protected, paginate, event
from platform_admin.final_views import mutation
from .models import Plan, CashReceipt, SubscriptionPeriod
from .service import access_data, founder_eligible, add_months

MAX_PRICE=100_000_000

def plan_data(p):
    return {"id":str(p.pk),"name":p.name,"monthly_price":p.monthly_price,"annual_price":p.annual_price,"active":p.active}

def receipt_data(r):
    p=getattr(r,"period",None)
    return {"id":str(r.pk),"organization_id":str(r.organization_id),"organization":r.organization.name,
            "plan":r.plan_name,"months":r.months,"amount":r.amount,"method":"cash","received_at":r.received_at.isoformat(),
            "received_by":r.received_by.get_full_name(),"activated":bool(p),"starts_at":p.starts_at.isoformat() if p else None,
            "ends_at":p.ends_at.isoformat() if p else None}

@protected
def plans(request):
    return JsonResponse({"plans":[plan_data(p) for p in Plan.objects.order_by("name","id")]})

@mutation
def save_plan(request,data,plan_id=None):
    name=field(data,"name",80)
    monthly=data.get("monthly_price")
    annual=data.get("annual_price")
    active=data.get("active",True)
    if any(type(x) is not int or not 1<=x<=MAX_PRICE for x in (monthly,annual)) or type(active) is not bool:
        return error("Tarifs entiers positifs en FCFA requis.")
    try:
        with transaction.atomic():
            if plan_id:
                p=Plan.objects.select_for_update().filter(pk=plan_id).first()
                if not p:return error("Formule introuvable.",404)
                p.name,p.monthly_price,p.annual_price,p.active=name,monthly,annual,active
                p.save(update_fields=["name","monthly_price","annual_price","active"])
            else:
                p=Plan.objects.create(name=name,monthly_price=monthly,annual_price=annual,active=active)
            event("plan.updated" if plan_id else "plan.created",request.user,p.pk)
    except IntegrityError:
        return error("Ce nom de formule existe déjà.",409)
    return JsonResponse({"plan":plan_data(p)})

@protected
def receipts(request):
    qs=CashReceipt.objects.select_related("organization","received_by","period")
    q=request.GET.get("q","").strip()
    if q:qs=qs.filter(Q(organization__name__icontains=q)|Q(plan_name__icontains=q))
    return paginate(request,qs,receipt_data)

@protected
def receipt_detail(request,receipt_id):
    r=CashReceipt.objects.select_related("organization","received_by","period").filter(pk=receipt_id).first()
    return JsonResponse({"receipt":receipt_data(r)}) if r else error("Reçu introuvable.",404)

@mutation
def collect(request,data):
    oid=UUID(field(data,"organization_id",36))
    pid=UUID(field(data,"plan_id",36))
    key=UUID(field(data,"request_id",36))
    months=data.get("months")
    amount=data.get("amount")
    if data.get("method")!="cash" or type(months) is not int or months not in (1,12) or type(amount) is not int or amount<=0:
        return error("Encaissement en espèces et montant entier requis.")
    candidate=Organization.objects.filter(pk=oid).first()
    if not candidate:return error("Organisation introuvable.",404)
    founder=User.objects.select_for_update().get(pk=candidate.founder_id)
    org=Organization.objects.select_for_update().get(pk=oid)
    org.founder=founder
    existing=CashReceipt.objects.filter(request_id=key).first()
    if existing:
        if (existing.organization_id,existing.plan_id,existing.months,existing.amount)!=(oid,pid,months,amount):
            return error("Référence d'encaissement déjà utilisée.",409)
        return JsonResponse({"receipt":receipt_data(existing)})
    if CashReceipt.objects.filter(organization=org,period__isnull=True).exists():
        return error("Un encaissement non activé existe déjà pour cette organisation.",409)
    if not founder_eligible(org):return error("Le dossier du fondateur doit être approuvé et son téléphone vérifié.",409)
    p=Plan.objects.select_for_update().filter(pk=pid,active=True).first()
    if not p:return error("Formule indisponible.",404)
    price=p.monthly_price if months==1 else p.annual_price
    if amount!=price:return error("Le montant doit correspondre au tarif actuel.",409)
    try:
        with transaction.atomic():
            r=CashReceipt.objects.create(request_id=key,organization=org,plan=p,plan_name=p.name,months=months,amount=price,received_by=request.user)
    except IntegrityError:
        return error("Référence d'encaissement déjà utilisée. Vérifiez l'historique.",409)
    event("cash.collected",request.user,r.pk)
    return JsonResponse({"receipt":receipt_data(r)},status=201)

@mutation
def activate(request,data,receipt_id):
    candidate=CashReceipt.objects.filter(pk=receipt_id).first()
    if not candidate:return error("Reçu introuvable.",404)
    owner_id=Organization.objects.values_list("founder_id",flat=True).get(pk=candidate.organization_id)
    founder=User.objects.select_for_update().get(pk=owner_id)
    org=Organization.objects.select_for_update().get(pk=candidate.organization_id)
    org.founder=founder
    r=CashReceipt.objects.select_for_update().get(pk=receipt_id)
    if SubscriptionPeriod.objects.filter(receipt=r).exists():
        return JsonResponse({"receipt":receipt_data(r)})
    if not founder_eligible(org):return error("Le fondateur doit être autorisé et son dossier approuvé.",409)
    now=timezone.now()
    latest=SubscriptionPeriod.objects.filter(organization=org).first()
    start=max(now,latest.ends_at) if latest else now
    SubscriptionPeriod.objects.create(organization=org,receipt=r,starts_at=start,ends_at=add_months(start,r.months),activated_by=request.user)
    event("subscription.activated",request.user,r.pk)
    return JsonResponse({"receipt":receipt_data(r)})

@protected
def overview(request):
    now=timezone.now()
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    active=SubscriptionPeriod.objects.filter(starts_at__lte=now,ends_at__gt=now)
    active_ids=active.values_list("organization_id",flat=True)
    # Paid periods and access eligibility are reported separately.
    paid=active.values("organization_id").distinct().count()
    eligible=0
    for org in Organization.objects.filter(pk__in=active_ids).select_related("founder","founder__security","founder__platform_review").iterator():
        eligible+=int(founder_eligible(org))
    last=SubscriptionPeriod.objects.filter(ends_at__gt=now).exclude(organization_id__in=SubscriptionPeriod.objects.filter(ends_at__gt=now+timedelta(days=7)).values("organization_id"))
    return JsonResponse({"month_cash":CashReceipt.objects.filter(received_at__gte=start,received_at__lte=now).aggregate(total=Sum("amount"))["total"] or 0,
        "total_cash":CashReceipt.objects.aggregate(total=Sum("amount"))["total"] or 0,
        "active":eligible,"blocked":paid-eligible,"pending":CashReceipt.objects.filter(period__isnull=True).count(),
        "expiring":last.values("organization_id").distinct().count(),
        "expired":Organization.objects.filter(subscription_periods__ends_at__lte=now).exclude(pk__in=active_ids).distinct().count()})
