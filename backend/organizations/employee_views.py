from django.db.models import Q
from django.http import JsonResponse
from accounts.views import error
from .views import endpoint,serialize_member
from .access import permissions
from .models import Membership,Kiosk,KioskAssignment
from .kiosk_views import page,query,item,professional

def target_member(org,member_id):
    return Membership.objects.filter(organization=org,pk=member_id).exclude(user_id=org.founder_id).select_related("organization","user","role").first()

@endpoint("GET",scoped=True,founder=True,strong=True)
def profile(request,data,org,member,member_id):
    target=target_member(org,member_id)
    if not target:return error("Employé introuvable.",404)
    return JsonResponse({"employee":serialize_member(target,member),
        "permissions":sorted(permissions(target)),
        "joined_at":target.created_at.isoformat(),
        "assigned_count":KioskAssignment.objects.filter(member=target,kiosk__organization=org).count(),
        "can_assign":professional(org) and target.active and target.user.is_active})

@endpoint("GET",scoped=True,founder=True,strong=True)
def kiosks(request,data,org,member,member_id):
    target=target_member(org,member_id)
    if not target:return error("Employé introuvable.",404)
    qs=Kiosk.objects.filter(organization=org)
    q=query(request)
    if q:
        match=Q(name__icontains=q)|Q(location__icontains=q)
        number=q.upper().removeprefix("K-")
        if number.isascii() and number.isdigit() and len(number)<=9:match|=Q(number=int(number))
        qs=qs.filter(match)
    state=request.GET.get("state","all")
    if state=="assigned":qs=qs.filter(assignments__member=target)
    elif state!="all":return error("Filtre invalide.")
    p,meta=page(request,qs)
    ids=set(KioskAssignment.objects.filter(member=target,kiosk__in=p.object_list).values_list("kiosk_id",flat=True))
    return JsonResponse({**meta,"items":[{**item(k,False),"assigned":k.pk in ids} for k in p.object_list]})
