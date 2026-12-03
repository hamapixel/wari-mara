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


def test_current_totals_are_not_multiplied_or_filtered_by_search(client):
    org,k,a,row=prepare(client)
    second=create(client,org,"Second")
    assert add(client,org,second,operator="wave",phone="76123456",amount=30000).status_code==201
    assert send(client,txpath(org,k,"deposit/"),body(a,row,20000,"OP-1")).status_code==201
    assert send(client,txpath(org,k,"withdrawal/"),body(a,session(client,org,k),5000,"OP-2")).status_code==201
    assert send(client,txpath(org,k,"commission/"),body(a,session(client,org,k),1000,"OP-3",reason="Crédit constaté")).status_code==201
    local=client.get(BASE+url(org,k),{"q":"absent"}).json()
    assert local["total"]==0 and local["active_initial"]==100000 and local["active_current"]==86000
    global_data=client.get(BASE+str(org.pk)+"/mobile-money/",{"operator":"wave"}).json()
    assert global_data["total"]==1 and global_data["active_current"]==116000 and global_data["active_initial"]==130000
    by={r["operator"]:r for r in global_data["by_operator"]}
    assert by["orange"]["current_amount"]==86000 and by["wave"]["current_amount"]==30000
    a.refresh_from_db()
    assert send(client,url(org,k,str(a.pk)+"/update/"),{"version":a.version,"action":"disable","reason":"Compte désactivé"}).status_code==200
    g=client.get(BASE+str(org.pk)+"/mobile-money/").json()
    assert g["active_current"]==30000 and g["inactive_current"]==86000 and g["total_current"]==116000

def test_search_filters_and_pagination_keep_whole_selection_totals(client):
    org,k,a,row=prepare(client)
    for i in range(13):
        r=send(client,txpath(org,k,"deposit/"),body(a,session(client,org,k),1000,f"SEARCH-{i:02d}"))
        assert r.status_code==201,r.content
    data=client.get(BASE+txpath(org,k),{"q":"SEARCH","page":2}).json()
    assert data["total"]==13 and data["pages"]==2 and len(data["items"])==1
    assert data["summary"]["deposit"]=="13000" and data["summary"]["cash_net"]=="13000"
    ref=data["items"][0]["reference"]
    assert client.get(BASE+txpath(org,k),{"q":ref}).json()["total"]==1
    assert client.get(BASE+txpath(org,k),{"q":"TX-K-0001"}).json()["total"]==13
    assert client.get(BASE+txpath(org,k),{"q":a.reference}).json()["total"]==13
    assert client.get(BASE+txpath(org,k),{"operator":"wave"}).json()["total"]==0

def test_report_contains_signed_reversal_and_net_commission(client):
    org,k,a,row=prepare(client)
    r=send(client,txpath(org,k,"commission/"),body(a,row,500,"COMM-1",reason="Crédit constaté"))
    original=r.json()["operation"]
    assert send(client,txpath(org,k,original["id"]+"/reverse/"),body(a,session(client,org,k),reason="Crédit annulé réellement")).status_code==201
    params={"start":row["date"],"end":row["date"]}
    report=client.get(BASE+txpath(org,k,"report/"),params).json()
    assert len(report["items"])==2 and report["summary"]["commission"]=="500" and report["summary"]["commission_net"]=="0"
    assert report["summary"]["electronic_net"]=="0" and report["summary"]["reversal"]=="500"
    assert report["items"][0]["original_reference"]==original["reference"]
    assert report["items"][1]["reversal_reference"]==report["items"][0]["reference"]
    assert client.get(BASE+txpath(org,k),{"state":"effective"}).json()["total"]==0
    assert client.get(BASE+txpath(org,k),{"state":"reversed"}).json()["total"]==2

def test_report_permissions_and_period_required(client):
    org,k,a,row=prepare(client)
    report=BASE+txpath(org,k,"report/")
    assert client.get(report).status_code==400
    assert client.get(report,{"start":"2020-01-01","end":"2026-12-01"}).status_code==400
    assert client.get(report,{"start":"2026-12-01","end":"2026-01-01"}).status_code==400
    b,m=agent(client,org,k,["kiosks.read","cash.read","reports.read"])
    params={"start":row["date"],"end":row["date"]}
    assert b.get(report,params).status_code==403
    assert client.get(report,params).status_code==200

def test_operation_actions_require_current_cash_owner_and_are_distinct_from_manual_moves(client):
    org,k,a,row=prepare(client)
    assert session(client,org,k)["can_operate"] is True
    b,m=agent(client,org,k,["kiosks.read","cash.read","deposit.create"])
    assert session(b,org,k)["can_operate"] is False
    assert send(b,txpath(org,k,"deposit/"),body(a,row)).status_code==403
    assert MobileOperation.objects.count()==0 and CashEntry.objects.count()==0


