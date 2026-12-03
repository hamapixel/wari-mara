from uuid import uuid4
import pytest
from django.test import Client
from .test_organizations import BASE,send
from .test_kiosks import ready,create
from .test_mobile_money import add,url
from .test_mobile_operations import prepare,session,body,txpath
from .test_cash_register import open_row,mutate,agent,RIGHTS,path
from .models import MobileMoneyAccount,FundingMovement,CashEntry
from .mobile_ledger import electronic_balance

pytestmark=pytest.mark.django_db

def fp(org,k,tail=""):
    return f"{org.pk}/kiosks/{k.pk}/funding/"+tail

def payload(client,org,k,kind,amount=10000,**kw):
    row=session(client,org,k)
    return {"kind":kind,"amount":amount,"reason":"Mouvement de fonds confirmé","request_id":str(uuid4()),"session_id":row["id"],"session_version":row["version"],**kw}

def wallet(a,prefix):
    a.refresh_from_db()
    return {prefix+"_account":str(a.pk),prefix+"_account_version":a.version}

def target(client,org,k):
    row=session(client,org,k)
    return {"destination_kiosk":str(k.pk),"destination_session_id":row["id"],"destination_session_version":row["version"]}

def second(client,org):
    k=create(client,org,"Second")
    assert add(client,org,k,phone="70123457",amount=20000).status_code==201
    open_row(client,org,k,30000)
    return k,MobileMoneyAccount.objects.get(kiosk=k)

def test_cash_supply_and_exchange_share_existing_ledgers(client):
    org,k,a,row=prepare(client)
    p=payload(client,org,k,"cash_supply")
    r=send(client,fp(org,k,"replenish/"),p)
    assert r.status_code==201,r.content
    assert send(client,fp(org,k,"replenish/"),p).status_code==409
    p=payload(client,org,k,"electronic_supply",20000,**wallet(a,"destination"))
    assert send(client,fp(org,k,"replenish/"),p).status_code==201
    p=payload(client,org,k,"cash_exchange",5000,**wallet(a,"source"))
    assert send(client,fp(org,k,"replenish/"),p).status_code==201
    assert electronic_balance(a)==115000
    row=session(client,org,k)
    assert row["expected"]==95000 and row["funds_added"]==0 and row["funds_removed"]==0
    assert CashEntry.objects.count()==3
    assert client.get(BASE+url(org,k)).json()["active_current"]==115000
    assert client.get(BASE+fp(org,k)).json()["total"]==3

def test_cash_transfer_is_conserved_and_visible_on_both_sides(client):
    org,k,a,row=prepare(client)
    dest,b=second(client,org)
    p=payload(client,org,k,"cash_transfer",20000,**target(client,org,dest))
    r=send(client,fp(org,k,"transfer/"),p)
    assert r.status_code==201,r.content
    assert session(client,org,k)["expected"]==80000
    assert session(client,org,dest)["expected"]==50000
    assert electronic_balance(a)==100000 and electronic_balance(b)==20000
    assert client.get(BASE+fp(org,k)).json()["items"][0]["reference"]==client.get(BASE+fp(org,dest)).json()["items"][0]["reference"]
    assert FundingMovement.objects.count()==1 and CashEntry.objects.count()==2

def test_electronic_transfer_and_p09_aggregate_without_double_counting(client):
    org,k,a,row=prepare(client)
    dest,b=second(client,org)
    assert send(client,txpath(org,k,"deposit/"),body(a,row,10000,"OP-1")).status_code==201
    p=payload(client,org,k,"electronic_supply",5000,**wallet(a,"destination"))
    assert send(client,fp(org,k,"replenish/"),p).status_code==201
    p=payload(client,org,k,"electronic_transfer",15000,**target(client,org,dest),**wallet(a,"source"),**wallet(b,"destination"))
    r=send(client,fp(org,k,"transfer/"),p)
    assert r.status_code==201,r.content
    assert electronic_balance(a)==80000 and electronic_balance(b)==35000
    data=client.get(BASE+str(org.pk)+"/mobile-money/").json()
    assert data["active_current"]==115000 and data["active_initial"]==120000
    assert all(x["initial_locked"] for x in data["accounts"])
    a.refresh_from_db()
    assert send(client,url(org,k,str(a.pk)+"/update/"),{"action":"correction","initial_balance":1,"version":a.version,"reason":"Interdit après mouvement"}).status_code==409
    assert CashEntry.objects.count()==2

def test_insufficient_or_stale_transfer_writes_neither_side(client):
    org,k,a,row=prepare(client)
    dest,b=second(client,org)
    p=payload(client,org,k,"cash_transfer",100001,**target(client,org,dest))
    assert send(client,fp(org,k,"transfer/"),p).status_code==409
    p=payload(client,org,k,"cash_transfer",1000,**target(client,org,dest))
    p["destination_session_version"]+=1
    assert send(client,fp(org,k,"transfer/"),p).status_code==409
    assert FundingMovement.objects.count()==CashEntry.objects.count()==0
    assert session(client,org,k)["expected"]==100000 and session(client,org,dest)["expected"]==30000

def test_cross_tenant_and_closed_destination_rejected(client):
    org,k,a,row=prepare(client)
    other=Client()
    _,org2,_=ready(other,"70222222")
    dest=create(other,org2,"Autre")
    row2=open_row(other,org2,dest)
    p=payload(client,org,k,"cash_transfer",1000,destination_kiosk=str(dest.pk),destination_session_id=row2["id"],destination_session_version=row2["version"])
    assert send(client,fp(org,k,"transfer/"),p).status_code==403
    dest,b=second(client,org)
    row2=session(client,org,dest)
    assert mutate(client,org,dest,row2,"close",counts={"note_10000":3}).status_code==200
    p=payload(client,org,k,"cash_transfer",1000,**target(client,org,dest))
    assert send(client,fp(org,k,"transfer/"),p).status_code==409
    assert FundingMovement.objects.count()==0

def test_employee_local_permission_but_no_cross_kiosk_transfer(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    dest=create(client,org,"Second")
    open_row(client,org,dest)
    b,m=agent(client,org,k,RIGHTS+["replenishment.create","transfer.create"])
    open_row(b,org,k)
    p=payload(b,org,k,"cash_supply")
    assert send(b,fp(org,k,"replenish/"),p).status_code==201
    p=payload(b,org,k,"cash_transfer",1000,**target(client,org,dest))
    assert send(b,fp(org,k,"transfer/"),p).status_code==403
    assert b.get(BASE+fp(org,dest)).status_code==403
    assert FundingMovement.objects.count()==1


def test_employee_history_redacts_other_kiosk_balances(client):
    org,k,a,row=prepare(client)
    dest,b=second(client,org)
    p=payload(client,org,k,"electronic_transfer",5000,**target(client,org,dest),**wallet(a,"source"),**wallet(b,"destination"))
    assert send(client,fp(org,k,"transfer/"),p).status_code==201
    employee,_=agent(client,org,k,["kiosks.read","cash.read"])
    data=employee.get(BASE+fp(org,k)).json()["items"][0]
    assert data["destination_account"] is None
    assert set(data["balances"])=={"source_electronic"}
    assert data["source_account"]==a.reference
