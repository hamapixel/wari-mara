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


from datetime import timedelta
from uuid import UUID
import secrets
from django.utils import timezone
from accounts.models import User,AccountProfile
from accounts.identity import normalize_phone
from accounts.views import field
from .views import role_for,record
from .models import Invitation,OrganizationEvent
from subscriptions.service import capacity_available

def temporary_password(user,profile):
    password=secrets.token_urlsafe(18)
    user.set_password(password)
    user.save(update_fields=["password"])
    profile.temporary_until=timezone.now()+timedelta(hours=48)
    profile.save(update_fields=["temporary_until"])
    return password

@endpoint("POST",scoped=True,founder=True,strong=True,write_action="org-employee-create")
def create_employee(request,data,org,member):
    if not professional(org):return error("Abonnement ou essai actif requis.",409)
    if not capacity_available(org,"employees"):return error("Quota d’employés atteint.",409)
    first=field(data,"first_name",150)
    last=field(data,"last_name",150)
    phone=normalize_phone(field(data,"phone",40))
    role=role_for(org,field(data,"role_id",36))
    if not role:return error("Rôle introuvable.",404)
    kiosk=Kiosk.objects.filter(organization=org,pk=UUID(field(data,"kiosk_id",36)),active=True).first()
    if not kiosk:return error("Kiosque actif introuvable.",404)
    if Membership.objects.filter(organization=org).filter(Q(user__username=phone)|Q(user__account_profile__kind="employee",user__account_profile__contact_phone=phone)).exists():
        return error("Ce téléphone est déjà associé à un employé de votre entreprise.",409)
    user=User(username="WM-"+secrets.token_hex(5).upper(),first_name=first,last_name=last)
    user.set_unusable_password()
    user.save(force_insert=True)
    p=AccountProfile.objects.create(user=user,activity_name=org.name,kind="employee",contact_phone=phone)
    password=temporary_password(user,p)
    target=Membership.objects.create(organization=org,user=user,role=role)
    KioskAssignment.objects.create(kiosk=kiosk,member=target)
    Invitation.objects.filter(organization=org,phone=phone,consumed=False).update(consumed=True)
    record(org,request.user,"employee.created",target.pk)
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="kiosk.assigned",target=target.pk,kiosk_context=kiosk.pk)
    return JsonResponse({"employee":serialize_member(target,member),"login":user.username,"temporary_password":password},status=201)

@endpoint("POST",scoped=True,founder=True,strong=True,write_action="org-employee-reset")
def reset_employee(request,data,org,member,member_id):
    target=target_member(org,member_id)
    if not target or not target.active:return error("Employé actif introuvable.",404)
    user=User.objects.select_for_update().get(pk=target.user_id)
    p=AccountProfile.objects.select_for_update().filter(user=user,kind="employee").first()
    if not p or not user.is_active or user.is_staff or user.is_superuser:return error("Compte professionnel indisponible.",409)
    password=temporary_password(user,p)
    record(org,request.user,"employee.password_reset",target.pk)
    return JsonResponse({"login":user.username,"temporary_password":password})
