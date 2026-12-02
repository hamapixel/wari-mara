from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from accounts.identity import normalize_phone
from accounts.views import error,field
from .access import is_founder,privileged,require_kiosk_access
from .models import MobileMoneyAccount,OrganizationEvent
from .views import endpoint

def account_data(row):
    return {"id":str(row.pk),"operator":row.operator,"name":row.get_operator_display(),
            "phone":row.phone,"initial_balance":row.initial_balance,
            "created_at":row.created_at.isoformat()}

def guard(request,org,member,kiosk_id):
    if is_founder(member) and not privileged(request):
        raise PermissionDenied("Double authentification requise.")
    return require_kiosk_access(request,org.pk,kiosk_id,"cash.read")[1]

@endpoint("GET",scoped=True,permission="kiosks.read")
def index(request,data,org,member,kiosk_id):
    try:
        kiosk=guard(request,org,member,kiosk_id)
    except PermissionDenied:
        return error("Accès aux soldes de ce kiosque refusé.",403)
    rows=list(MobileMoneyAccount.objects.filter(kiosk=kiosk))
    return JsonResponse({"accounts":[account_data(row) for row in rows],
        "total_initial":sum(row.initial_balance for row in rows),
        "can_create":is_founder(member) and privileged(request),
        "operators":[{"id":value,"name":label} for value,label in MobileMoneyAccount.Operator.choices]})

@endpoint("POST",scoped=True,founder=True,strong=True)
def create(request,data,org,member,kiosk_id):
    # endpoint holds user and organization row locks; quota and access are rechecked here.
    try:
        kiosk=guard(request,org,member,kiosk_id)
    except PermissionDenied:
        return error("Kiosque actif et abonnement ou essai actif requis.",403)
    operator=field(data,"operator",12)
    if operator not in MobileMoneyAccount.Operator.values:
        return error("Opérateur invalide.")
    phone=normalize_phone(field(data,"phone",40))
    amount=data.get("initial_balance")
    if type(amount) is not int or not 0<=amount<=999999999999:
        return error("Saisissez un montant entier en FCFA, positif ou nul.")
    if MobileMoneyAccount.objects.filter(kiosk=kiosk,operator=operator).exists():
        return error("Un compte existe déjà pour cet opérateur dans ce kiosque.",409)
    if MobileMoneyAccount.objects.filter(kiosk__organization=org,operator=operator,phone=phone).exists():
        return error("Ce numéro est déjà utilisé pour cet opérateur dans votre organisation.",409)
    row=MobileMoneyAccount.objects.create(kiosk=kiosk,operator=operator,phone=phone,initial_balance=amount,created_by=request.user)
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="mobile_account.created",target=row.pk,kiosk_context=kiosk.pk)
    return JsonResponse({"account":account_data(row)},status=201)
