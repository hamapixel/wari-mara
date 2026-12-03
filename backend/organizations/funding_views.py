"""Record completed funding movements, never initiate an operator transaction."""
import uuid
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import JsonResponse
from accounts.views import error,field
from .access import is_founder,permissions
from .cash_views import guard,totals,name,note
from .cash_count import validate_amount
from .mobile_ledger import electronic_balance
from .models import FundingMovement,MobileMoneyAccount,CashSession,CashEntry,OrganizationEvent
from .kiosk_views import page
from .views import endpoint

def item(row,member=None,kiosk=None):
    balances=row.balances
    source=row.source_account.reference if row.source_account else None
    destination=row.destination_account.reference if row.destination_account else None
    if member is not None and not is_founder(member):
        # A local operator can see the movement but not another kiosk’s account or balances.
        if row.source_kiosk_id!=kiosk.pk:
            source=None
            balances={k:v for k,v in balances.items() if not k.startswith("source_")}
        if row.destination_kiosk_id!=kiosk.pk:
            destination=None
            balances={k:v for k,v in balances.items() if not k.startswith("destination_")}
    return {"id":str(row.pk),"reference":row.reference,"kind":row.kind,"amount":row.amount,
            "source_kiosk":row.source_kiosk.name,"destination_kiosk":row.destination_kiosk.name,
            "source_account":source,"destination_account":destination,
            "reason":row.reason,"external_reference":row.external_reference,"balances":balances,
            "actor":name(row.actor),"date":row.created_at.isoformat()}

def identifier(data,key):
    return uuid.UUID(field(data,key,36))

def current(kiosk):
    return CashSession.objects.filter(kiosk=kiosk,closed_at__isnull=True).first()

def account(data,key,kiosk):
    return MobileMoneyAccount.objects.filter(pk=identifier(data,key),kiosk=kiosk,active=True).first()

def version(data,key,row):
    return row is not None and type(data.get(key)) is int and data[key]==row.version

@endpoint("GET",scoped=True,permission="cash.read")
def index(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    qs=FundingMovement.objects.filter(organization=org).filter(Q(source_kiosk=k)|Q(destination_kiosk=k)).select_related("source_kiosk","destination_kiosk","source_account__kiosk","destination_account__kiosk","actor")
    p,meta=page(request,qs)
    return JsonResponse({**meta,"items":[item(row,member,k) for row in p.object_list]})

def record(request,data,org,member,kiosk_id,transfer=False):
    permission="transfer.create" if transfer else "replenishment.create"
    try:k=guard(request,org,member,kiosk_id,permission,True)
    except PermissionDenied:return error("Mouvement non autorisé.",403)
    kind=data.get("kind")
    if kind not in (("cash_transfer","electronic_transfer") if transfer else ("cash_supply","electronic_supply","cash_exchange")):return error("Type de mouvement invalide.")
    if transfer and not is_founder(member):return error("Transfert inter-kiosques réservé au fondateur sécurisé.",403)
    dest=k
    if transfer:
        try:dest=guard(request,org,member,identifier(data,"destination_kiosk"),permission,True)
        except PermissionDenied:return error("Kiosque destinataire non autorisé.",403)
        if dest.pk==k.pk:return error("Choisissez un autre kiosque.")
    rid=identifier(data,"request_id")
    if FundingMovement.objects.filter(organization=org,request_id=rid).exists():return error("Demande déjà enregistrée. Consultez le journal.",409)
    amount=validate_amount(data.get("amount"))
    if not amount:return error("Montant positif requis.")
    reason=note(data)
    external_reference=field(data,"external_reference",100,required=False)
    a=current(k)
    b=current(dest) if transfer else a
    if not a or not b:return error("Une caisse ouverte est requise dans chaque kiosque concerné.",409)
    if not is_founder(member) and a.opened_by_id!=request.user.pk:return error("Caisse ouverte par un autre agent.",403)
    if not version(data,"session_version",a) or str(a.pk)!=str(identifier(data,"session_id")):return error("Caisse modifiée. Actualisez.",409)
    if transfer and (not version(data,"destination_session_version",b) or str(b.pk)!=str(identifier(data,"destination_session_id"))):return error("Caisse destinataire modifiée. Actualisez.",409)
    src=dst=None
    if kind in ("cash_exchange","electronic_transfer"):
        src=account(data,"source_account",k)
        if not version(data,"source_account_version",src):return error("Compte source non disponible ou modifié.",409)
    if kind in ("electronic_supply","electronic_transfer"):
        dst=account(data,"destination_account",dest)
        if not version(data,"destination_account_version",dst):return error("Compte destinataire non disponible ou modifié.",409)
    if src and dst and (src.pk==dst.pk or src.operator!=dst.operator):return error("Transfert électronique entre comptes distincts du même opérateur uniquement.")
    debit_cash=kind in ("electronic_supply","cash_transfer")
    credit_cash=kind in ("cash_supply","cash_exchange","cash_transfer")
    checks=[]
    if debit_cash:checks.append(("source_cash",int(totals(a)[2]),-amount))
    if credit_cash:checks.append(("destination_cash",int(totals(b)[2]),amount))
    if src:checks.append(("source_electronic",electronic_balance(src),-amount))
    if dst:checks.append(("destination_electronic",electronic_balance(dst),amount))
    balances={}
    for key,before,delta in checks:
        after=before+delta
        if not 0<=after<=999999999999:return error("Fonds insuffisants ou plafond atteint.",409)
        balances[key]={"before":before,"after":after}
    # No mutations before validation. Existing endpoint holds the organization lock and atomic transaction.
    mid=uuid.uuid4()
    ref="RF-"+mid.hex.upper()
    debit=CashEntry.objects.create(session=a,actor=request.user,direction="out",amount=amount,reason=ref+" · "+reason[:200]) if debit_cash else None
    credit=CashEntry.objects.create(session=b,actor=request.user,direction="in",amount=amount,reason=ref+" · "+reason[:200]) if credit_cash else None
    row=FundingMovement.objects.create(id=mid,organization=org,source_kiosk=k,destination_kiosk=dest,actor=request.user,
        request_id=rid,kind=kind,amount=amount,reason=reason,external_reference=external_reference,source_account=src,destination_account=dst,source_entry=debit,destination_entry=credit,balances=balances)
    for session in {a.pk:a,b.pk:b}.values():
        session.version+=1
        session.save(update_fields=["version"])
    for wallet in (src,dst):
        if wallet:
            wallet.version+=1
            wallet.save(update_fields=["version"])
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="funding."+kind,target=row.pk,kiosk_context=k.pk)
    if transfer:OrganizationEvent.objects.create(organization=org,actor=request.user,action="funding.received",target=row.pk,kiosk_context=dest.pk)
    return JsonResponse({"movement":item(row)},status=201)

@endpoint("POST",scoped=True,permission="replenishment.create",financial_write=True)
def replenish(request,data,org,member,kiosk_id):
    return record(request,data,org,member,kiosk_id)

@endpoint("POST",scoped=True,permission="transfer.create",financial_write=True)
def transfer(request,data,org,member,kiosk_id):
    return record(request,data,org,member,kiosk_id,True)