def test_transactions_after_reopening_keep_unique_references_and_electronic_balance(client):
    org,k,a,row=prepare(client)
    first=send(client,txpath(org,k,"deposit/"),body(a,row,10000,"REOPEN-1")).json()["operation"]
    assert mutate(client,org,k,session(client,org,k),"close",counts={"note_10000":11}).status_code==200
    second=open_row(client,org,k,110000)
    assert second["session_number"]==2
    assert send(client,txpath(org,k,"deposit/"),body(a,second,10000,"REOPEN-1")).status_code==409
    r=send(client,txpath(org,k,"withdrawal/"),body(a,second,5000,"REOPEN-2"))
    assert r.status_code==201,r.content
    tx=r.json()["operation"]
    assert tx["reference"]==first["reference"].rsplit("-",1)[0]+"-S0002-0001"
    assert tx["electronic_before"]==90000 and tx["electronic_after"]==95000
    assert tx["cash_before"]==110000 and tx["cash_after"]==105000
    assert client.get(BASE+txpath(org,k),{"q":tx["reference"]}).json()["total"]==1
    assert client.get(BASE+txpath(org,k),{"q":first["reference"]}).json()["total"]==1
    data=client.get(BASE+txpath(org,k),{"start":row["date"],"end":row["date"]}).json()
    assert data["total"]==2 and data["summary"]["cash_net"]=="5000"
    daily=client.get(BASE+path(org,k,"daily-report/"),{"date":row["date"]}).json()["summary"]
    assert daily["first_opening"]==100000 and daily["incoming"]==10000 and daily["outgoing"]==5000 and daily["ending_balance"]==105000


def test_optional_reference_keeps_internal_ids_and_duplicate_request_protection(client):
    org,k,a,row=prepare(client)
    data=body(a,row,1000,"")
    del data["operator_reference"]
    r=send(client,txpath(org,k,"deposit/"),data)
    assert r.status_code==201,r.content
    assert r.json()["operation"]["operator_reference"]==""
    assert send(client,txpath(org,k,"deposit/"),data).status_code==409
    second=send(client,txpath(org,k,"deposit/"),body(a,session(client,org,k),1000,""))
    assert second.status_code==201,second.content
    assert second.json()["operation"]["reference"]!=r.json()["operation"]["reference"]
    assert MobileOperation.objects.count()==2


def test_operations_after_midnight_use_actual_date_and_distinguish_manual_funds(client):
    from datetime import timedelta,datetime,time
    from zoneinfo import ZoneInfo
    from .cash_views import business_day
    from .models import CashSession
    org,k,a,row=prepare(client)
    first=send(client,txpath(org,k,"deposit/"),body(a,row,10000,"DAY-1")).json()["operation"]
    today=business_day()
    yesterday=today-timedelta(days=1)
    midnight=datetime.combine(today,time.min,tzinfo=ZoneInfo("Africa/Bamako"))
    CashSession.objects.filter(pk=row["id"]).update(business_date=yesterday,opened_at=midnight-timedelta(hours=2))
    MobileOperation.objects.filter(pk=first["id"]).update(created_at=midnight-timedelta(hours=1))
    CashEntry.objects.filter(session_id=row["id"]).update(created_at=midnight-timedelta(hours=1))
    current=session(client,org,k)
    assert current["stale"] and current["can_operate"]
    r=send(client,txpath(org,k,"withdrawal/"),body(a,current,5000,"DAY-2"))
    assert r.status_code==201,r.content
    r=mutate(client,org,k,session(client,org,k),"move",direction="in",amount=1000,reason="Apport physique")
    assert r.status_code==201,r.content
    current=r.json()["session"]
    assert current["funds_added"]==1000 and current["funds_removed"]==0 and current["incoming"]==11000
    entries=client.get(BASE+path(org,k,row["id"]+"/entries/")).json()["items"]
    assert {e["source"] for e in entries}=={"deposit","withdrawal","funds"}
    for day,kind in ((yesterday,"deposit"),(today,"withdrawal")):
        params={"start":day.isoformat(),"end":day.isoformat()}
        data=client.get(BASE+txpath(org,k),params).json()
        assert data["total"]==1 and data["items"][0]["kind"]==kind
        assert client.get(BASE+txpath(org,k,"report/"),params).json()["summary"]["count"]==1


def test_owner_cannot_record_client_operations_but_assigned_cashier_can(client):
    org,k,a,row=prepare(client)
    org.kind="owner"
    org.save(update_fields=["kind"])
    for kind in ("deposit","withdrawal","commission"):
        assert send(client,txpath(org,k,kind+"/"),body(a,row,1000,"OWNER-"+kind,reason="Test propriétaire")).status_code==403
    assert MobileOperation.objects.count()==0
    assert client.get(BASE+txpath(org,k)).status_code==200
    assert mutate(client,org,k,row,"close",counts={"note_10000":10}).status_code==200
    employee,_=agent(client,org,k,RIGHTS+["deposit.create","withdrawal.create"])
    opened=open_row(employee,org,k,100000)
    r=send(employee,txpath(org,k,"deposit/"),body(a,opened,1000,"EMP-1"))
    assert r.status_code==201,r.content
    r=send(employee,txpath(org,k,"withdrawal/"),body(a,session(employee,org,k),500,"EMP-2"))
    assert r.status_code==201,r.content
    assert client.get(BASE+txpath(org,k)).json()["total"]==2
