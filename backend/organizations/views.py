import hashlib
import secrets
from datetime import timedelta
from functools import wraps
from uuid import UUID
from django.db import IntegrityError, transaction
from django.db.models import Q, Value
from django.db.models.functions import Concat
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from accounts.models import User
from accounts.security import security_state, has_mfa_session
from accounts.identity import normalize_phone
from accounts.views import account_data, error, field, payload, rate_response
from .access import CATALOG, is_founder, permissions, privileged, verified, managed_ready, managed_account
from .models import Organization, Role, Membership, Invitation, OrganizationEvent

def endpoint(method, scoped=False, permission=None, founder=False, strong=False, write_action="org-write", financial_write=False):
    if financial_write and (method != "POST" or not scoped or not permission or founder or strong):
        raise ValueError("Invalid financial endpoint configuration")
    def decorate(fn):
        @never_cache
        @csrf_protect
        @require_http_methods([method])
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if account_data(request.user) is None:
                return error("Connectez-vous.",401)
            if managed_account(request.user) and not managed_ready(request.user):return error("Changez votre mot de passe provisoire.",403)
            state = security_state(request.user)
            if state and state.totp_nonce and not has_mfa_session(request,state):
                return error("Reconnectez-vous avec votre code de sécurité.",401)
            if method == "POST":
                limited = rate_response(request,write_action,str(request.user.pk))
                if limited is not None:
                    if limited.status_code == 429:
                        response = error("Limite temporaire d’actions atteinte. Vos informations sont conservées dans le formulaire. Réessayez dans quelques minutes.",429)
                        response["Retry-After"] = limited["Retry-After"]
                        return response
                    return limited
            try:
                with transaction.atomic():
                    # Serialize mutations and permission changes within each tenant.
                    # Lock user first, then organization; never lock other users here.
                    if method == "POST":
                        user = User.objects.select_for_update().get(pk=request.user.pk)
                        if not user.is_active or user.is_staff or user.is_superuser or user.password != request.user.password or user.session_generation != request.user.session_generation:
                            return error("Reconnectez-vous.",401)
                        request.user = user
                        if managed_account(user):
                            if not financial_write:return error("Action administrative interdite.",403)
                            if not managed_ready(user):return error("Accès employé non autorisé.",403)
                        state = security_state(user)
                        if state and state.totp_nonce and not has_mfa_session(request,state):
                            return error("Reconnectez-vous.",401)
                    if strong and not privileged(request):
                        return error("Téléphone vérifié et double authentification requis.",403)
                    if scoped:
                        oid = kwargs.pop("org_id")
                        qs = Organization.objects
                        if method == "POST":
                            qs = qs.select_for_update(of=('self',))
                        org = qs.filter(pk=oid,memberships__user=request.user,memberships__active=True).first()
                        if not org:
                            return error("Organisation introuvable.",404)
                        member = Membership.objects.select_related("organization","role").filter(organization=org,user=request.user,active=True).first()
                        if not member:
                            return error("Organisation introuvable.",404)
                        if founder and not is_founder(member):
                            return error("Action réservée au fondateur.",403)
                        if permission and permission not in permissions(member):
                            return error("Permission insuffisante.",403)
                        kwargs.update(org=org,member=member)
                    data = payload(request) if method == "POST" else {}
                    return fn(request,data,**kwargs)
            except (ValueError, TypeError):
                return error("Informations invalides.")
            except IntegrityError:
                return error("Cette opération entre en conflit avec un enregistrement existant.",409)
        return wrapped
    return decorate

def org_data(member):
    org = member.organization
    from subscriptions.service import access_data
    return {"id":str(org.pk),"name":org.name,"kind":org.kind,"founder":is_founder(member),"permissions":sorted(permissions(member)),**access_data(org)}

def role_data(role):
    return {"id":str(role.pk),"name":role.name,"permissions":sorted(set(role.permissions) & set(CATALOG))}

def record(org,user,action,target):
    OrganizationEvent.objects.create(organization=org,actor=user,action=action,target=target)

def role_for(org,value):
    return Role.objects.filter(organization=org,pk=UUID(value)).first()

def invitation_data(inv):
    return {"id":str(inv.pk),"phone":inv.phone,"role_id":str(inv.role_id),"expires_at":inv.expires_at.isoformat(),"consumed":inv.consumed}

