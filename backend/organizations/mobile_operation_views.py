import re
from uuid import UUID
from django.core.exceptions import PermissionDenied
from django.db.models import Max
from django.http import JsonResponse
from accounts.views import error,field
from .access import is_founder,permissions
from .cash_views import guard, business_day, totals, name, valid_version, note
from .mobile_ledger import deltas, next_balances, electronic_balance
from .models import CashSession,CashEntry,MobileMoneyAccount,MobileOperation,OrganizationEvent
from .kiosk_views import page
from .views import endpoint

def item(row):
    return {"id":str(row.pk),"reference":row.reference,"account_id":str(row.account_id),
            "account_reference":row.account.reference,"operator":row.account.operator,
            "session_id":str(row.session_id),"kind":row.kind,"amount":row.amount,
            "operator_reference":row.operator_reference,"reason":row.reason,"actor":name(row.actor),
            "cash_delta":row.cash_delta,"electronic_delta":row.electronic_delta,
            "cash_before":row.cash_before,"cash_after":row.cash_after,
            "electronic_before":row.electronic_before,"electronic_after":row.electronic_after,
            "reverses":str(row.reverses_id) if row.reverses_id else None,
            "reversed":hasattr(row,"reversal"),"date":row.created_at.isoformat()}

def request_uuid(data,key):
    return UUID(field(data,key,36))

def post_operation(request,data,org,member,kiosk_id,kind,permission,operation_id=None):
    try:k=guard(request,org,member,kiosk_id,permission,True)
    except PermissionDenied:return error("Opération non autorisée.",403)
    if kind=="reversal" and not is_founder(member):return error("Contrepassation réservée au fondateur sécurisé.",403)
    session_id=request_uuid(data,"session_id")
    session=CashSession.objects.filter(kiosk=k,pk=session_id).first()
    if not session:return error("Caisse introuvable.",404)
    if session.opened_by_id!=request.user.pk and not is_founder(member):return error("Caisse ouverte par un autre agent.",403)
    request_id=request_uuid(data,"request_id")
    if MobileOperation.objects.filter(session=session,request_id=request_id).exists():
        return error("Cette demande est déjà enregistrée. Consultez le journal.",409)
    if session.closed_at or session.business_date!=business_day() or not valid_version(data,session):
        return error("Caisse clôturée, ancienne ou modifiée. Actualisez.",409)
    original=None
    if kind=="reversal":
        original=MobileOperation.objects.filter(session=session,pk=operation_id).exclude(kind="reversal").first()
        if not original:return error("Opération originale introuvable dans cette caisse.",404)
        if MobileOperation.objects.filter(reverses=original).exists():return error("Opération déjà contrepassée.",409)
        account=MobileMoneyAccount.objects.filter(kiosk=k,pk=original.account_id,active=True).first()
        amount=original.amount
        cash_delta,electronic_delta=-original.cash_delta,-original.electronic_delta
        reason=note(data)
        operator_reference=""
    else:
        account=MobileMoneyAccount.objects.filter(kiosk=k,pk=request_uuid(data,"account_id"),active=True).first()
        amount=data.get("amount")
        cash_delta,electronic_delta=deltas(kind,amount)
        operator_reference=field(data,"operator_reference",100).upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9 ._:/+-]{0,99}",operator_reference):return error("Référence opérateur invalide.")
        reason=note(data,required=kind=="commission")
        if account and MobileOperation.objects.filter(account=account,operator_reference=operator_reference).exists():
            return error("Référence opérateur déjà enregistrée.",409)
    if not account:return error("Compte électronique actif introuvable.",404)
    if type(data.get("account_version")) is not int or data["account_version"]!=account.version:
        return error("Compte électronique modifié. Actualisez.",409)
    _,_,cash_before=totals(session)
    electronic_before=electronic_balance(account)
    try:cash_after,electronic_after=next_balances(cash_before,electronic_before,cash_delta,electronic_delta)
    except ValueError:return error("Espèces ou solde électronique insuffisants, ou plafond atteint.",409)
    number=(MobileOperation.objects.filter(session=session).aggregate(n=Max("number"))["n"] or 0)+1
    reference=f"TX-{k.reference}-{session.business_date:%Y%m%d}-{number:04d}"
    entry=None
    if cash_delta:
        entry=CashEntry.objects.create(session=session,actor=request.user,direction="in" if cash_delta>0 else "out",amount=abs(cash_delta),reason=f"{reference} · {kind}")
    row=MobileOperation.objects.create(session=session,account=account,actor=request.user,number=number,request_id=request_id,
        kind=kind,amount=amount,cash_delta=cash_delta,electronic_delta=electronic_delta,cash_before=cash_before,cash_after=cash_after,
        electronic_before=electronic_before,electronic_after=electronic_after,operator_reference=operator_reference,reason=reason,cash_entry=entry,reverses=original)
    session.version+=1
    session.save(update_fields=["version"])
    account.version+=1
    account.save(update_fields=["version"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="mobile_operation."+kind,target=row.pk,kiosk_context=k.pk)
    return JsonResponse({"operation":item(row),"session_version":session.version,"account_version":account.version},status=201)

@endpoint("GET",scoped=True,permission="cash.read")
def index(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    qs=MobileOperation.objects.filter(session__kiosk=k,account__kiosk=k).select_related("session__kiosk","account__kiosk","actor","reversal")
    kind=request.GET.get("kind","all")
    if kind not in ("all","deposit","withdrawal","commission","reversal"):return error("Filtre invalide.")
    if kind!="all":qs=qs.filter(kind=kind)
    if request.GET.get("session"):qs=qs.filter(session_id=UUID(request.GET["session"]))
    if request.GET.get("account"):qs=qs.filter(account_id=UUID(request.GET["account"]))
    p,meta=page(request,qs)
    return JsonResponse({**meta,"items":[item(row) for row in p.object_list]})

@endpoint("POST",scoped=True,permission="deposit.create",financial_write=True)
def deposit(request,data,org,member,kiosk_id):
    return post_operation(request,data,org,member,kiosk_id,"deposit","deposit.create")

@endpoint("POST",scoped=True,permission="withdrawal.create",financial_write=True)
def withdrawal(request,data,org,member,kiosk_id):
    return post_operation(request,data,org,member,kiosk_id,"withdrawal","withdrawal.create")

@endpoint("POST",scoped=True,permission="commission.create",financial_write=True)
def commission(request,data,org,member,kiosk_id):
    return post_operation(request,data,org,member,kiosk_id,"commission","commission.create")

@endpoint("POST",scoped=True,permission="transaction.reverse",financial_write=True)
def reverse(request,data,org,member,kiosk_id,operation_id):
    return post_operation(request,data,org,member,kiosk_id,"reversal","transaction.reverse",operation_id)
