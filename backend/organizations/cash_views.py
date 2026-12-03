from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum, Max
from django.http import JsonResponse
from django.utils import timezone
from accounts.views import error, field
from .access import is_founder, permissions, privileged, require_financial_access, require_kiosk_access
from .cash_count import validate_amount, reconcile
from .kiosk_views import page
from .models import CashSession, CashEntry, Kiosk, OrganizationEvent, Membership
from .views import endpoint

def business_day():
    return timezone.localtime(timezone.now(),ZoneInfo("Africa/Bamako")).date()

def guard(request,org,member,kiosk_id,permission="cash.read",write=False):
    if is_founder(member) and not privileged(request):
        raise PermissionDenied()
    rights=permissions(member)
    if not {"kiosks.read","cash.read",permission}.issubset(rights):
        raise PermissionDenied()
    if not write and is_founder(member):
        require_financial_access(request,org.pk,permission)
        k=Kiosk.objects.filter(organization=org,pk=kiosk_id).first()
        if k:return k
        raise PermissionDenied()
    return require_kiosk_access(request,org.pk,kiosk_id,permission)[1]

def find_session(kiosk,session_id):
    return CashSession.objects.select_related("kiosk","opened_by","closed_by","approved_by").filter(kiosk=kiosk,pk=session_id).first()

def name(user):
    return (user.get_full_name() or "Utilisateur") if user else None

def totals(row):
    values=row.entries.aggregate(incoming=Sum("amount",filter=Q(direction="in")),outgoing=Sum("amount",filter=Q(direction="out")))
    incoming=values["incoming"] or 0
    outgoing=values["outgoing"] or 0
    return incoming,outgoing,row.opening_amount+incoming-outgoing

def safe(n):
    return str(int(n)) if abs(n)>9007199254740991 else int(n)

def solo_founder(member):
    return is_founder(member) and member.organization.kind=="independent" and not Membership.objects.filter(organization=member.organization,active=True).exclude(user_id=member.user_id).exists()

def serialize(row,request,member):
    incoming,outgoing,expected=totals(row)
    funds=row.entries.filter(mobile_operation__isnull=True,funding_debit__isnull=True,funding_credit__isnull=True,debt_payment__isnull=True,debt_correction__isnull=True).aggregate(added=Sum("amount",filter=Q(direction="in")),removed=Sum("amount",filter=Q(direction="out")))
    rights=permissions(member)
    own=row.opened_by_id==request.user.pk
    operator=own or is_founder(member)
    closed=row.closed_at is not None
    difference=row.counted_close-row.expected_close if closed else None
    status="open" if not closed else "balanced" if difference==0 else "acknowledged" if row.self_acknowledged else "approved" if row.approved_at else "pending"
    return {"id":str(row.pk),"reference":row.reference,"date":row.business_date.isoformat(),"session_number":row.session_number,
            "kiosk_name":row.kiosk.name,"kiosk_reference":row.kiosk.reference,
            "opening_amount":row.opening_amount,"opening_note":row.opening_note,
            "opened_by":name(row.opened_by),"opened_at":row.opened_at.isoformat(),
            "incoming":safe(incoming),"outgoing":safe(outgoing),"funds_added":safe(funds["added"] or 0),"funds_removed":safe(funds["removed"] or 0),"expected":row.expected_close if closed else expected,
            "counted":row.counted_close,"difference":difference,"counts":row.closing_counts if closed else {},
            "closing_note":row.closing_note,"closed_by":name(row.closed_by),
            "closed_at":row.closed_at.isoformat() if closed else None,
            "approved_by":name(row.approved_by),"approved_at":row.approved_at.isoformat() if row.approved_at else None,
            "approval_note":row.approval_note,"self_acknowledged":row.self_acknowledged,"status":status,"version":row.version,
            "stale":not closed and row.business_date!=business_day(),
            "can_operate":not closed and row.kiosk.active and operator and bool({"deposit.create","withdrawal.create","commission.create","transaction.reverse"} & rights),
            "can_move":not closed and row.kiosk.active and operator and "cash.move" in rights,
            "can_close":not closed and row.kiosk.active and operator and "cash.close" in rights,
            "can_approve":status=="pending" and row.kiosk.active and request.user.pk not in (row.opened_by_id,row.closed_by_id) and "reconciliation.approve" in rights,
            "can_acknowledge":status=="pending" and row.kiosk.active and solo_founder(member) and request.user.pk in (row.opened_by_id,row.closed_by_id),
            "can_report":closed and {"reports.read","reports.export"}.issubset(rights)}

