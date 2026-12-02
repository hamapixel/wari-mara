from uuid import uuid4
from unittest.mock import patch
import pytest
from django.test import Client
from .test_organizations import BASE,send,create_role,throttle
from .test_kiosks import ready,create,assign
from .test_mobile_money import add,url
from .test_cash_register import open_row,mutate,agent,RIGHTS,path
from .models import MobileMoneyAccount,MobileOperation,CashEntry
from .mobile_ledger import electronic_balance

pytestmark=pytest.mark.django_db

def prepare(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    assert add(client,org,k,amount=100000).status_code==201
    account=MobileMoneyAccount.objects.get(kiosk=k)
    row=open_row(client,org,k,100000)
    return org,k,account,row

def txpath(org,k,tail=""):
    return f"{org.pk}/kiosks/{k.pk}/transactions/"+tail

def body(account,row,amount=25000,reference="OP-001",**kwargs):
    account.refresh_from_db()
    return {"session_id":row["id"],"version":row["version"],"account_id":str(account.pk),"account_version":account.version,
            "request_id":str(uuid4()),"amount":amount,"operator_reference":reference,**kwargs}

def session(client,org,k):
    return client.get(BASE+path(org,k)).json()["session"]

def test_deposit_and_withdrawal_update_both_ledgers(client):
    org,k,a,row=prepare(client)
    result=send(client,txpath(org,k,"deposit/"),body(a,row))
    assert result.status_code==201,result.content
    d=result.json()["operation"]
    assert d["cash_after"]==125000 and d["electronic_after"]==75000
    assert d["reference"].endswith("-0001")
    row=session(client,org,k)
    assert row["expected"]==125000
    r=send(client,txpath(org,k,"withdrawal/"),body(a,row,10000,"OP-002"))
    assert r.status_code==201,r.content
    assert r.json()["operation"]["electronic_after"]==85000
    assert session(client,org,k)["expected"]==115000
    a.refresh_from_db()
    assert a.initial_balance==100000 and electronic_balance(a)==85000
    assert CashEntry.objects.count()==2
    account=client.get(BASE+url(org,k)).json()["accounts"][0]
    assert account["current_balance"]==85000 and account["initial_locked"]
    assert client.get(BASE+txpath(org,k),{"kind":"deposit"}).json()["total"]==1
    assert mutate(client,org,k,session(client,org,k),"close",counts={"note_10000":11,"note_5000":1}).json()["session"]["difference"]==0

def test_duplicates_and_insufficient_funds_do_not_create_entries(client):
    org,k,a,row=prepare(client)
    assert send(client,txpath(org,k,"deposit/"),body(a,row,100001)).status_code==409
    assert send(client,txpath(org,k,"withdrawal/"),body(a,row,100001)).status_code==409
    payload=body(a,row)
    assert send(client,txpath(org,k,"deposit/"),payload).status_code==201
    assert send(client,txpath(org,k,"deposit/"),payload).status_code==409
    row=session(client,org,k)
    assert send(client,txpath(org,k,"deposit/"),body(a,row,1,"op-001")).status_code==409
    assert MobileOperation.objects.count()==CashEntry.objects.count()==1

def test_commission_is_electronic_only_and_requires_actual_reference(client):
    org,k,a,row=prepare(client)
    assert send(client,txpath(org,k,"commission/"),body(a,row,500,"COMM-1")).status_code==400
    r=send(client,txpath(org,k,"commission/"),body(a,row,500,"COMM-1",reason="Crédit opérateur constaté"))
    assert r.status_code==201,r.content
    assert r.json()["operation"]["electronic_after"]==100500
    assert session(client,org,k)["expected"]==100000
    assert CashEntry.objects.count()==0

def test_reversal_restores_balances_without_erasing_original(client):
    org,k,a,row=prepare(client)
    r=send(client,txpath(org,k,"deposit/"),body(a,row))
    original=r.json()["operation"]
    tail=original["id"]+"/reverse/"
    r=send(client,txpath(org,k,tail),body(a,session(client,org,k),reason="Erreur de saisie confirmée"))
    assert r.status_code==201,r.content
    assert r.json()["operation"]["reverses"]==original["id"]
    assert session(client,org,k)["expected"]==100000
    assert electronic_balance(a)==100000
    assert send(client,txpath(org,k,tail),body(a,session(client,org,k),reason="Double annulation")).status_code==409
    a.refresh_from_db()
    assert send(client,url(org,k,str(a.pk)+"/update/"),{"action":"correction","initial_balance":50000,"version":a.version,"reason":"Correction interdite"}).status_code==409
    assert MobileOperation.objects.count()==CashEntry.objects.count()==2

def test_cross_kiosk_and_employee_permissions(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    other=create(client,org,"Second")
    assert add(client,org,k).status_code==201
    assert add(client,org,other,phone="70123457").status_code==201
    a=MobileMoneyAccount.objects.get(kiosk=k)
    a2=MobileMoneyAccount.objects.get(kiosk=other)
    b,m=agent(client,org,k,RIGHTS+["deposit.create","transaction.reverse"])
    row=open_row(b,org,k)
    assert send(b,txpath(org,k,"deposit/"),body(a2,row)).status_code==404
    assert send(b,txpath(org,k,"withdrawal/"),body(a,row)).status_code==403
    r=send(b,txpath(org,k,"deposit/"),body(a,row))
    assert r.status_code==201,r.content
    assert send(b,txpath(org,k,r.json()["operation"]["id"]+"/reverse/"),body(a,session(b,org,k),reason="Annulation interdite")).status_code==403
    assert b.get(BASE+txpath(org,other)).status_code==403
    assert assign(client,org,k,m,False).status_code==200
    assert b.get(BASE+txpath(org,k)).status_code==403

def test_closed_cash_and_stale_account_version_rejected(client):
    org,k,a,row=prepare(client)
    payload=body(a,row)
    payload["account_version"]+=1
    assert send(client,txpath(org,k,"deposit/"),payload).status_code==409
    assert mutate(client,org,k,row,"close",counts={"note_10000":10}).status_code==200
    assert send(client,txpath(org,k,"deposit/"),body(a,session(client,org,k))).status_code==409
    assert MobileOperation.objects.count()==0
