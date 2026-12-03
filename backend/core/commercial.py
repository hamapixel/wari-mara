from django.http import JsonResponse
from django.views.decorators.http import require_GET
from subscriptions.models import Plan, BillingPolicy

@require_GET
def public_plans(request):
    rows = Plan.objects.filter(active=True, trial_only=False).order_by("monthly_price", "name")
    plans = list(rows.values("name", "monthly_price", "annual_price", "max_kiosks", "max_employees"))
    policy = BillingPolicy.objects.filter(pk=1, trial_plan__active=True).first()
    return JsonResponse({"plans": plans, "trial_days": policy.trial_days if policy else 0})