def event(org,request,row,action):
    OrganizationEvent.objects.create(organization=org,actor=request.user,action=action,target=row.pk,kiosk_context=row.kiosk_id)

def valid_version(data,row):
    return type(data.get("version")) is int and data["version"]==row.version

def note(data,key="reason",required=True):
    result=field(data,key,300,required=required)
    if required and len(result)<5:raise ValueError()
    return result

def read_guard(request,org,member,kiosk_id):
    return guard(request,org,member,kiosk_id)

@endpoint("GET",scoped=True,permission="cash.read")
def index(request,data,org,member,kiosk_id):
    try:k=read_guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès à la caisse refusé.",403)
    qs=CashSession.objects.filter(kiosk=k).select_related("kiosk","opened_by","closed_by","approved_by")
    current=qs.filter(closed_at__isnull=True).first()
    today=qs.filter(business_date=business_day()).first()
    previous=qs.filter(closed_at__isnull=False).first()
    return JsonResponse({"today":business_day().isoformat(),"session":serialize(current or today,request,member) if current or today else None,
                         "previous_counted":previous.counted_close if previous else None,
                         "can_open":k.active and "cash.open" in permissions(member) and current is None,
                         "can_reopen":k.active and "cash.open" in permissions(member) and current is None and today is not None,
                         "previous_session_id":str(previous.pk) if previous else None,
                         "previous_reference":previous.reference if previous else None})

@endpoint("POST",scoped=True,permission="cash.open",financial_write=True)
def open_cash(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id,"cash.open",True)
    except PermissionDenied:return error("Ouverture non autorisée.",403)
    qs=CashSession.objects.filter(kiosk=k)
    day=business_day()
    if qs.filter(closed_at__isnull=True).exists():
        return error("Une caisse est déjà ouverte. Clôturez-la avant une nouvelle ouverture.",409)
    amount=validate_amount(data.get("opening_amount"))
    previous=qs.filter(closed_at__isnull=False).first()
    if "previous_session_id" in data and data["previous_session_id"]!=(str(previous.pk) if previous else None):
        return error("La dernière clôture a changé. Actualisez avant de rouvrir.",409)
    opening_note=note(data,"reason",required=bool(previous and amount!=previous.counted_close))
    number=(qs.filter(business_date=day).aggregate(n=Max("session_number"))["n"] or 0)+1
    row=CashSession.objects.create(kiosk=k,business_date=day,session_number=number,opened_by=request.user,opening_amount=amount,opening_note=opening_note)
    event(org,request,row,"cash.opened")
    return JsonResponse({"session":serialize(row,request,member)},status=201)

@endpoint("POST",scoped=True,permission="cash.move",financial_write=True)
def move(request,data,org,member,kiosk_id,session_id):
    try:k=guard(request,org,member,kiosk_id,"cash.move",True)
    except PermissionDenied:return error("Mouvement non autorisé.",403)
    row=find_session(k,session_id)
    if not row:return error("Caisse introuvable.",404)
    if row.opened_by_id!=request.user.pk and not is_founder(member):return error("Caisse ouverte par un autre agent.",403)
    if row.closed_at or not valid_version(data,row):return error("Caisse clôturée ou modifiée. Actualisez avant de recommencer.",409)
    amount=validate_amount(data.get("amount"))
    direction=data.get("direction")
    if not amount or direction not in ("in","out"):return error("Mouvement invalide.")
    reason=note(data)
    _,_,expected=totals(row)
    new=expected+amount if direction=="in" else expected-amount
    if not 0<=new<=999999999999:return error("Solde physique insuffisant ou plafond atteint.",409)
    entry=CashEntry.objects.create(session=row,actor=request.user,direction=direction,amount=amount,reason=reason)
    row.version+=1
    row.save(update_fields=["version"])
    event(org,request,row,"cash.entry")
    return JsonResponse({"entry_id":str(entry.pk),"session":serialize(row,request,member)},status=201)

