"""Client credits and explicit receipt of external owner funding."""
from uuid import UUID,uuid4
from django.core.exceptions import PermissionDenied
from django.db.models import F,Q,Sum,Value,BigIntegerField,OuterRef,Subquery,Count,Max,Case,When
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.utils import timezone
from accounts.views import field,error
from .access import is_founder,permissions,privileged,require_financial_access
from .cash_views import guard,totals,name,valid_version,safe,note
from .cash_count import validate_amount
from .funding_views import current,identifier
from .mobile_ledger import electronic_balance
from .models import MobileOperation,DebtPayment,CashEntry,MobileMoneyAccount,OwnerSupply,FundingMovement,OrganizationEvent,DebtPaymentCorrection,CashSession
from .views import endpoint
from .kiosk_views import page

def remaining(row):
    return row.amount-row.cash_delta-(row.debt_payments.filter(correction__isnull=True).aggregate(n=Sum("amount"))["n"] or 0)

@endpoint("GET",scoped=True,permission="cash.read")
def debts(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    q=request.GET.get("q","").strip()
    if len(q)>120:raise ValueError()
    qs=MobileOperation.objects.filter(session__kiosk=k,kind="deposit",reversal__isnull=True,amount__gt=F("cash_delta")).annotate(
        recovered=Coalesce(Sum("debt_payments__amount",filter=Q(debt_payments__correction__isnull=True)),Value(0),output_field=BigIntegerField())).annotate(
        due=F("amount")-F("cash_delta")-F("recovered")).select_related("session__kiosk","account").order_by("-created_at","-pk")
    if q:qs=qs.filter(Q(client_name__icontains=q)|Q(client_phone__icontains=q))
    if request.GET.get("phone"):qs=qs.filter(client_phone=request.GET["phone"])
    state=request.GET.get("state","open")
    if state not in ("open","all"):raise ValueError()
    if state=="open":qs=qs.filter(due__gt=0)
    total=qs.aggregate(n=Sum("due"))["n"] or 0
    p,meta=page(request,qs)
    return JsonResponse({**meta,"outstanding":safe(total),"items":[{"id":str(r.pk),"reference":r.reference,"client_name":r.client_name,"client_phone":r.client_phone,"amount":r.amount,"paid":int(r.cash_delta+r.recovered),"due":int(r.due),"date":r.created_at.isoformat()} for r in p.object_list]})

@endpoint("POST",scoped=True,permission="debt.collect",financial_write=True)
def pay(request,data,org,member,kiosk_id,operation_id):
    try:k=guard(request,org,member,kiosk_id,"debt.collect",True)
    except PermissionDenied:return error("Encaissement non autorisé.",403)
    if is_founder(member) and org.kind=="owner":return error("Encaissement réservé au caissier.",403)
    row=MobileOperation.objects.filter(pk=operation_id,session__kiosk=k,kind="deposit",reversal__isnull=True).first()
    if not row:return error("Créance introuvable.",404)
    session=current(k)
    if not session or str(session.pk)!=str(identifier(data,"session_id")) or not valid_version(data,session):return error("Caisse fermée ou modifiée.",409)
    if session.opened_by_id!=request.user.pk:return error("Ouvrez votre propre caisse.",403)
    rid=identifier(data,"request_id")
    if DebtPayment.objects.filter(request_id=rid).exists():return error("Paiement déjà enregistré.",409)
    amount=validate_amount(data.get("amount"))
    due=remaining(row)
    if not amount or amount>due:return error("Montant supérieur au reste à payer ou invalide.",409)
    if totals(session)[2]+amount>999999999999:return error("Plafond de caisse atteint.",409)
    entry=CashEntry.objects.create(session=session,actor=request.user,direction="in",amount=amount,reason="Encaissement dette · "+row.reference)
    payment=DebtPayment.objects.create(operation=row,entry=entry,amount=amount,request_id=rid)
    session.version+=1
    session.save(update_fields=["version"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="debt.paid",target=payment.pk,kiosk_context=k.pk)
    return JsonResponse({"reference":"DT-"+payment.pk.hex.upper(),"due":int(due-amount)},status=201)

def supply_item(row,org):
    return {"id":str(row.pk),"reference":row.reference,"organization":org.name,"kiosk":row.kiosk.name,"kiosk_reference":row.kiosk.reference,
        "operator":row.account.operator if row.account else None,"account_reference":row.account.reference if row.account else None,
        "amount":row.amount,"reason":row.reason,"sender":name(row.sender),"receiver":name(row.receiver),"date":row.created_at.isoformat(),
        "received_at":row.received_at.isoformat() if row.received_at else None,"received":bool(row.received_at),"cancelled":bool(row.cancelled_at),"cancelled_at":row.cancelled_at.isoformat() if row.cancelled_at else None,"cancellation_reason":row.cancellation_reason,"cancelled_by":name(row.cancelled_by)}

@endpoint("GET",scoped=True,permission="cash.read")
def supplies(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    qs=OwnerSupply.objects.filter(kiosk=k).select_related("kiosk","account__kiosk","sender","receiver","cancelled_by")
    pending=qs.filter(received_at__isnull=True,cancelled_at__isnull=True).count()
    qs=qs.order_by(F("received_at").asc(nulls_first=True),"-created_at","-pk")
    p,meta=page(request,qs)
    return JsonResponse({**meta,"pending":pending,"items":[supply_item(r,org) for r in p.object_list]})

@endpoint("POST",scoped=True,permission="replenishment.create",founder=True,strong=True)
def supply_create(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id,"replenishment.create",True)
    except PermissionDenied:return error("Accès refusé.",403)
    rid=identifier(data,"request_id")
    if OwnerSupply.objects.filter(request_id=rid).exists():return error("Alimentation déjà enregistrée.",409)
    amount=validate_amount(data.get("amount"))
    if not amount:return error("Montant positif requis.")
    account=None
    if data.get("account_id"):
        account=MobileMoneyAccount.objects.filter(kiosk=k,pk=identifier(data,"account_id"),active=True).first()
        if not account:return error("Compte introuvable.",404)
    row=OwnerSupply.objects.create(kiosk=k,account=account,sender=request.user,request_id=rid,amount=amount,reason=field(data,"reason",300,required=False))
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="owner_supply.sent",target=row.pk,kiosk_context=k.pk)
    return JsonResponse({"supply":supply_item(row,org)},status=201)

@endpoint("POST",scoped=True,permission="funding.receive",financial_write=True)
def supply_receive(request,data,org,member,kiosk_id,supply_id):
    try:k=guard(request,org,member,kiosk_id,"funding.receive",True)
    except PermissionDenied:return error("Réception non autorisée.",403)
    row=OwnerSupply.objects.filter(kiosk=k,pk=supply_id).select_related("account","sender").first()
    if not row:return error("Alimentation introuvable.",404)
    if row.received_at or row.cancelled_at:return error("Alimentation déjà traitée.",409)
    if row.sender_id==request.user.pk and org.kind=="owner":return error("Le caissier doit confirmer la réception.",403)
    session=current(k)
    if not session or str(session.pk)!=str(identifier(data,"session_id")) or not valid_version(data,session):return error("Caisse fermée ou modifiée.",409)
    if session.opened_by_id!=request.user.pk:return error("Ouvrez votre propre caisse.",403)
    account=row.account
    if account and (not account.active or account.kiosk_id!=k.pk):return error("Compte électronique indisponible.",409)
    before=electronic_balance(account) if account else int(totals(session)[2])
    if before+row.amount>999999999999:return error("Plafond atteint.",409)
    entry=None
    if not account:
        entry=CashEntry.objects.create(session=session,actor=request.user,direction="in",amount=row.amount,reason="Fonds reçus du patron · "+row.reference)
    movement=FundingMovement.objects.create(organization=org,source_kiosk=k,destination_kiosk=k,actor=request.user,request_id=uuid4(),
        kind="electronic_grant" if account else "cash_supply",amount=row.amount,reason="Fonds reçus du patron",external_reference=row.reference,
        destination_account=account,destination_entry=entry,balances={"destination_electronic" if account else "destination_cash":{"before":before,"after":before+row.amount}})
    row.receiver=request.user
    row.received_at=timezone.now()
    row.movement=movement
    row.save(update_fields=["receiver","received_at","movement"])
    session.version+=1
    session.save(update_fields=["version"])
    if account:
        account.version+=1
        account.save(update_fields=["version"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="owner_supply.received",target=row.pk,kiosk_context=k.pk)
    return JsonResponse({"supply":supply_item(row,org)})


def client_rows(org,kiosk=None,q=""):
    # Aggregate each operation once; use a scalar subquery for net repayments.
    ops=MobileOperation.objects.filter(session__kiosk__organization=org,kind__in=["deposit","withdrawal"]).exclude(client_phone="")
    if kiosk is not None:ops=ops.filter(session__kiosk=kiosk)
    paid=DebtPayment.objects.filter(operation_id=OuterRef("pk"),correction__isnull=True).order_by().values("operation_id").annotate(total=Sum("amount")).values("total")
    ops=ops.annotate(recovered_total=Coalesce(Subquery(paid,output_field=BigIntegerField()),Value(0),output_field=BigIntegerField()))
    # Latest recorded name is display-only; a phone is a grouping key, not proof of identity.
    names=ops.filter(client_phone=OuterRef("client_phone")).order_by("-created_at","-pk").values("client_name")[:1]
    rows=ops.order_by().values("client_phone").annotate(
        client_name=Subquery(names),last_seen=Max("created_at"),operation_count=Count("pk"),
        outstanding=Sum(Case(When(kind="deposit",reversal__isnull=True,then=F("amount")-F("cash_delta")-F("recovered_total")),default=Value(0),output_field=BigIntegerField()))
    )
    if q:rows=rows.filter(Q(client_name__icontains=q)|Q(client_phone__icontains=q))
    return rows.order_by("-last_seen","client_phone")

def client_item(r):
    return {"phone":r["client_phone"],"name":r["client_name"],"last_seen":r["last_seen"].isoformat(),"operations":r["operation_count"],"outstanding":safe(r["outstanding"] or 0)}

def directory_response(request,org,kiosk=None):
    q=request.GET.get("q","").strip()
    if len(q)>120:raise ValueError()
    rows=client_rows(org,kiosk,q)
    if request.GET.get("state","all")=="open":rows=rows.filter(outstanding__gt=0)
    total=rows.aggregate(n=Sum("outstanding"))["n"] or 0
    p,meta=page(request,rows)
    return JsonResponse({**meta,"outstanding":safe(total),"items":[client_item(r) for r in p.object_list]})

@endpoint("GET",scoped=True,permission="cash.read")
def clients(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    return directory_response(request,org,k)

@endpoint("GET",scoped=True,permission="reports.read",founder=True,strong=True)
def global_clients(request,data,org,member):
    try:require_financial_access(request,org.pk,"reports.read")
    except PermissionDenied:return error("Accès refusé.",403)
    return directory_response(request,org)

@endpoint("GET",scoped=True,permission="reports.export",founder=True,strong=True)
def client_report(request,data,org,member):
    try:require_financial_access(request,org.pk,"reports.export")
    except PermissionDenied:return error("Accès refusé.",403)
    rows=client_rows(org).filter(outstanding__gt=0)
    count=rows.count()
    if count>1000:return error("Plus de 1 000 clients débiteurs : utilisez les pages du registre. Aucun rapport tronqué n’est produit.",409)
    items=[client_item(r) for r in rows]
    return JsonResponse({"organization":org.name,"date":timezone.now().isoformat(),"items":items,"outstanding":safe(sum(int(r["outstanding"]) for r in items)),"count":len(items)})

@endpoint("GET",scoped=True,permission="cash.read")
def client_history(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    phone=request.GET.get("phone","")
    if not phone or len(phone)>20:raise ValueError()
    from .mobile_operation_views import item
    qs=MobileOperation.objects.filter(session__kiosk=k,client_phone=phone,kind__in=["deposit","withdrawal"]).select_related("account","session","actor","reversal","reverses").order_by("-created_at","-pk")
    p,meta=page(request,qs)
    return JsonResponse({**meta,"items":[item(r) for r in p.object_list]})

@endpoint("GET",scoped=True,permission="cash.read")
def payment_history(request,data,org,member,kiosk_id,operation_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    row=MobileOperation.objects.filter(pk=operation_id,session__kiosk=k,kind="deposit").first()
    if not row:return error("Dépôt introuvable.",404)
    p,meta=page(request,row.debt_payments.select_related("entry__actor","correction__entry__actor"))
    return JsonResponse({**meta,"items":[{"id":str(x.pk),"amount":x.amount,"date":x.created_at.isoformat(),"actor":name(x.entry.actor),"corrected":hasattr(x,"correction"),"correction_reason":x.correction.reason if hasattr(x,"correction") else None} for x in p.object_list]})

@endpoint("POST",scoped=True,permission="transaction.reverse",founder=True,strong=True)
def correct_payment(request,data,org,member,kiosk_id,payment_id):
    try:k=guard(request,org,member,kiosk_id,"transaction.reverse",True)
    except PermissionDenied:return error("Correction non autorisée.",403)
    payment=DebtPayment.objects.filter(pk=payment_id,operation__session__kiosk=k).select_related("operation").first()
    if not payment:return error("Paiement introuvable.",404)
    if hasattr(payment,"correction"):return error("Paiement déjà corrigé.",409)
    if hasattr(payment.operation,"reversal"):return error("Dépôt annulé.",409)
    session=current(k)
    if not session or str(session.pk)!=str(identifier(data,"session_id")) or not valid_version(data,session):return error("Caisse fermée ou modifiée.",409)
    reason=note(data)
    if totals(session)[2]<payment.amount:return error("Espèces insuffisantes.",409)
    entry=CashEntry.objects.create(session=session,actor=request.user,direction="out",amount=payment.amount,reason="Correction encaissement · "+payment.operation.reference)
    correction=DebtPaymentCorrection.objects.create(payment=payment,entry=entry,reason=reason)
    session.version+=1
    session.save(update_fields=["version"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="debt.payment_corrected",target=correction.pk,kiosk_context=k.pk)
    return JsonResponse({"due":int(remaining(payment.operation)),"reference":"DC-"+correction.pk.hex.upper()},status=201)

@endpoint("POST",scoped=True,permission="replenishment.create",founder=True,strong=True)
def supply_cancel(request,data,org,member,kiosk_id,supply_id):
    try:k=guard(request,org,member,kiosk_id,"replenishment.create",True)
    except PermissionDenied:return error("Annulation non autorisée.",403)
    row=OwnerSupply.objects.filter(kiosk=k,pk=supply_id).first()
    if not row:return error("Alimentation introuvable.",404)
    if row.received_at or row.cancelled_at:return error("Alimentation déjà traitée.",409)
    row.cancelled_at=timezone.now()
    row.cancelled_by=request.user
    row.cancellation_reason=note(data)
    row.save(update_fields=["cancelled_at","cancelled_by","cancellation_reason"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="owner_supply.cancelled",target=row.pk,kiosk_context=k.pk)
    return JsonResponse({"supply":supply_item(row,org)})

@endpoint("GET",scoped=True,permission="cash.read")
def cashier_summary(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    from .mobile_ledger import with_balances
    wallets=with_balances(MobileMoneyAccount.objects.filter(kiosk=k,active=True)).order_by().values("operator").annotate(total=Sum("ledger_balance")).order_by("operator")
    due=client_rows(org,k).aggregate(n=Sum("outstanding"))["n"] or 0
    pending=OwnerSupply.objects.filter(kiosk=k,received_at__isnull=True,cancelled_at__isnull=True).count()
    return JsonResponse({"wallets":[{"operator":r["operator"],"balance":safe(r["total"])} for r in wallets],"outstanding":safe(due),"pending":pending})
