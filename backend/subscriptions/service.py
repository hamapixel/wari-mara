from calendar import monthrange
from django.utils import timezone
from accounts.security import security_state
from .models import SubscriptionPeriod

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

def access_data(org, now=None):
    now=now or timezone.now()
    current=SubscriptionPeriod.objects.filter(organization=org,starts_at__lte=now,ends_at__gt=now).select_related("receipt").first()
    latest=SubscriptionPeriod.objects.filter(organization=org).select_related("receipt").first()
    status="pending"
    if current:
        status="active" if founder_eligible(org) else "blocked"
    elif latest and latest.ends_at<=now:
        status="expired"
    return {"access":status,"plan":current.receipt.plan_name if current else latest.receipt.plan_name if latest else None,
            "ends_at":latest.ends_at.isoformat() if latest else None}
