from calendar import monthrange
from django.utils import timezone
from accounts.security import security_state
from .models import SubscriptionPeriod, Trial

def add_months(value, months):
    # Calendar months, not 30-day approximations; clamp at the end of a month.
    year, month = divmod(value.year*12 + value.month-1 + months,12)
    month += 1
    return value.replace(year=year,month=month,day=min(value.day,monthrange(year,month)[1]))

def founder_eligible(org):
    u=org.founder
    state=security_state(u)
    return bool(u.is_active and not u.is_staff and not u.is_superuser and state
        and state.verified_phone==u.username and getattr(getattr(u,"platform_review",None),"status","pending")=="approved")

def paid_periods(org):
    return SubscriptionPeriod.objects.filter(organization=org,receipt__refund__isnull=True)

def entitlement(org, now=None):
    now=now or timezone.now()
    current=paid_periods(org).filter(starts_at__lte=now,ends_at__gt=now).select_related("receipt__plan").first()
    if current:
        return current.receipt.plan, "active"
    trial=Trial.objects.filter(organization=org,converted_at__isnull=True,starts_at__lte=now,ends_at__gt=now).select_related("plan").first()
    if trial:
        return trial.plan, "trial"
    return None,None

def access_data(org, now=None):
    now=now or timezone.now()
    current=paid_periods(org).filter(starts_at__lte=now,ends_at__gt=now).select_related("receipt").first()
    latest=paid_periods(org).select_related("receipt").first()
    trial=Trial.objects.filter(organization=org,converted_at__isnull=True).select_related("plan").first()
    if current:
        return {"access":"active" if founder_eligible(org) else "blocked","plan":current.receipt.plan_name,"ends_at":latest.ends_at.isoformat()}
    if trial and trial.starts_at<=now<trial.ends_at:
        return {"access":"trial" if founder_eligible(org) else "blocked","plan":trial.plan.name,"ends_at":trial.ends_at.isoformat()}
    if latest or trial:
        end=max(x for x in (latest.ends_at if latest else None,trial.ends_at if trial else None) if x is not None)
        return {"access":"expired" if end<=now else "pending","plan":latest.receipt.plan_name if latest else trial.plan.name,"ends_at":end.isoformat()}
    return {"access":"pending","plan":None,"ends_at":None}

def usage(org):
    return {"employees":org.memberships.filter(active=True).exclude(user_id=org.founder_id).count(),"roles":org.roles.count(),"kiosks":org.kiosks.filter(active=True).count()}

def limits(plan):
    return {"employees":plan.max_employees,"roles":plan.max_roles,"kiosks":plan.max_kiosks} if plan else {"employees":None,"roles":None,"kiosks":None}

def capacity_available(org, resource, used=None):
    plan,_=entitlement(org)
    cap=limits(plan)[resource]
    if not plan:
        latest=paid_periods(org).select_related("receipt__plan").first()
        trial=Trial.objects.filter(organization=org,converted_at__isnull=True).select_related("plan").first()
        plan=latest.receipt.plan if latest else trial.plan if trial else None
        cap=limits(plan)[resource]
    return cap is None or (usage(org)[resource] if used is None else used)<cap

def fits_plan(org, plan):
    used=usage(org)
    return all(cap is None or used[k]<=cap for k,cap in limits(plan).items())

def require_capacity(org,resource,used=None):
    from django.core.exceptions import PermissionDenied
    if not capacity_available(org,resource,used):
        raise PermissionDenied("Quota de la formule atteint.")