@endpoint("GET")
def index(request,data):
    members = Membership.objects.select_related("organization","role").filter(user=request.user,active=True).order_by("organization__name","id")
    return JsonResponse({"organizations":[org_data(m) for m in members],"catalog":CATALOG,"strong":privileged(request),"verified":verified(request),"managed_employee":managed_account(request.user)})

def serialize_member(m, viewer):
    return {"id":str(m.pk),"reference":m.reference,"name":f"{m.user.first_name} {m.user.last_name}".strip(),
            "phone":(m.user.account_profile.contact_phone if managed_account(m.user) else m.user.username) if is_founder(viewer) else None,
            "employee_login":m.user.username if is_founder(viewer) and managed_account(m.user) else None,
            "role_id":str(m.role_id) if m.role_id and m.role.organization_id == m.organization_id else None,
            "founder":is_founder(m),"active":m.active,"account_active":m.user.is_active}

def team_reader(request,org):
    from subscriptions.service import access_data
    return privileged(request) or (managed_ready(request.user) and access_data(org)["access"] in ("active","trial"))

def member_page(request, org, viewer):
    query = request.GET.get("q", "").strip()
    if len(query) > 120:
        raise ValueError("Recherche trop longue.")
    raw_page = request.GET.get("page", "1")
    if not raw_page.isascii() or not raw_page.isdigit() or len(raw_page) > 8 or int(raw_page) < 1:
        raise ValueError("Page invalide.")
    qs = Membership.objects.select_related("user","organization","role").filter(organization=org).order_by("created_at","id")
    if query:
        qs = qs.annotate(full_name=Concat("user__first_name",Value(" "),"user__last_name"))
        match = Q(full_name__icontains=query) | Q(role__organization=org,role__name__icontains=query)
        number=query.upper().removeprefix("EMP-")
        if number.isascii() and number.isdigit() and len(number)<=9 and query.upper().startswith("EMP-"):match |= Q(number=int(number))
        if is_founder(viewer):
            # A non-founder cannot infer hidden phone numbers through search.
            digits = query.replace(" ","").replace("-","").replace(".","")
            match |= Q(user__username__icontains=digits or query)|Q(user__account_profile__contact_phone__icontains=digits or query)
        qs = qs.filter(match)
    paginator = Paginator(qs,10)
    page = paginator.get_page(int(raw_page))
    return {"members":[serialize_member(m,viewer) for m in page.object_list],
            "page":page.number,"pages":paginator.num_pages,"total":paginator.count,"page_size":10}

@endpoint("GET",scoped=True,permission="team.read")
def list_members(request,data,org,member):
    if not team_reader(request,org):return error("Accès sécurisé requis.",403)
    return JsonResponse(member_page(request,org,member))

@endpoint("GET",scoped=True)
def detail(request,data,org,member):
    result = {"organization":org_data(member),"roles":[],"members":[],"invitations":[],"events":[]}
    if team_reader(request,org) and "team.read" in permissions(member):
        first_page = member_page(request,org,member)
        result["members"] = first_page["members"]
        result["member_page"] = {key:value for key,value in first_page.items() if key != "members"}
        result["roles"] = [role_data(r) for r in Role.objects.filter(organization=org).order_by("name","id")]
    if privileged(request) and is_founder(member):
        result["invitations"] = [invitation_data(i) for i in Invitation.objects.filter(organization=org,consumed=False,expires_at__gt=timezone.now()).order_by("-created_at")[:100]]
        result["events"] = [{"action":e.action,"target":str(e.target),"date":e.created_at.isoformat()} for e in OrganizationEvent.objects.filter(organization=org).order_by("-created_at")[:20]]
    return JsonResponse(result)

@endpoint("POST",scoped=True,founder=True,strong=True)
def create_role(request,data,org,member):
    return save_role(request,data,org,None)

def save_role(request,data,org,role):
    name = field(data,"name",80)
    allowed = data.get("permissions")
    if not isinstance(allowed,list) or any(not isinstance(v,str) or v not in CATALOG for v in allowed):
        return error("Permissions invalides.")
    if role is None:
        if Role.objects.filter(organization=org).count() >= 100:
            return error("Limite technique de rôles atteinte.",409)
        from subscriptions.service import capacity_available
        if not capacity_available(org,"roles"):return error("Quota de rôles atteint.",409)
        role = Role.objects.create(organization=org,name=name,permissions=sorted(set(allowed)))
        action = "role.created"
    else:
        role.name=name
        role.permissions=sorted(set(allowed))
        role.save(update_fields=["name","permissions"])
        action="role.updated"
    record(org,request.user,action,role.pk)
    return JsonResponse({"role":role_data(role)})

