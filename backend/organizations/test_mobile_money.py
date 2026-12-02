from datetime import timedelta
import pytest
from django.test import Client
from django.utils import timezone
from organizations.test_organizations import make,secure,send,create_role,BASE,throttle
from organizations.test_kiosks import ready,create,change,assign
from organizations.test_managed_employees import provision,login,personal
from organizations.models import MobileMoneyAccount,Membership,OrganizationEvent
from subscriptions.models import Trial

pytestmark=pytest.mark.django_db

def url(org,kiosk,tail=""):
    return f"{org.pk}/kiosks/{kiosk.pk}/mobile-money/"+tail

def payload(operator="orange",phone="70123456",amount=100000):
    return {"operator":operator,"phone":phone,"initial_balance":amount}

def add(client,org,kiosk,**kwargs):
    return send(client,url(org,kiosk,"create/"),payload(**kwargs))

def test_opening_balances_are_separate_and_audited(client):
    owner,org,_=ready(client)
    k=create(client,org,"Principal")
    second=create(client,org,"Second")
    assert client.get(BASE+url(org,k)).json()["total_initial"]==0
    assert add(client,org,k).status_code==201
    assert add(client,org,k,operator="moov",phone="75123456",amount=25000).status_code==201
    assert add(client,org,k,operator="wave",phone="76123456",amount=0).status_code==201
    assert add(client,org,second,phone="70123457",amount=7000).status_code==201
    data=client.get(BASE+url(org,k)).json()
    assert data["total_initial"]==125000
    assert len(data["accounts"])==3 and data["can_create"]
    assert client.get(BASE+url(org,second)).json()["total_initial"]==7000
    row=MobileMoneyAccount.objects.get(kiosk=k,operator="orange")
    assert row.phone=="+22370123456" and row.created_by_id==owner.pk
    assert OrganizationEvent.objects.filter(organization=org,actor=owner,action="mobile_account.created",target=row.pk,kiosk_context=k.pk).exists()

