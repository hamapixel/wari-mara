from uuid import UUID
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Max,Sum,Q,Count,F,Value,BigIntegerField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from accounts.identity import normalize_phone
from accounts.views import error,field
from .access import is_founder,privileged,require_kiosk_access,require_financial_access
from .models import MobileMoneyAccount,MobileMoneyChange,OrganizationEvent
from .views import endpoint
from .mobile_ledger import electronic_balance

def account_data(row):
    return {"id":str(row.pk),"reference":row.reference,"operator":row.operator,"name":row.get_operator_display(),
            "phone":row.phone,"initial_balance":row.initial_balance,"original_balance":row.original_balance,
            "current_balance":int(row.ledger_balance if hasattr(row,"ledger_balance") else electronic_balance(row)),"initial_locked":row.ledger_count>0 if hasattr(row,"ledger_count") else row.operations.exists(),
            "active":row.active,"version":row.version,"kiosk_id":str(row.kiosk_id),
            "kiosk_name":row.kiosk.name,"kiosk_reference":row.kiosk.reference,"kiosk_active":row.kiosk.active,
            "created_at":row.created_at.isoformat()}

def guard(request,org,member,kiosk_id):
    if is_founder(member) and not privileged(request):
        raise PermissionDenied("Double authentification requise.")
    return require_kiosk_access(request,org.pk,kiosk_id,"cash.read")[1]

def amount_value(data):
    amount=data.get("initial_balance")
    if type(amount) is not int or not 0<=amount<=999999999999:raise ValueError("Montant invalide")
    return amount

def page(request,qs):
    raw=request.GET.get("page","1")
    if not raw.isascii() or not raw.isdigit() or len(raw)>8 or int(raw)<1:raise ValueError()
    p=Paginator(qs,12).get_page(int(raw))
    return p,{"page":p.number,"pages":p.paginator.num_pages,"total":p.paginator.count}

def filtered(request,qs,allow_kiosk=False):
    q=request.GET.get("q","").strip()
    op=request.GET.get("operator","all")
    status=request.GET.get("state","all")
    if len(q)>120 or op not in ["all",*MobileMoneyAccount.Operator.values] or status not in ("all","active","inactive"):raise ValueError()
    if op!="all":qs=qs.filter(operator=op)
    if status=="active":qs=qs.filter(active=True,kiosk__active=True)
    if status=="inactive":qs=qs.filter(Q(active=False)|Q(kiosk__active=False))
    if allow_kiosk and request.GET.get("kiosk"):
        qs=qs.filter(kiosk_id=UUID(request.GET["kiosk"]))
    if allow_kiosk and request.GET.get("kiosk_reference"):
        ref=request.GET["kiosk_reference"].strip().upper().removeprefix("K-")
        qs=qs.filter(kiosk__number=int(ref)) if ref.isascii() and ref.isdigit() and len(ref)<=9 else qs.none()
    if q:
        match=Q(phone__icontains=q)|Q(kiosk__name__icontains=q)
        parts=q.upper().split("-")
        if len(parts)==4 and parts[:2]==["MM","K"] and all(x.isascii() and x.isdigit() and len(x)<=9 for x in parts[2:]):
            match|=Q(kiosk__number=int(parts[2]),number=int(parts[3]))
        qs=qs.filter(match)
    return qs

def safe_amount(n):
    return str(int(n)) if n>9007199254740991 else int(n)

def totals(qs):
    s=qs.aggregate(total_initial=Sum("initial_balance"),active_initial=Sum("initial_balance",filter=Q(active=True,kiosk__active=True)),active_count=Count("pk",filter=Q(active=True,kiosk__active=True)),account_count=Count("pk"))
    total=s["total_initial"] or 0
    active=s["active_initial"] or 0
    return {"total_initial":safe_amount(total),"active_initial":safe_amount(active),"inactive_initial":safe_amount(total-active),"active_count":s["active_count"],"account_count":s["account_count"]}

def directory(request,qs,can_create,global_view=False):
    # Sum each account exactly once; never multiply opening balances by journal rows.
    qs=qs.select_related("kiosk").annotate(
        ledger_balance=F("initial_balance")+Coalesce(Sum("operations__electronic_delta"),Value(0),output_field=BigIntegerField()),
        ledger_count=Count("operations"))
    active_initial=total_initial=active_current=total_current=active_count=account_count=0
    groups={}
    for row in qs.iterator(chunk_size=500):
        account_count+=1
        total_initial+=row.initial_balance
        total_current+=row.ledger_balance
        g=groups.setdefault(row.operator,{"operator":row.operator,"amount":0,"current_amount":0,"count":0})
        g["count"]+=1
        if row.active and row.kiosk.active:
            active_count+=1
            active_initial+=row.initial_balance
            active_current+=row.ledger_balance
            g["amount"]+=row.initial_balance
            g["current_amount"]+=row.ledger_balance
    selected=filtered(request,qs,global_view).order_by("kiosk__number","number","pk")
    p,meta=page(request,selected)
    result={"total_initial":safe_amount(total_initial),"active_initial":safe_amount(active_initial),
            "inactive_initial":safe_amount(total_initial-active_initial),"active_count":active_count,"account_count":account_count,
            "total_current":safe_amount(total_current),"active_current":safe_amount(active_current),
            "inactive_current":safe_amount(total_current-active_current)}
    return JsonResponse({**result,**meta,"accounts":[account_data(row) for row in p.object_list],
        "can_create":can_create,"operators":[{"id":v,"name":l} for v,l in MobileMoneyAccount.Operator.choices],
        "by_operator":[{**g,"amount":safe_amount(g["amount"]),"current_amount":safe_amount(g["current_amount"])} for g in groups.values()]})

