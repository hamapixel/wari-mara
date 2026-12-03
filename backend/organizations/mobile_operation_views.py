import re
from datetime import date
from uuid import UUID
from django.core.exceptions import PermissionDenied
from django.db.models import Max,Q,Sum,Count,Case,When,Value,CharField,Exists,OuterRef
from django.db.models.functions import Cast,Concat,LPad,Replace
from django.http import JsonResponse
from accounts.views import error,field
from .access import is_founder,permissions
from .cash_views import guard, totals, name, valid_version, note
from .mobile_ledger import deltas, next_balances, electronic_balance
from .models import CashSession,CashEntry,MobileMoneyAccount,MobileOperation,OrganizationEvent,DebtPayment
from accounts.identity import normalize_phone
from .kiosk_views import page
from .views import endpoint

def item(row):
    return {"id":str(row.pk),"reference":row.reference,"account_id":str(row.account_id),
            "account_reference":row.account.reference,"operator":row.account.operator,
            "session_id":str(row.session_id),"kind":row.kind,"amount":row.amount,
            "client_name":row.client_name,"client_phone":row.client_phone,"paid_amount":row.cash_delta if row.kind=="deposit" else None,"has_debt_payments":bool(getattr(row,"has_debt_payments",False)) if hasattr(row,"has_debt_payments") else row.debt_payments.exists(),"operator_reference":row.operator_reference,"reason":row.reason,"actor":name(row.actor),
            "cash_delta":row.cash_delta,"electronic_delta":row.electronic_delta,
            "cash_before":row.cash_before,"cash_after":row.cash_after,
            "electronic_before":row.electronic_before,"electronic_after":row.electronic_after,
            "reverses":str(row.reverses_id) if row.reverses_id else None,
            "reversed":hasattr(row,"reversal"),"reversal_reference":row.reversal.reference if hasattr(row,"reversal") else None,
            "original_reference":row.reverses.reference if row.reverses_id else None,"business_date":row.session.business_date.isoformat(),"date":row.created_at.isoformat()}

def request_uuid(data,key):
    return UUID(field(data,key,36))

