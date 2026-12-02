from datetime import date,timedelta,datetime,time
from zoneinfo import ZoneInfo
from uuid import UUID
from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.utils import timezone
from accounts.models import User
from accounts.views import field,error
from organizations.models import Organization
from organizations.views import endpoint
from platform_admin.views import protected,event,paginate
from platform_admin.final_views import mutation
from .models import Plan,BillingPolicy,Trial,CashReceipt,CashRefund,ExpiryReminder,SubscriptionPeriod
from .service import founder_eligible,paid_periods,access_data,entitlement,usage,limits,fits_plan
from .views import plan_data,receipt_data

@protected
def policy(request):
    p=BillingPolicy.objects.filter(pk=1).first()
    return JsonResponse({"trial_days":p.trial_days if p else 0,"trial_plan":str(p.trial_plan_id) if p and p.trial_plan_id else None})

@mutation
def save_policy(request,data):
    days=data.get("trial_days")
    if type(days) is not int or not 0<=days<=90:return error("Durée de 0 à 90 jours requise.")
    plan=None
    if days:
        plan=Plan.objects.select_for_update().filter(pk=UUID(field(data,"trial_plan",36)),active=True).first()
        if not plan:return error("Choisissez une formule disponible.")
    BillingPolicy.objects.update_or_create(pk=1,defaults={"trial_days":days,"trial_plan":plan})
    event("trial.policy",request.user)
    return JsonResponse({"trial_days":days,"trial_plan":str(plan.pk) if plan else None})

@mutation
def grant_trial(request,data):
    oid=UUID(field(data,"organization_id",36))
    candidate=Organization.objects.filter(pk=oid).first()
    if not candidate:return error("Organisation introuvable.",404)
    founder=User.objects.select_for_update().get(pk=candidate.founder_id)
    org=Organization.objects.select_for_update().get(pk=oid)
    org.founder=founder
    p=BillingPolicy.objects.filter(pk=1).select_related("trial_plan").first()
    if not p or not p.trial_days or not p.trial_plan:return error("Essai gratuit désactivé.",409)
    plan=Plan.objects.select_for_update().get(pk=p.trial_plan_id)
    if not plan.active:return error("Essai gratuit désactivé.",409)
    if Trial.objects.filter(organization=org).exists() or CashReceipt.objects.filter(organization=org).exists():return error("Essai réservé aux nouvelles organisations, une seule fois.",409)
    if not founder_eligible(org) or not fits_plan(org,plan):return error("Dossier non approuvé ou quotas dépassés.",409)
    now=timezone.now()
    t=Trial.objects.create(organization=org,plan=plan,starts_at=now,ends_at=now+timedelta(days=p.trial_days),granted_by=request.user)
    event("trial.granted",request.user,org.pk)
    return JsonResponse({"ends_at":t.ends_at.isoformat()},status=201)

@mutation
def refund(request,data,receipt_id):
    reason=field(data,"reason",240)
    if data.get("cash_returned") is not True:return error("Confirmez la restitution intégrale des espèces.")
    candidate=CashReceipt.objects.filter(pk=receipt_id).first()
    if not candidate:return error("Reçu introuvable.",404)
    owner=Organization.objects.values_list("founder_id",flat=True).get(pk=candidate.organization_id)
    User.objects.select_for_update().get(pk=owner)
    org=Organization.objects.select_for_update().get(pk=candidate.organization_id)
    r=CashReceipt.objects.select_for_update().get(pk=receipt_id)
    if CashRefund.objects.filter(receipt=r).exists():return JsonResponse({"receipt":receipt_data(r)})
    period=SubscriptionPeriod.objects.filter(receipt=r).first()
    if period and (period.ends_at<=timezone.now() or paid_periods(org).exclude(pk=period.pk).filter(ends_at__gt=period.ends_at).exists()):
        return error("Remboursement limité à la dernière période non expirée ou au reçu non activé.",409)
    CashRefund.objects.create(receipt=r,amount=r.amount,reason=reason,refunded_by=request.user)
    event("cash.refunded",request.user,r.pk,reason)
    return JsonResponse({"receipt":receipt_data(r)})

@protected
def report(request):
    zone=ZoneInfo("Africa/Bamako")
    today=timezone.localdate(timezone=zone)
    try:
        start=date.fromisoformat(request.GET.get("start",today.replace(day=1).isoformat()))
        end=date.fromisoformat(request.GET.get("end",today.isoformat()))
        if not 0<=(end-start).days<=365 or end>today:raise ValueError()
    except ValueError:return error("Période invalide (366 jours maximum, sans date future).")
    lo=datetime.combine(start,time.min,tzinfo=zone)
    hi=datetime.combine(end+timedelta(days=1),time.min,tzinfo=zone)
    rows={}
    for model,key,field_name in ((CashReceipt,"gross","received_at"),(CashRefund,"refunds","refunded_at")):
        qs=model.objects.filter(**{field_name+"__gte":lo,field_name+"__lt":hi}).annotate(day=TruncDate(field_name,tzinfo=zone)).values("day").annotate(total=Sum("amount")).order_by("day")
        for item in qs:
            row=rows.setdefault(item["day"].isoformat(),{"date":item["day"].isoformat(),"gross":0,"refunds":0})
            row[key]=item["total"]
    items=sorted(rows.values(),key=lambda x:x["date"])
    gross=sum(x["gross"] for x in items)
    refunds=sum(x["refunds"] for x in items)
    return JsonResponse({"start":start.isoformat(),"end":end.isoformat(),"gross":gross,"refunds":refunds,"net":gross-refunds,"items":[{**x,"net":x["gross"]-x["refunds"]} for x in items]})

@endpoint("GET",scoped=True,founder=True)
def client_billing(request,data,org,member):
    plan,_=entitlement(org)
    p=BillingPolicy.objects.filter(pk=1).first()
    return JsonResponse({"subscription":access_data(org),"usage":usage(org),"limits":limits(plan),"plans":[plan_data(x) for x in Plan.objects.filter(active=True,trial_only=False).order_by("name")],"trial_days":p.trial_days if p else 0,"trial_used":Trial.objects.filter(organization=org).exists(),"reminders":[{"kind":r.kind,"ends_at":r.ends_at.isoformat()} for r in ExpiryReminder.objects.filter(organization=org).order_by("-created_at")[:10]]})

@endpoint("GET",scoped=True,founder=True)
def client_receipts(request,data,org,member):
    qs=CashReceipt.objects.filter(organization=org).select_related("organization","period","refund","received_by")
    query=request.GET.get("q","").strip()
    if query:qs=qs.filter(reference__icontains=query)
    return paginate(request,qs,receipt_data)

@endpoint("GET",scoped=True,founder=True)
def client_receipt(request,data,org,member,receipt_id):
    r=CashReceipt.objects.filter(organization=org,pk=receipt_id).select_related("organization","period","refund","received_by").first()
    return JsonResponse({"receipt":receipt_data(r)}) if r else error("Reçu introuvable.",404)
