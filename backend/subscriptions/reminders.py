from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from organizations.models import Organization
from platform_admin.models import PlatformEvent
from .models import ExpiryReminder
from .service import access_data

def generate_reminders(now=None):
    now=now or timezone.now()
    count=0
    for oid in Organization.objects.values_list("pk",flat=True).iterator(chunk_size=200):
        with transaction.atomic():
            org=Organization.objects.select_for_update().get(pk=oid)
            info=access_data(org,now)
            if not info["ends_at"]:continue
            from datetime import datetime
            end=datetime.fromisoformat(info["ends_at"])
            if end<=now:kind="expired"
            elif end<=now+timedelta(days=1):kind="day1"
            elif end<=now+timedelta(days=7):kind="day7"
            else:continue
            _,created=ExpiryReminder.objects.get_or_create(organization=org,ends_at=end,kind=kind)
            if created:
                PlatformEvent.objects.create(action="subscription."+kind,target=org.pk,reason=org.name)
                count+=1
    return count