@endpoint("GET",scoped=True,permission="kiosks.read")
def index(request,data,org,member,kiosk_id):
    try:kiosk=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès aux soldes de ce kiosque refusé.",403)
    qs=MobileMoneyAccount.objects.filter(kiosk=kiosk)
    if not is_founder(member):qs=qs.filter(active=True)
    return directory(request,qs,is_founder(member) and privileged(request))

@endpoint("GET",scoped=True,founder=True,strong=True)
def global_index(request,data,org,member):
    try:require_financial_access(request,org.pk,"cash.read")
    except PermissionDenied:return error("Abonnement ou essai actif requis.",403)
    return directory(request,MobileMoneyAccount.objects.filter(kiosk__organization=org),False,True)

@endpoint("POST",scoped=True,founder=True,strong=True)
def create(request,data,org,member,kiosk_id):
    try:kiosk=guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Kiosque actif et abonnement ou essai actif requis.",403)
    operator=field(data,"operator",12)
    if operator not in MobileMoneyAccount.Operator.values:return error("Opérateur invalide.")
    phone=normalize_phone(field(data,"phone",40))
    amount=amount_value(data)
    if MobileMoneyAccount.objects.filter(kiosk__organization=org,operator=operator,phone=phone).exists():
        return error("Ce numéro est déjà utilisé pour cet opérateur dans votre organisation.",409)
    number=(MobileMoneyAccount.objects.filter(kiosk=kiosk).aggregate(n=Max("number"))["n"] or 0)+1
    row=MobileMoneyAccount.objects.create(kiosk=kiosk,operator=operator,phone=phone,initial_balance=amount,original_balance=amount,number=number,created_by=request.user)
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="mobile_account.created",target=row.pk,kiosk_context=kiosk.pk)
    return JsonResponse({"account":account_data(row)},status=201)

def found_account(request,org,member,kiosk_id,account_id):
    kiosk=guard(request,org,member,kiosk_id)
    return MobileMoneyAccount.objects.select_related("kiosk").filter(kiosk=kiosk,pk=account_id).first()

@endpoint("POST",scoped=True,founder=True,strong=True)
def update(request,data,org,member,kiosk_id,account_id):
    try:row=found_account(request,org,member,kiosk_id,account_id)
    except PermissionDenied:return error("Accès refusé.",403)
    if not row:return error("Compte introuvable.",404)
    version=data.get("version")
    if type(version) is not int or version!=row.version:return error("Ce compte a changé. Actualisez avant de recommencer.",409)
    reason=field(data,"reason",300)
    if len(reason)<5:return error("Indiquez un motif précis (5 caractères minimum).")
    action=data.get("action")
    before,was_active=row.initial_balance,row.active
    if action=="correction":
        if row.operations.exists():return error("Solde initial verrouillé après une opération. Utilisez une écriture compensatoire.",409)
        row.initial_balance=amount_value(data)
        if row.initial_balance==before:return error("Le nouveau montant est identique.",409)
    elif action in ("enable","disable"):
        row.active=action=="enable"
        if row.active==was_active:return error("Ce compte est déjà dans cet état.",409)
    else:return error("Action invalide.")
    row.version+=1
    row.save(update_fields=["initial_balance","active","version"])
    MobileMoneyChange.objects.create(account=row,actor=request.user,action=action,before_balance=before,after_balance=row.initial_balance,before_active=was_active,after_active=row.active,reason=reason)
    OrganizationEvent.objects.create(organization=org,actor=request.user,action="mobile_account."+action,target=row.pk,kiosk_context=row.kiosk_id)
    return JsonResponse({"account":account_data(row)})

@endpoint("GET",scoped=True,founder=True,strong=True)
def history(request,data,org,member,kiosk_id,account_id):
    try:require_financial_access(request,org.pk,"cash.read")
    except PermissionDenied:return error("Accès refusé.",403)
    row=MobileMoneyAccount.objects.filter(kiosk_id=kiosk_id,kiosk__organization=org,pk=account_id).first()
    if not row:return error("Compte introuvable.",404)
    p,meta=page(request,row.changes.select_related("actor"))
    return JsonResponse({**meta,"items":[{"id":c.pk,"action":c.action,"before_balance":c.before_balance,"after_balance":c.after_balance,"before_active":c.before_active,"after_active":c.after_active,"reason":c.reason,"actor":c.actor.get_full_name() or "Fondateur","date":c.created_at.isoformat()} for c in p.object_list]})
