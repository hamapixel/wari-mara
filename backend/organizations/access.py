"""Tenant boundary. Financial permissions are definitions only in P03."""
from django.core.exceptions import PermissionDenied
from accounts.security import security_state, has_mfa_session
from .models import Organization, Membership

CATALOG = {
    "kiosks.read": "Consulter les kiosques affectés",
    "team.read": "Consulter les employés",
    "cash.read": "Consulter les soldes",
    "cash.open": "Ouvrir une caisse",
    "cash.close": "Clôturer une caisse",
    "cash.move": "Enregistrer une entrée ou sortie d’espèces",
    "deposit.create": "Enregistrer un dépôt",
    "debt.collect": "Encaisser les dettes clients",
    "funding.receive": "Confirmer les fonds reçus du patron",
    "withdrawal.create": "Enregistrer un retrait",
    "expense.create": "Enregistrer une dépense",
    "commission.create": "Enregistrer une commission",
    "transfer.create": "Effectuer un transfert",
    "replenishment.create": "Réapprovisionner",
    "reports.read": "Consulter les rapports",
    "reports.export": "Exporter les rapports",
    "reconciliation.approve": "Valider un écart",
    "transaction.reverse": "Contrepasser une opération",
}
FOUNDER_ONLY = {"team.manage", "roles.manage"}
def managed_account(user):
    return getattr(getattr(user,"account_profile",None),"kind",None)=="employee"

def managed_ready(user):
    return managed_account(user) and user.account_profile.temporary_until is None and user.is_active

def create_foundation(user, profile):
    org, _ = Organization.objects.get_or_create(founder=user, defaults={"name":profile.activity_name,"kind":profile.kind})
    Membership.objects.get_or_create(organization=org, user=user)
    return org

def is_founder(member):
    return member.user_id == member.organization.founder_id and not managed_account(member.user)

def permissions(member):
    if not member.active:
        return set()
    if is_founder(member):
        return set(CATALOG) | FOUNDER_ONLY
    if not member.role_id or member.role.organization_id != member.organization_id:
        return set()
    values = member.role.permissions
    if not isinstance(values, list) or any(not isinstance(v,str) for v in values):
        return set()
    return set(values) & set(CATALOG)

def verified(request):
    state = security_state(request.user)
    return bool(state and state.verified_phone == request.user.username)

def privileged(request):
    state = security_state(request.user)
    return bool(state and state.verified_phone == request.user.username and has_mfa_session(request,state))

def require_financial_access(request, organization_id, permission):
    from subscriptions.service import access_data
    if not request or not request.user.is_authenticated or request.user.is_staff or request.user.is_superuser or not request.user.is_active:
        raise PermissionDenied("Accès professionnel refusé.")
    member=Membership.objects.select_related("organization","organization__founder","role").filter(organization_id=organization_id,user=request.user,active=True).first()
    if not member or permission not in permissions(member) or permission not in CATALOG:
        raise PermissionDenied("Permission insuffisante.")
    state=security_state(request.user)
    managed=managed_account(request.user)
    if managed and (not managed_ready(request.user) or is_founder(member)):
        raise PermissionDenied("Accès employé non autorisé.")
    if not managed and (not state or state.verified_phone!=request.user.username or (state.totp_nonce and not has_mfa_session(request,state))):
        raise PermissionDenied("Vérification de sécurité requise.")
    if access_data(member.organization)["access"] not in ("active","trial"):
        raise PermissionDenied("Abonnement professionnel non actif.")
    return member

def require_kiosk_access(request, organization_id, kiosk_id, permission):
    """Mandatory guard for future kiosk-specific financial endpoints.

    Call inside a transaction with user then organization locked for writes.
    Never use a client-selected kiosk identifier without this check.
    """
    from .models import Kiosk
    member = require_financial_access(request,organization_id,permission)
    qs = Kiosk.objects.filter(pk=kiosk_id,organization_id=organization_id,active=True)
    if not is_founder(member):
        qs = qs.filter(assignments__member=member,assignments__member__organization_id=organization_id)
    kiosk = qs.first()
    if not kiosk:
        raise PermissionDenied("Kiosque non autorisé.")
    return member,kiosk
