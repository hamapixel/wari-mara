from django.db.models import Max,Q
from django.core.paginator import Paginator
from django.http import JsonResponse
from accounts.views import error,field
from .views import endpoint,record
from .access import is_founder,permissions,verified,managed_ready,managed_account
from .models import Kiosk,KioskAssignment,Membership,OrganizationEvent,CashSession
from subscriptions.service import access_data,capacity_available,entitlement,limits

def visible(org,member):
    qs=Kiosk.objects.filter(organization=org)
    if is_founder(member):return qs
    if "kiosks.read" not in permissions(member):return qs.none()
    return qs.filter(active=True,assignments__member=member,assignments__member__organization=org)

def professional(org):
    return access_data(org)["access"] in ("active","trial")

def item(k,owner):
    result={"id":str(k.pk),"reference":k.reference,"name":k.name,"location":k.location,"active":k.active}
    if owner:
        result["employees"]=k.assignments.filter(member__organization=k.organization,member__active=True,member__user__is_active=True).count()
    return result

def page(request,qs):
    raw=request.GET.get("page","1")
    if not raw.isascii() or not raw.isdigit() or len(raw)>8 or int(raw)<1:raise ValueError()
    p=Paginator(qs,12).get_page(int(raw))
    return p,{"page":p.number,"pages":p.paginator.num_pages,"total":p.paginator.count}

def query(request):
    q=request.GET.get("q","").strip()
    if len(q)>120:raise ValueError()
    return q

@endpoint("GET",scoped=True,permission="kiosks.read")
def index(request,data,org,member):
    if not verified(request) and not (managed_ready(request.user) and not is_founder(member)):return error("Vérifiez votre téléphone.",403)
    if managed_account(request.user) and not professional(org):return error("Abonnement professionnel non actif.",403)
    owner=is_founder(member)
    qs=visible(org,member)
    counts={"active":qs.filter(active=True).count(),"closed":qs.filter(active=False).count()}
    q=query(request)
    if q:
        match=Q(name__icontains=q)|Q(location__icontains=q)
        number=q.upper().removeprefix("K-")
        if number.isascii() and number.isdigit() and len(number)<=9:match|=Q(number=int(number))
        qs=qs.filter(match)
    state=request.GET.get("state","all")
    if state not in ("all","active","closed"):return error("Filtre invalide.")
    if state!="all":qs=qs.filter(active=state=="active")
    p,meta=page(request,qs)
    plan,_=entitlement(org)
    return JsonResponse({**meta,"items":[item(k,owner) for k in p.object_list],**counts,
        "limit":limits(plan)["kiosks"] if owner else None,"can_create":owner and professional(org) and capacity_available(org,"kiosks")})

@endpoint("GET",scoped=True,permission="kiosks.read")
def detail(request,data,org,member,kiosk_id):
    if not verified(request) and not (managed_ready(request.user) and not is_founder(member)):return error("Vérifiez votre téléphone.",403)
    if managed_account(request.user) and not professional(org):return error("Abonnement professionnel non actif.",403)
    k=visible(org,member).filter(pk=kiosk_id).first()
    if not k:return error("Kiosque introuvable.",404)
    return JsonResponse({"kiosk":item(k,is_founder(member))})

def fields(data):
    name=field(data,"name",120)
    location=data.get("location","")
    if not isinstance(location,str) or len(location.strip())>180:raise ValueError()
    return name,location.strip()

@endpoint("POST",scoped=True,founder=True,strong=True)
def create(request,data,org,member):
    if not professional(org):return error("Abonnement ou essai actif requis.",409)
    if not capacity_available(org,"kiosks"):return error("Quota de kiosques atteint.",409)
    name,location=fields(data)
    number=(Kiosk.objects.filter(organization=org).aggregate(n=Max("number"))["n"] or 0)+1
    k=Kiosk.objects.create(organization=org,number=number,name=name,location=location)
    record(org,request.user,"kiosk.created",k.pk)
    return JsonResponse({"kiosk":item(k,True)},status=201)

@endpoint("POST",scoped=True,founder=True,strong=True)
def update(request,data,org,member,kiosk_id):
    k=Kiosk.objects.filter(organization=org,pk=kiosk_id).first()
    if not k:return error("Kiosque introuvable.",404)
    name,location=fields(data)
    active=data.get("active")
    if type(active) is not bool:return error("Statut invalide.")
    if not active and CashSession.objects.filter(kiosk=k,closed_at__isnull=True).exists():
        return error("Clôturez la caisse ouverte avant de fermer ce kiosque.",409)
    if active and not k.active:
        if not professional(org):return error("Abonnement ou essai actif requis.",409)
        if not capacity_available(org,"kiosks"):return error("Quota de kiosques atteint.",409)
    k.name,k.location,k.active=name,location,active
    k.save(update_fields=["name","location","active"])
    record(org,request.user,"kiosk.updated",k.pk)
    return JsonResponse({"kiosk":item(k,True)})

@endpoint("GET",scoped=True,founder=True,strong=True)
def assignments(request,data,org,member,kiosk_id):
    k=Kiosk.objects.filter(organization=org,pk=kiosk_id).first()
    if not k:return error("Kiosque introuvable.",404)
    qs=Membership.objects.filter(organization=org).exclude(user_id=org.founder_id).select_related("user","role").order_by("created_at","id")
    q=query(request)
    if q:qs=qs.filter(Q(user__first_name__icontains=q)|Q(user__last_name__icontains=q)|Q(user__username__icontains=q.replace(" ","")))
    p,meta=page(request,qs)
    ids=set(KioskAssignment.objects.filter(kiosk=k,member__in=p.object_list).values_list("member_id",flat=True))
    return JsonResponse({**meta,"items":[{"id":str(m.pk),"reference":m.reference,"name":m.user.get_full_name() or m.user.username,"phone":m.user.account_profile.contact_phone if managed_account(m.user) else m.user.username,"active":m.active and m.user.is_active,"role":m.role.name if m.role_id and m.role.organization_id==org.pk else None,"assigned":m.pk in ids} for m in p.object_list]})

@endpoint("POST",scoped=True,founder=True,strong=True)
def assign(request,data,org,member,kiosk_id,member_id):
    k=Kiosk.objects.filter(organization=org,pk=kiosk_id).first()
    m=Membership.objects.filter(organization=org,pk=member_id).exclude(user_id=org.founder_id).select_related("user").first()
    if not k or not m:return error("Kiosque ou employé introuvable.",404)
    assigned=data.get("assigned")
    if type(assigned) is not bool:return error("Affectation invalide.")
    if assigned:
        if not professional(org) or not k.active or not m.active or not m.user.is_active:return error("Kiosque, employé et abonnement actifs requis.",409)
        _,changed=KioskAssignment.objects.get_or_create(kiosk=k,member=m)
    else:
        changed,_=KioskAssignment.objects.filter(kiosk=k,member=m).delete()
    if changed:OrganizationEvent.objects.create(organization=org,actor=request.user,action="kiosk.assigned" if assigned else "kiosk.unassigned",target=m.pk,kiosk_context=k.pk)
    return JsonResponse({"ok":True,"assigned":assigned})
