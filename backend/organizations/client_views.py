"""Client credits and explicit receipt of external owner funding."""
from uuid import UUID,uuid4
from django.core.exceptions import PermissionDenied
from django.db.models import F,Q,Sum,Value,BigIntegerField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.utils import timezone
from accounts.views import field,error
from .access import is_founder,permissions
from .cash_views import guard,totals,name,valid_version,safe
from .cash_count import validate_amount
from .funding_views import current,identifier
from .mobile_ledger import electronic_balance
from .models import MobileOperation,DebtPayment,CashEntry,MobileMoneyAccount,OwnerSupply,FundingMovement,OrganizationEvent
from .views import endpoint
from .kiosk_views import page

def remaining(row):
    return row.amount-row.cash_delta-(row.debt_payments.aggregate(n=Sum("amount"))["n"] or 0)

@endpoint("GET",scoped=True,permission="cash.read")
def debts(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    q=request.GET.get("q","").strip()
    if len(q)>120:raise ValueError()
    qs=MobileOperation.objects.filter(session__kiosk=k,kind="deposit",reversal__isnull=True,amount__gt=F("cash_delta")).annotate(
        recovered=Coalesce(Sum("debt_payments__amount"),Value(0),output_field=BigIntegerField())).annotate(
        due=F("amount")-F("cash_delta")-F("recovered")).select_related("session__kiosk","account").order_by("-created_at","-pk")
    if q:qs=qs.filter(Q(client_name__icontains=q)|Q(client_phone__icontains=q))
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
        "received_at":row.received_at.isoformat() if row.received_at else None,"received":bool(row.received_at)}

@endpoint("GET",scoped=True,permission="cash.read")
def supplies(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    qs=OwnerSupply.objects.filter(kiosk=k).select_related("kiosk","account__kiosk","sender","receiver")
    pending=qs.filter(received_at__isnull=True).count()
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
    if row.received_at:return error("Fonds déjà reçus.",409)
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