@endpoint("POST",scoped=True,permission="cash.close",financial_write=True)
def close_cash(request,data,org,member,kiosk_id,session_id):
    try:k=guard(request,org,member,kiosk_id,"cash.close",True)
    except PermissionDenied:return error("Clôture non autorisée.",403)
    row=find_session(k,session_id)
    if not row:return error("Caisse introuvable.",404)
    if row.opened_by_id!=request.user.pk and not is_founder(member):return error("Caisse ouverte par un autre agent.",403)
    if row.closed_at or not valid_version(data,row):return error("Caisse déjà clôturée ou modifiée. Actualisez.",409)
    _,_,expected=totals(row)
    result=reconcile(expected,data.get("counts"))
    closing_note=note(data,required=bool(result["difference"]))
    row.closed_at=timezone.now()
    row.closed_by=request.user
    row.expected_close=expected
    row.counted_close=result["actual"]
    row.closing_counts=result["counts"]
    row.closing_note=closing_note
    row.version+=1
    row.save(update_fields=["closed_at","closed_by","expected_close","counted_close","closing_counts","closing_note","version"])
    event(org,request,row,"cash.closed")
    return JsonResponse({"session":serialize(row,request,member)})

@endpoint("POST",scoped=True,permission="reconciliation.approve",financial_write=True)
def approve(request,data,org,member,kiosk_id,session_id):
    try:k=guard(request,org,member,kiosk_id,"reconciliation.approve",True)
    except PermissionDenied:return error("Validation non autorisée.",403)
    row=find_session(k,session_id)
    if not row:return error("Caisse introuvable.",404)
    if request.user.pk in (row.opened_by_id,row.closed_by_id):return error("Un autre responsable doit valider cet écart.",403)
    if not row.closed_at or row.approved_at or row.counted_close==row.expected_close or not valid_version(data,row):
        return error("Aucun écart à valider ou caisse modifiée.",409)
    row.approval_note=note(data)
    row.approved_by=request.user
    row.approved_at=timezone.now()
    row.version+=1
    row.save(update_fields=["approval_note","approved_by","approved_at","version"])
    event(org,request,row,"cash.approved")
    return JsonResponse({"session":serialize(row,request,member)})

@endpoint("POST",scoped=True,founder=True,strong=True,permission="reconciliation.approve")
def acknowledge(request,data,org,member,kiosk_id,session_id):
    try:k=guard(request,org,member,kiosk_id,"reconciliation.approve",True)
    except PermissionDenied:return error("Reconnaissance non autorisée.",403)
    row=find_session(k,session_id)
    if not row:return error("Caisse introuvable.",404)
    if not solo_founder(member) or request.user.pk not in (row.opened_by_id,row.closed_by_id):
        return error("Reconnaissance réservée à l’indépendant travaillant seul.",403)
    if not row.closed_at or row.approved_at or row.counted_close==row.expected_close or not valid_version(data,row):
        return error("Aucun écart à reconnaître ou caisse modifiée.",409)
    row.approval_note=note(data)
    row.approved_by=request.user
    row.approved_at=timezone.now()
    row.self_acknowledged=True
    row.version+=1
    row.save(update_fields=["approval_note","approved_by","approved_at","self_acknowledged","version"])
    event(org,request,row,"cash.acknowledged")
    return JsonResponse({"session":serialize(row,request,member)})

@endpoint("GET",scoped=True,permission="cash.read")
def history(request,data,org,member,kiosk_id):
    try:k=read_guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    qs=CashSession.objects.filter(kiosk=k).select_related("kiosk","opened_by","closed_by","approved_by")
    start=request.GET.get("start","")
    end=request.GET.get("end","")
    if start:qs=qs.filter(business_date__gte=date.fromisoformat(start))
    if end:qs=qs.filter(business_date__lte=date.fromisoformat(end))
    if start and end and date.fromisoformat(start)>date.fromisoformat(end):return error("Période invalide.")
    status=request.GET.get("state","all")
    if status=="open":qs=qs.filter(closed_at__isnull=True)
    elif status=="closed":qs=qs.filter(closed_at__isnull=False)
    elif status=="pending":
        from django.db.models import F
        qs=qs.filter(closed_at__isnull=False,approved_at__isnull=True).exclude(counted_close=F("expected_close"))
    elif status!="all":return error("Filtre invalide.")
    p,meta=page(request,qs)
    return JsonResponse({**meta,"items":[serialize(row,request,member) for row in p.object_list]})

@endpoint("GET",scoped=True,permission="cash.read")
def entries(request,data,org,member,kiosk_id,session_id):
    try:k=read_guard(request,org,member,kiosk_id)
    except PermissionDenied:return error("Accès refusé.",403)
    row=find_session(k,session_id)
    if not row:return error("Caisse introuvable.",404)
    p,meta=page(request,row.entries.select_related("actor","mobile_operation","funding_debit","funding_credit","debt_payment","debt_correction"))
    return JsonResponse({**meta,"items":[{"id":str(e.pk),"direction":e.direction,"source":e.mobile_operation.kind if hasattr(e,"mobile_operation") else e.funding_debit.kind if hasattr(e,"funding_debit") else e.funding_credit.kind if hasattr(e,"funding_credit") else "debt_payment" if hasattr(e,"debt_payment") else "debt_correction" if hasattr(e,"debt_correction") else "funds","amount":e.amount,"reason":e.reason,"actor":name(e.actor),"date":e.created_at.isoformat()} for e in p.object_list]})