def post_operation(request,data,org,member,kiosk_id,kind,permission,operation_id=None):
    try:k=guard(request,org,member,kiosk_id,permission,True)
    except PermissionDenied:return error("Opération non autorisée.",403)
    if kind!="reversal" and is_founder(member) and org.kind=="owner":return error("Les opérations clients sont réservées au caissier affecté. Consultez le journal.",403)
    if kind=="reversal" and not is_founder(member):return error("Contrepassation réservée au fondateur sécurisé.",403)
    session_id=request_uuid(data,"session_id")
    session=CashSession.objects.filter(kiosk=k,pk=session_id).first()
    if not session:return error("Caisse introuvable.",404)
    if session.opened_by_id!=request.user.pk and not is_founder(member):return error("Caisse ouverte par un autre agent.",403)
    request_id=request_uuid(data,"request_id")
    if MobileOperation.objects.filter(session=session,request_id=request_id).exists():
        return error("Cette demande est déjà enregistrée. Consultez le journal.",409)
    if session.closed_at or not valid_version(data,session):
        return error("Caisse clôturée ou modifiée. Actualisez.",409)
    original=None
    client_name=client_phone=""
    if kind=="reversal":
        original=MobileOperation.objects.filter(session=session,pk=operation_id).exclude(kind="reversal").first()
        if not original:return error("Opération originale introuvable dans cette caisse.",404)
        if MobileOperation.objects.filter(reverses=original).exists():return error("Opération déjà contrepassée.",409)
        if original.debt_payments.exists():return error("Ce dépôt comporte des remboursements. Une correction supervisée est nécessaire.",409)
        client_name,client_phone=original.client_name,original.client_phone
        account=MobileMoneyAccount.objects.filter(kiosk=k,pk=original.account_id,active=True).first()
        amount=original.amount
        cash_delta,electronic_delta=-original.cash_delta,-original.electronic_delta
        reason=note(data)
        operator_reference=""
    else:
        account=MobileMoneyAccount.objects.filter(kiosk=k,pk=request_uuid(data,"account_id"),active=True).first()
        amount=data.get("amount")
        cash_delta,electronic_delta=deltas(kind,amount)
        if kind in ("deposit","withdrawal"):
            client_name=field(data,"client_name",120,required=False)
            phone=field(data,"client_phone",30,required=False)
            client_phone=normalize_phone(phone) if phone else ""
        if kind=="deposit":
            paid=data.get("paid_amount",amount)
            if type(paid) is not int or not 0<=paid<=amount:return error("Montant reçu invalide.")
            if paid<amount and (not client_name or not client_phone):return error("Nom et téléphone requis pour un crédit.")
            cash_delta=paid
        operator_reference=field(data,"operator_reference",100,required=False).upper()
        if operator_reference and not re.fullmatch(r"[A-Z0-9][A-Z0-9 ._:/+-]{0,99}",operator_reference):return error("Référence opérateur invalide.")
        reason=note(data,required=kind=="commission")
        if account and operator_reference and MobileOperation.objects.filter(account=account,operator_reference=operator_reference).exists():
            return error("Référence opérateur déjà enregistrée.",409)
    if not account:return error("Compte électronique actif introuvable.",404)
    if type(data.get("account_version")) is not int or data["account_version"]!=account.version:
        return error("Compte électronique modifié. Actualisez.",409)
    _,_,cash_before=totals(session)
    electronic_before=electronic_balance(account)
    try:cash_after,electronic_after=next_balances(cash_before,electronic_before,cash_delta,electronic_delta)
    except ValueError:return error("Espèces ou solde électronique insuffisants, ou plafond atteint.",409)
    number=(MobileOperation.objects.filter(session=session).aggregate(n=Max("number"))["n"] or 0)+1
    reference=MobileOperation.format_reference(session,number)
    entry=None
    if cash_delta:
        entry=CashEntry.objects.create(session=session,actor=request.user,direction="in" if cash_delta>0 else "out",amount=abs(cash_delta),reason=f"{reference} · {kind}")
    row=MobileOperation.objects.create(session=session,account=account,actor=request.user,number=number,request_id=request_id,
        kind=kind,amount=amount,cash_delta=cash_delta,electronic_delta=electronic_delta,cash_before=cash_before,cash_after=cash_after,
        electronic_before=electronic_before,electronic_after=electronic_after,operator_reference=operator_reference,client_name=client_name,client_phone=client_phone,reason=reason,cash_entry=entry,reverses=original)
    session.version+=1
    session.save(update_fields=["version"])
    account.version+=1
    account.save(update_fields=["version"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="mobile_operation."+kind,target=row.pk,kiosk_context=k.pk)
    return JsonResponse({"operation":item(row),"session_version":session.version,"account_version":account.version},status=201)

def filtered(request,k):
    qs=MobileOperation.objects.filter(session__kiosk=k,account__kiosk=k)
    kind=request.GET.get("kind","all")
    operator=request.GET.get("operator","all")
    state=request.GET.get("state","all")
    q=request.GET.get("q","").strip()
    if kind not in ("all","deposit","withdrawal","commission","reversal") or operator not in ("all","orange","moov","wave") or state not in ("all","effective","reversed") or len(q)>120:raise ValueError()
    if kind!="all":qs=qs.filter(kind=kind)
    if operator!="all":qs=qs.filter(account__operator=operator)
    if state=="effective":qs=qs.filter(reversal__isnull=True).exclude(kind="reversal")
    if state=="reversed":qs=qs.filter(Q(reversal__isnull=False)|Q(kind="reversal"))
    if request.GET.get("session"):qs=qs.filter(session_id=UUID(request.GET["session"]))
    if request.GET.get("account"):qs=qs.filter(account_id=UUID(request.GET["account"]))
    start=request.GET.get("start","")
    end=request.GET.get("end","")
    if start:qs=qs.filter(created_at__date__gte=date.fromisoformat(start))
    if end:qs=qs.filter(created_at__date__lte=date.fromisoformat(end))
    if start and end and date.fromisoformat(start)>date.fromisoformat(end):raise ValueError()
    if q:
        def padded(field):
            return Case(When(**{field+"__lt":10000,"then":LPad(Cast(field,CharField()),4,Value("0"))}),default=Cast(field,CharField()),output_field=CharField())
        kiosk_number=padded("session__kiosk__number")
        qs=qs.annotate(
            tx_reference=Concat(Value("TX-K-"),kiosk_number,Value("-"),Replace(Cast("session__business_date",CharField()),Value("-"),Value("")),Case(When(session__session_number=1,then=Value("")),default=Concat(Value("-S"),padded("session__session_number")),output_field=CharField()),Value("-"),padded("number")),
            wallet_reference=Concat(Value("MM-K-"),kiosk_number,Value("-"),padded("account__number")),
            actor_name=Concat("actor__first_name",Value(" "),"actor__last_name"))
        qs=qs.filter(Q(tx_reference__icontains=q)|Q(wallet_reference__icontains=q)|Q(operator_reference__icontains=q)|Q(account__phone__icontains=q)|Q(actor_name__icontains=q)|Q(client_name__icontains=q)|Q(client_phone__icontains=q))
    return qs.annotate(has_debt_payments=Exists(DebtPayment.objects.filter(operation_id=OuterRef("pk")))).select_related("session__kiosk","account__kiosk","actor","reversal__session__kiosk","reverses__session__kiosk")

def summary(qs):
    # Gross entries, explicit reversals and signed movements: report period is an accounting period.
    result=qs.aggregate(count=Count("pk"),deposit=Sum("amount",filter=Q(kind="deposit")),withdrawal=Sum("amount",filter=Q(kind="withdrawal")),commission=Sum("amount",filter=Q(kind="commission")),
        reversal=Sum("amount",filter=Q(kind="reversal")),cash_net=Sum("cash_delta"),electronic_net=Sum("electronic_delta"),
        commission_net=Sum("electronic_delta",filter=Q(kind="commission")|Q(kind="reversal",reverses__kind="commission")))
    return {key:(int(value or 0) if key=="count" else str(value or 0)) for key,value in result.items()}

@endpoint("GET",scoped=True,permission="cash.read")
def index(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    qs=filtered(request,k)
    p,meta=page(request,qs)
    return JsonResponse({**meta,"summary":summary(qs),"items":[item(row) for row in p.object_list]})

@endpoint("GET",scoped=True,permission="reports.export")
def report(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id,"reports.export")
    except PermissionDenied:return error("Export non autorisé.",403)
    if "reports.read" not in permissions(member):return error("Export non autorisé.",403)
    start=request.GET.get("start","")
    end=request.GET.get("end","")
    if not start or not end:return error("Choisissez une période de rapport.")
    if not 0<=(date.fromisoformat(end)-date.fromisoformat(start)).days<=366:return error("Période maximale : 367 jours.")
    qs=filtered(request,k)
    rows=list(qs[:2001])
    if len(rows)>2000:return error("Plus de 2 000 opérations : réduisez la période ou appliquez un filtre.",409)
    # Derive printed totals from the exact snapshot of rows exported.
    result={"count":len(rows),"deposit":0,"withdrawal":0,"commission":0,"reversal":0,"cash_net":0,"electronic_net":0,"commission_net":0}
    for row in rows:
        result[row.kind]+=row.amount
        result["cash_net"]+=row.cash_delta
        result["electronic_net"]+=row.electronic_delta
        if row.kind=="commission" or (row.kind=="reversal" and row.reverses.kind=="commission"):result["commission_net"]+=row.electronic_delta
    return JsonResponse({"organization":org.name,"kiosk":k.name,"kiosk_reference":k.reference,"start":start,"end":end,
        "filters":{key:request.GET.get(key,"all" if key!="q" else "") for key in ("kind","operator","state","q")},
        "summary":{key:value if key=="count" else str(value) for key,value in result.items()},"items":[item(row) for row in rows]})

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
