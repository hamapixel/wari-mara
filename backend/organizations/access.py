"""Tenant boundary. Financial permissions are definitions only in P03."""
from django.core.exceptions import PermissionDenied
from accounts.security import security_state, has_mfa_session
from .models import Organization, Membership

CATALOG = {
    "team.read": "Consulter les employés",
    "cash.read": "Consulter les soldes",
    "cash.open": "Ouvrir une caisse",
    "cash.close": "Clôturer une caisse",
    "deposit.create": "Enregistrer un dépôt",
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
def create_foundation(user, profile):
    org, _ = Organization.objects.get_or_create(founder=user, defaults={"name":profile.activity_name,"kind":profile.kind})
    Membership.objects.get_or_create(organization=org, user=user)
    return org

def is_founder(member):
    return member.user_id == member.organization.founder_id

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
    # P05 must replace this barrier with a server-side entitlement check.
    # Never use role permissions alone to authorize financial operations.
    raise PermissionDenied("Abonnement professionnel non activé.")