def test_duplicate_accounts_and_invalid_amounts_are_refused(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    second=create(client,org,"Second")
    assert add(client,org,k).status_code==201
    assert add(client,org,k).status_code==409
    assert add(client,org,second).status_code==409
    for amount in (-1,True,1.5,"1000",None,1000000000000):
        assert add(client,org,second,amount=amount).status_code==400
    assert add(client,org,second,operator="invalid").status_code==400
    assert add(client,org,second,phone="123").status_code==400
    assert MobileMoneyAccount.objects.count()==1
    assert MobileMoneyAccount.objects.get().initial_balance==100000

def test_cross_tenant_and_anonymous_access_denied(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    assert add(client,org,k).status_code==201
    other=Client()
    _,org2,_=ready(other,"70222222")
    k2=create(other,org2,"Other")
    assert other.get(BASE+url(org,k)).status_code==404
    assert client.get(BASE+url(org,k2)).status_code==403
    assert add(client,org,k2).status_code==403
    assert Client().get(BASE+url(org,k)).status_code==401
    assert MobileMoneyAccount.objects.count()==1

def test_managed_employee_reads_only_assigned_kiosk_and_cannot_write(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    second=create(client,org,"Second")
    assert add(client,org,k).status_code==201
    assert add(client,org,second,phone="70123457").status_code==201
    role=create_role(client,org,["kiosks.read","cash.read"])
    creds=provision(client,org,role,k)
    b=Client()
    assert login(b,creds).status_code==200
    assert b.get(BASE+url(org,k)).status_code==403
    assert personal(b,creds).status_code==200
    assert b.get(BASE+f"{org.pk}/kiosks/{k.pk}/").status_code==200
    data=b.get(BASE+url(org,k)).json()
    assert data["total_initial"]==100000 and not data["can_create"]
    assert b.get(BASE+url(org,second)).status_code==403
    assert add(b,org,k,operator="moov").status_code==403
    m=Membership.objects.get(pk=creds["employee"]["id"])
    assert assign(client,org,k,m,False).status_code==200
    assert b.get(BASE+url(org,k)).status_code==403
    assert MobileMoneyAccount.objects.count()==2

def test_employee_without_cash_read_cannot_view_balances(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    assert add(client,org,k).status_code==201
    role=create_role(client,org,["kiosks.read"])
    creds=provision(client,org,role,k)
    b=Client()
    assert login(b,creds).status_code==200
    assert personal(b,creds).status_code==200
    assert b.get(BASE+f"{org.pk}/kiosks/{k.pk}/").status_code==200
    assert b.get(BASE+url(org,k)).status_code==403

def test_closed_kiosk_and_expired_subscription_block_access(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    assert add(client,org,k).status_code==201
    assert change(client,org,k,False).status_code==200
    assert client.get(BASE+url(org,k)).status_code==403
    assert add(client,org,k,operator="wave").status_code==403
    assert change(client,org,k,True).status_code==200
    Trial.objects.filter(organization=org).update(ends_at=timezone.now()-timedelta(seconds=1))
    assert client.get(BASE+url(org,k)).status_code==403
    assert add(client,org,k,operator="wave").status_code==403
    assert MobileMoneyAccount.objects.count()==1

def test_founder_mfa_required_to_read_or_create(client):
    owner,org,_=ready(client)
    k=create(client,org,"Principal")
    assert add(client,org,k).status_code==201
    session=client.session
    session.pop("mfa_nonce",None)
    session.save()
    assert client.get(BASE+url(org,k)).status_code in (401,403)
    assert add(client,org,k,operator="wave").status_code in (401,403)


def test_multiple_accounts_and_audited_correction(client):
    owner,org,_=ready(client)
    k=create(client,org,"Principal")
    a=add(client,org,k).json()["account"]
    b=add(client,org,k,phone="70123457",amount=50000).json()["account"]
    assert a["reference"]=="MM-K-0001-0001" and b["reference"]=="MM-K-0001-0002"
    path=url(org,k,a["id"]+"/update/")
    payload={"action":"correction","initial_balance":120000,"reason":"Erreur de saisie","version":0}
    assert send(client,path,{**payload,"reason":""}).status_code==400
    assert send(client,path,payload).status_code==200
    assert send(client,path,payload).status_code==409
    data=client.get(BASE+url(org,k)).json()
    assert data["total_initial"]==170000
    row=MobileMoneyAccount.objects.get(pk=a["id"])
    assert row.original_balance==100000 and row.initial_balance==120000
    h=client.get(BASE+url(org,k,a["id"]+"/history/")).json()["items"]
    assert len(h)==1 and h[0]["before_balance"]==100000 and h[0]["after_balance"]==120000

def test_disable_reactivate_and_global_totals(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    k2=create(client,org,"Second")
    a=add(client,org,k).json()["account"]
    assert add(client,org,k2,phone="70123457",amount=50000).status_code==201
    path=url(org,k,a["id"]+"/update/")
    assert send(client,path,{"action":"disable","reason":"SIM inutilisée","version":0}).status_code==200
    global_url=BASE+f"{org.pk}/mobile-money/"
    d=client.get(global_url).json()
    assert d["active_initial"]==50000 and d["inactive_initial"]==100000
    assert client.get(global_url,{"state":"inactive"}).json()["total"]==1
    assert client.get(global_url,{"kiosk":str(k2.pk)}).json()["total"]==1
    assert client.get(global_url,{"q":a["reference"]}).json()["total"]==1
    assert send(client,path,{"action":"enable","reason":"SIM disponible","version":1}).status_code==200
    assert client.get(global_url).json()["active_initial"]==150000

def test_employee_cannot_manage_history_or_global(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    a=add(client,org,k).json()["account"]
    role=create_role(client,org,["kiosks.read","cash.read"])
    creds=provision(client,org,role,k)
    b=Client()
    assert login(b,creds).status_code==200
    assert personal(b,creds).status_code==200
    assert b.get(BASE+f"{org.pk}/mobile-money/").status_code==403
    assert b.get(BASE+url(org,k,a["id"]+"/history/")).status_code==403
    assert send(b,url(org,k,a["id"]+"/update/"),{"action":"disable","reason":"Test refus","version":0}).status_code==403
    assert send(client,url(org,k,a["id"]+"/update/"),{"action":"disable","reason":"SIM inutilisée","version":0}).status_code==200
    assert b.get(BASE+url(org,k)).json()["accounts"]==[]


def test_global_isolation_and_closed_kiosk_history(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    a=add(client,org,k).json()["account"]
    assert send(client,url(org,k,a["id"]+"/update/"),{"action":"correction","reason":"Erreur de saisie","initial_balance":90000,"version":0}).status_code==200
    assert change(client,org,k,False).status_code==200
    other=Client()
    _,org2,_=ready(other,"70222222")
    k2=create(other,org2,"Autre")
    assert add(other,org2,k2,amount=123).status_code==201
    g=client.get(BASE+f"{org.pk}/mobile-money/").json()
    assert g["active_initial"]==0 and g["inactive_initial"]==90000
    assert client.get(BASE+f"{org.pk}/mobile-money/",{"kiosk":str(k2.pk)}).json()["total"]==0
    assert client.get(BASE+url(org,k,a["id"]+"/history/")).json()["total"]==1
    assert other.get(BASE+url(org2,k,a["id"]+"/history/")).status_code==404
    assert send(client,url(org,k,a["id"]+"/update/"),{"action":"enable","reason":"Test refus","version":1}).status_code==403

def test_global_pagination_does_not_change_totals(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    for n in range(13):
        assert add(client,org,k,phone=f"70{n:06d}",amount=1).status_code==201
    g=BASE+f"{org.pk}/mobile-money/"
    d=client.get(g,{"page":2}).json()
    assert d["pages"]==2 and len(d["accounts"])==1 and d["total_initial"]==13
    assert client.get(g,{"operator":"wave"}).json()["total"]==0
    assert client.get(g,{"kiosk_reference":"K-0001"}).json()["total"]==13


def test_annotated_accounts_have_stable_pagination_without_warning(client):
    import warnings
    from django.core.paginator import UnorderedObjectListWarning

    _,org,_=ready(client)
    first=create(client,org,"Principal")
    second=create(client,org,"Second")
    # Interleave creations across kiosks to verify business ordering, not insertion order.
    for n in range(7):
        assert add(client,org,second,phone=f"71{n:06d}",amount=2).status_code==201
        assert add(client,org,first,phone=f"70{n:06d}",amount=1).status_code==201
    global_url=BASE+f"{org.pk}/mobile-money/"
    expected=[f"MM-K-{k:04d}-{n:04d}" for k in (1,2) for n in range(1,8)]
    with warnings.catch_warnings():
        warnings.simplefilter("error",UnorderedObjectListWarning)
        one=client.get(global_url,{"page":1}).json()
        two=client.get(global_url,{"page":2}).json()
        again=client.get(global_url,{"page":1}).json()
        local=client.get(BASE+url(org,first)).json()
    refs=lambda result:[a["reference"] for a in result["accounts"]]
    assert refs(one)+refs(two)==expected
    assert refs(again)==refs(one)
    assert refs(local)==expected[:7]
    assert one["active_current"]==two["active_current"]==21