@endpoint("GET",scoped=True,permission="reports.export")
def report(request,data,org,member,kiosk_id,session_id):
    try:k=guard(request,org,member,kiosk_id,"reports.export")
    except PermissionDenied:return error("Export non autorisé.",403)
    if "reports.read" not in permissions(member):return error("Export non autorisé.",403)
    row=find_session(k,session_id)
    if not row or not row.closed_at:return error("Rapport de clôture introuvable.",404)
    return JsonResponse({"organization":org.name,"session":serialize(row,request,member),"entry_count":row.entries.count()})


@endpoint("GET",scoped=True,permission="reports.export")
def daily_report(request,data,org,member,kiosk_id):
    try:k=guard(request,org,member,kiosk_id,"reports.export")
    except PermissionDenied:return error("Export non autorisé.",403)
    if "reports.read" not in permissions(member):return error("Export non autorisé.",403)
    day=date.fromisoformat(request.GET.get("date",""))
    start=datetime.combine(day,time.min,tzinfo=ZoneInfo("Africa/Bamako"))
    end=start+timedelta(days=1)
    qs=CashSession.objects.filter(kiosk=k,opened_at__lt=end).filter(Q(closed_at__isnull=True)|Q(closed_at__gte=start)).select_related("kiosk","opened_by","closed_by","approved_by").annotate(
        total_in=Sum("entries__amount",filter=Q(entries__direction="in",entries__created_at__gte=start,entries__created_at__lt=end)),
        total_out=Sum("entries__amount",filter=Q(entries__direction="out",entries__created_at__gte=start,entries__created_at__lt=end)),
        prior_in=Sum("entries__amount",filter=Q(entries__direction="in",entries__created_at__lt=start)),
        prior_out=Sum("entries__amount",filter=Q(entries__direction="out",entries__created_at__lt=start))).order_by("opened_at","pk")
    rows=list(qs[:2001])
    if not rows:return error("Aucune session pour cette journée.",404)
    if len(rows)>2000:return error("Plus de 2 000 sessions : rapport indisponible.",409)
    first=rows[0].opening_amount+int(rows[0].prior_in or 0)-int(rows[0].prior_out or 0)
    incoming=outgoing=adjustments=discrepancies=0
    pending=0
    previous=None
    details=[]
    for row in rows:
        inc=int(row.total_in or 0)
        out=int(row.total_out or 0)
        opening=row.opening_amount+int(row.prior_in or 0)-int(row.prior_out or 0)
        closed_today=bool(row.closed_at and row.closed_at<end)
        expected=row.expected_close if closed_today else opening+inc-out
        adjustment=0 if previous is None else opening-previous
        difference=row.counted_close-expected if closed_today else None
        incoming+=inc
        outgoing+=out
        adjustments+=adjustment
        discrepancies+=difference or 0
        pending+=int(bool(difference and not row.approved_at))
        previous=row.counted_close if closed_today else None
        details.append({"reference":row.reference,"session_number":row.session_number,"opened_at":row.opened_at.isoformat(),
            "closed_at":row.closed_at.isoformat() if closed_today else None,"opened_by":name(row.opened_by),"closed_by":name(row.closed_by) if closed_today else None,
            "opening_amount":opening,"opening_adjustment":safe(adjustment),"opening_note":row.opening_note,
            "incoming":safe(inc),"outgoing":safe(out),"expected":expected,"counted":row.counted_close if closed_today else None,"difference":difference,
            "status":"open" if not closed_today else "balanced" if not difference else "acknowledged" if row.self_acknowledged else "approved" if row.approved_at else "pending"})
    last=details[-1]
    return JsonResponse({"organization":org.name,"kiosk":k.name,"kiosk_reference":k.reference,"date":day.isoformat(),
        "sessions":details,"summary":{"session_count":len(rows),"pending_count":pending,"has_open":last["closed_at"] is None,
            "first_opening":first,"incoming":safe(incoming),"outgoing":safe(outgoing),"reopening_adjustments":safe(adjustments),
            "discrepancies":safe(discrepancies),"last_expected":last["expected"],"last_counted":last["counted"],
            "ending_balance":last["expected"] if last["counted"] is None else last["counted"]}})