@endpoint("POST",scoped=True,founder=True,strong=True)
def update_role(request,data,org,member,role_id):
    role = Role.objects.filter(organization=org,pk=role_id).first()
    if not role:
        return error("Rôle introuvable.",404)
    return save_role(request,data,org,role)

@endpoint("POST",scoped=True,founder=True,strong=True)
def invite(request,data,org,member):
    phone=normalize_phone(field(data,"phone",40))
    role=role_for(org,field(data,"role_id",36))
    if not role:
        return error("Rôle introuvable.",404)
    if phone == request.user.username:
        return error("Vous êtes déjà le fondateur.",409)
    if Membership.objects.filter(organization=org,user__username=phone).exists():
        return error("Cet employé appartient déjà à votre équipe.",409)
    from subscriptions.service import capacity_available
    if not capacity_available(org,"employees"):return error("Quota d’employés atteint.",409)
    if Invitation.objects.filter(organization=org,consumed=False,expires_at__gt=timezone.now()).count() >= 100:
        return error("Limite d’invitations en attente atteinte.",409)
    Invitation.objects.filter(organization=org,phone=phone,consumed=False).update(consumed=True)
    token=secrets.token_urlsafe(32)
    inv=Invitation.objects.create(organization=org,role=role,phone=phone,digest=hashlib.sha256(token.encode()).hexdigest(),expires_at=timezone.now()+timedelta(days=2))
    record(org,request.user,"invitation.created",inv.pk)
    return JsonResponse({"invitation":invitation_data(inv),"token":token},status=201)

@endpoint("POST",scoped=True,founder=True,strong=True)
def cancel_invite(request,data,org,member,invitation_id):
    inv=Invitation.objects.filter(organization=org,pk=invitation_id,consumed=False).first()
    if not inv:
        return error("Invitation introuvable.",404)
    inv.consumed=True
    inv.save(update_fields=["consumed"])
    record(org,request.user,"invitation.cancelled",inv.pk)
    return JsonResponse({"ok":True})

@endpoint("POST")
def accept(request,data):
    if not verified(request):
        return error("Vérifiez d'abord votre téléphone.",403)
    token=field(data,"token",100)
    digest=hashlib.sha256(token.encode()).hexdigest()
    candidate=Invitation.objects.filter(digest=digest,phone=request.user.username,consumed=False,expires_at__gt=timezone.now()).first()
    if not candidate:
        return error("Invitation invalide ou expirée.",404)
    org=Organization.objects.select_for_update().get(pk=candidate.organization_id)
    inv=Invitation.objects.filter(pk=candidate.pk,organization=org,phone=request.user.username,consumed=False,expires_at__gt=timezone.now()).first()
    if not inv or inv.role.organization_id != org.pk:
        return error("Invitation invalide ou expirée.",404)
    if Membership.objects.filter(organization=org,user=request.user).exists():
        return error("Compte déjà associé. Contactez le fondateur.",409)
    from subscriptions.service import capacity_available
    if not capacity_available(org,"employees"):return error("Quota d’employés atteint.",409)
    m=Membership.objects.create(organization=org,user=request.user,role=inv.role)
    inv.consumed=True
    inv.save(update_fields=["consumed"])
    record(org,request.user,"invitation.accepted",m.pk)
    return JsonResponse({"organization":org_data(Membership.objects.select_related("organization","role").get(pk=m.pk))})

@endpoint("POST",scoped=True,founder=True,strong=True)
def update_member(request,data,org,member,member_id):
    target=Membership.objects.filter(organization=org,pk=member_id).first()
    if not target:
        return error("Membre introuvable.",404)
    if target.user_id == org.founder_id:
        return error("Le fondateur ne peut pas être modifié.",403)
    active=data.get("active")
    if type(active) is not bool:
        return error("Statut invalide.")
    role=role_for(org,field(data,"role_id",36))
    if not role:
        return error("Rôle introuvable.",404)
    if active and not target.active:
        from subscriptions.service import capacity_available
        if not capacity_available(org,"employees"):return error("Quota d’employés atteint.",409)
    target.active=active
    target.role=role
    target.save(update_fields=["active","role"])
    record(org,request.user,"member.updated",target.pk)
    return JsonResponse({"ok":True})
