from datetime import timedelta
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from django.db import connection,close_old_connections
from django.test import Client
from django.utils import timezone
from .test_organizations import BASE,send,make,secure,create_role,throttle
from .test_kiosks import ready,create,change,assign
from .test_managed_employees import provision,login,personal
from .models import CashSession,CashEntry,Membership,OrganizationEvent,MobileMoneyAccount
from .cash_views import business_day
from subscriptions.models import Trial

pytestmark=pytest.mark.django_db
RIGHTS=["kiosks.read","cash.read","cash.open","cash.move","cash.close","reports.read","reports.export"]

def path(org,k,tail=""):
    return f"{org.pk}/kiosks/{k.pk}/cash/"+tail

def open_row(client,org,k,amount=100000):
    r=send(client,path(org,k,"open/"),{"opening_amount":amount})
    assert r.status_code==201,r.content
    return r.json()["session"]

def mutate(client,org,k,row,action,**data):
    return send(client,path(org,k,row["id"]+"/"+action+"/"),{"version":row["version"],**data})

def agent(owner,org,k,rights=RIGHTS):
    role=create_role(owner,org,rights)
    creds=provision(owner,org,role,k)
    b=Client()
    assert login(b,creds).status_code==200
    assert personal(b,creds).status_code==200
    return b,Membership.objects.get(pk=creds["employee"]["id"])

def test_daily_open_move_close_report_and_immutable_history(client):
    owner,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k)
    assert row["reference"]==f"CA-K-0001-{business_day():%Y%m%d}"
    assert send(client,path(org,k,"open/"),{"opening_amount":100}).status_code==409
    first=mutate(client,org,k,row,"move",direction="in",amount=25000,reason="Apport espèces")
    assert first.status_code==201,first.content
    assert mutate(client,org,k,row,"move",direction="in",amount=25000,reason="Apport espèces").status_code==409
    row=first.json()["session"]
    assert row["expected"]==125000
    assert mutate(client,org,k,row,"move",direction="out",amount=125001,reason="Sortie trop élevée").status_code==409
    second=mutate(client,org,k,row,"move",direction="out",amount=5000,reason="Retrait de fonds")
    assert second.status_code==201,second.content
    row=second.json()["session"]
    result=mutate(client,org,k,row,"close",counts={"note_10000":12},expected=1)
    assert result.status_code==200,result.content
    closed=result.json()["session"]
    assert closed["expected"]==120000 and closed["counted"]==120000 and closed["difference"]==0
    assert closed["status"]=="balanced"
    assert mutate(client,org,k,closed,"move",direction="in",amount=1,reason="Test refus").status_code==409
    assert mutate(client,org,k,closed,"close",counts={}).status_code==409
    assert send(client,path(org,k,"open/"),{"opening_amount":100}).status_code==400
    assert client.get(BASE+path(org,k,"history/"),{"start":closed["date"],"end":closed["date"],"state":"closed"}).json()["total"]==1
    entries=client.get(BASE+path(org,k,row["id"]+"/entries/")).json()
    assert entries["total"]==2 and entries["items"][0]["direction"]=="out"
    report=client.get(BASE+path(org,k,row["id"]+"/report/")).json()
    assert report["entry_count"]==2 and report["session"]["counted"]==120000
    assert CashEntry.objects.count()==2 and MobileMoneyAccount.objects.count()==0
    assert OrganizationEvent.objects.filter(organization=org,actor=owner,action="cash.closed",target=row["id"]).exists()

def test_employee_can_operate_but_not_approve_own_discrepancy(client):
    owner,org,_=ready(client)
    k=create(client,org,"Principal")
    b,m=agent(client,org,k,RIGHTS+["reconciliation.approve"])
    row=open_row(b,org,k,20000)
    assert mutate(b,org,k,row,"close",counts={"note_10000":1}).status_code==400
    r=mutate(b,org,k,row,"close",counts={"note_10000":1},reason="Manque constaté")
    assert r.status_code==200,r.content
    row=r.json()["session"]
    assert row["status"]=="pending" and row["difference"]==-10000 and not row["can_approve"]
    assert mutate(b,org,k,row,"approve",reason="Contrôle effectué").status_code==403
    approval=mutate(client,org,k,row,"approve",reason="Écart contrôlé et accepté")
    assert approval.status_code==200,approval.content
    data=approval.json()["session"]
    assert data["status"]=="approved" and data["difference"]==-10000
    assert CashSession.objects.get(pk=row["id"]).approved_by_id==owner.pk
    assert mutate(client,org,k,data,"approve",reason="Deuxième validation").status_code==409
    assert send(b,f"{org.pk}/roles/",{"name":"Admin","permissions":[]}).status_code==403

def test_kiosk_and_tenant_permissions_and_report_export(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    other_k=create(client,org,"Second")
    row=open_row(client,org,k)
    assert mutate(client,org,k,row,"close",counts={"note_10000":10}).status_code==200
    b,m=agent(client,org,k,["kiosks.read","cash.read","reports.read"])
    assert b.get(BASE+path(org,k)).status_code==200
    assert b.get(BASE+path(org,k,row["id"]+"/report/")).status_code==403
    assert send(b,path(org,k,"open/"),{"opening_amount":10}).status_code==403
    assert b.get(BASE+path(org,other_k)).status_code==403
    assert client.get(BASE+path(org,other_k,row["id"]+"/entries/")).status_code==404
    other=Client()
    _,org2,_=ready(other,"70222222")
    assert other.get(BASE+path(org,k)).status_code==404
    assert Client().get(BASE+path(org,k)).status_code==401
    assert assign(client,org,k,m,False).status_code==200
    assert b.get(BASE+path(org,k)).status_code==403

def test_open_session_continues_across_midnight_without_forced_closure(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k,10000)
    with patch("organizations.cash_views.business_day",return_value=business_day()+timedelta(days=1)):
        assert client.get(BASE+path(org,k)).json()["session"]["stale"]
        assert send(client,path(org,k,"open/"),{"opening_amount":10000}).status_code==409
        moved=mutate(client,org,k,row,"move",direction="in",amount=1,reason="Jour suivant")
        assert moved.status_code==201
        row=moved.json()["session"]
        assert mutate(client,org,k,row,"close",counts={"note_10000":1,"coin_1":1}).status_code==200
        assert send(client,path(org,k,"open/"),{"opening_amount":5000}).status_code==400
        new=send(client,path(org,k,"open/"),{"opening_amount":5000,"reason":"Fonds retirés après clôture"})
        assert new.status_code==201,new.content

def test_closing_kiosk_blocked_until_cash_closed_and_report_preserved(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k,0)
    assert change(client,org,k,False).status_code==409
    assert mutate(client,org,k,row,"close",counts={}).status_code==200
    assert change(client,org,k,False).status_code==200
    assert client.get(BASE+path(org,k,row["id"]+"/report/")).status_code==200
    assert send(client,path(org,k,"open/"),{"opening_amount":0}).status_code==403

def test_expired_subscription_and_founder_mfa(client):
    owner,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k)
    Trial.objects.filter(organization=org).update(ends_at=timezone.now()-timedelta(seconds=1))
    assert mutate(client,org,k,row,"move",direction="in",amount=100,reason="Test expiré").status_code==403
    assert client.get(BASE+path(org,k)).status_code==403
    Trial.objects.filter(organization=org).update(ends_at=timezone.now()+timedelta(days=1))
    session=client.session
    session.pop("mfa_nonce",None)
    session.save()
    assert client.get(BASE+path(org,k)).status_code in (401,403)
    assert CashEntry.objects.count()==0

def test_invalid_amount_count_version_and_reason(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    for amount in (True,-1,1.5,"1000",1000000000000):
        assert send(client,path(org,k,"open/"),{"opening_amount":amount}).status_code==400
    row=open_row(client,org,k)
    assert mutate(client,org,k,row,"move",direction="in",amount=0,reason="Motif valide").status_code==400
    assert mutate(client,org,k,row,"move",direction="in",amount=10,reason="").status_code==400
    assert mutate(client,org,k,row,"close",counts={"note_10000":True},reason="Test invalide").status_code==400
    assert send(client,path(org,k,row["id"]+"/move/"),{"version":True,"amount":10,"direction":"in","reason":"Motif valide"}).status_code==409
    assert CashEntry.objects.count()==0

@pytest.mark.django_db(transaction=True)
def test_concurrent_moves_with_same_version_cannot_double_book(client):
    if connection.vendor!="postgresql":pytest.skip("PostgreSQL row locks required")
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k)
    cookies=client.cookies
    gate=Barrier(2)
    def attempt(_):
        close_old_connections()
        try:
            b=Client()
            b.cookies=cookies.copy()
            gate.wait(timeout=10)
            return mutate(b,org,k,row,"move",direction="in",amount=5000,reason="Même version").status_code
        finally:close_old_connections()
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(attempt,range(2)))
    assert sorted(result)==[201,409]
    assert CashEntry.objects.count()==1
    assert client.get(BASE+path(org,k)).json()["session"]["expected"]==105000


def test_reopening_preserves_previous_closure_and_pending_discrepancy(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k,100000)
    closed=mutate(client,org,k,row,"close",counts={"note_10000":9},reason="Manque constaté").json()["session"]
    assert closed["difference"]==-10000 and closed["status"]=="pending"
    current=client.get(BASE+path(org,k)).json()
    assert current["can_open"] and current["can_reopen"] and current["previous_counted"]==90000
    assert current["previous_session_id"]==closed["id"]
    assert send(client,path(org,k,"open/"),{"opening_amount":90000,"previous_session_id":str(__import__("uuid").uuid4())}).status_code==409
    r=send(client,path(org,k,"open/"),{"opening_amount":90000,"previous_session_id":closed["id"]})
    assert r.status_code==201,r.content
    second=r.json()["session"]
    assert second["session_number"]==2 and second["reference"]==closed["reference"]+"-S0002"
    assert second["expected"]==90000 and second["id"]!=closed["id"]
    assert send(client,path(org,k,"open/"),{"opening_amount":90000}).status_code==409
    assert mutate(client,org,k,closed,"move",direction="out",amount=1,reason="Écriture interdite").status_code==409
    assert CashSession.objects.get(pk=closed["id"]).counted_close==90000
    assert client.get(BASE+path(org,k,"history/"),{"state":"pending"}).json()["total"]==1
    assert client.get(BASE+path(org,k)).json()["session"]["id"]==second["id"]

def test_daily_report_counts_opening_once_including_adjustments_and_discrepancies(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    first=open_row(client,org,k,100000)
    moved=mutate(client,org,k,first,"move",direction="in",amount=20000,reason="Apport espèces").json()["session"]
    closed=mutate(client,org,k,moved,"close",counts={"note_10000":11},reason="Manque constaté").json()["session"]
    assert send(client,path(org,k,"open/"),{"opening_amount":115000}).status_code==400
    second=send(client,path(org,k,"open/"),{"opening_amount":115000,"reason":"Apport entre sessions","previous_session_id":closed["id"]}).json()["session"]
    second=mutate(client,org,k,second,"move",direction="out",amount=20000,reason="Retrait espèces").json()["session"]
    report_url=BASE+path(org,k,"daily-report/")
    params={"date":first["date"]}
    report=client.get(report_url,params).json()
    s=report["summary"]
    assert s=={"session_count":2,"pending_count":1,"has_open":True,"first_opening":100000,"incoming":20000,"outgoing":20000,"reopening_adjustments":5000,"discrepancies":-10000,"last_expected":95000,"last_counted":None,"ending_balance":95000}
    assert [x["session_number"] for x in report["sessions"]]==[1,2]
    assert mutate(client,org,k,second,"close",counts={"note_10000":9,"note_5000":1}).status_code==200
    s=client.get(report_url,params).json()["summary"]
    assert not s["has_open"] and s["last_counted"]==95000
    assert s["ending_balance"]==s["first_opening"]+s["incoming"]-s["outgoing"]+s["reopening_adjustments"]+s["discrepancies"]
    assert client.get(BASE+path(org,k,closed["id"]+"/report/")).json()["session"]["counted"]==110000
    b,m=agent(client,org,k,["kiosks.read","cash.read","reports.read"])
    assert b.get(report_url,params).status_code==403

def test_reopening_number_resets_next_business_day(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    first=open_row(client,org,k,0)
    assert mutate(client,org,k,first,"close",counts={}).status_code==200
    second=open_row(client,org,k,0)
    assert second["session_number"]==2
    assert mutate(client,org,k,second,"close",counts={}).status_code==200
    with patch("organizations.cash_views.business_day",return_value=business_day()+timedelta(days=1)):
        current=client.get(BASE+path(org,k)).json()
        assert current["can_open"] and not current["can_reopen"] and current["previous_counted"]==0
        third=open_row(client,org,k,0)
        assert third["session_number"]==1 and third["reference"]!=first["reference"]

@pytest.mark.django_db(transaction=True)
def test_concurrent_reopen_only_one_new_session(client):
    if connection.vendor!="postgresql":pytest.skip("PostgreSQL row locks required")
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k,0)
    assert mutate(client,org,k,row,"close",counts={}).status_code==200
    cookies=client.cookies
    gate=Barrier(2)
    def attempt(_):
        close_old_connections()
        try:
            b=Client()
            b.cookies=cookies.copy()
            gate.wait(timeout=10)
            return send(b,path(org,k,"open/"),{"opening_amount":0,"previous_session_id":row["id"]}).status_code
        finally:close_old_connections()
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(attempt,range(2)))
    assert sorted(result)==[201,409]
    assert CashSession.objects.filter(kiosk=k).count()==2
    assert CashSession.objects.get(kiosk=k,closed_at__isnull=True).session_number==2


def test_independent_can_acknowledge_own_discrepancy_without_independent_approval(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k,10000)
    closed=mutate(client,org,k,row,"close",counts={},reason="Manque constaté").json()["session"]
    assert closed["can_acknowledge"] and not closed["can_approve"]
    assert mutate(client,org,k,closed,"approve",reason="Auto validation").status_code==403
    r=mutate(client,org,k,closed,"acknowledge",reason="Écart reconnu personnellement")
    assert r.status_code==200,r.content
    assert r.json()["session"]["status"]=="acknowledged"
    assert r.json()["session"]["self_acknowledged"]
    assert r.json()["session"]["difference"]==-10000

def test_independent_with_employee_cannot_self_acknowledge(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    b,m=agent(client,org,k,RIGHTS)
    row=open_row(client,org,k,10000)
    closed=mutate(client,org,k,row,"close",counts={},reason="Manque constaté").json()["session"]
    assert not closed["can_acknowledge"]
    assert mutate(client,org,k,closed,"acknowledge",reason="Auto validation").status_code==403


def test_daily_report_splits_cash_at_midnight_without_inventing_closure(client):
    from datetime import datetime,time
    from zoneinfo import ZoneInfo
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    row=open_row(client,org,k,100000)
    first=mutate(client,org,k,row,"move",direction="in",amount=20000,reason="Apport veille")
    row=first.json()["session"]
    second=mutate(client,org,k,row,"move",direction="out",amount=5000,reason="Retrait aujourd’hui")
    assert second.status_code==201,second.content
    row=second.json()["session"]
    today=business_day()
    midnight=datetime.combine(today,time.min,tzinfo=ZoneInfo("Africa/Bamako"))
    yesterday=today-timedelta(days=1)
    CashSession.objects.filter(pk=row["id"]).update(business_date=yesterday,opened_at=midnight-timedelta(hours=2))
    CashEntry.objects.filter(session_id=row["id"],direction="in").update(created_at=midnight-timedelta(hours=1))
    url=BASE+path(org,k,"daily-report/")
    before=client.get(url,{"date":yesterday.isoformat()}).json()["summary"]
    assert before["first_opening"]==100000 and before["incoming"]==20000 and before["outgoing"]==0
    assert before["has_open"] and before["ending_balance"]==120000 and before["last_counted"] is None
    after=client.get(url,{"date":today.isoformat()}).json()["summary"]
    assert after["first_opening"]==120000 and after["incoming"]==0 and after["outgoing"]==5000
    assert after["has_open"] and after["ending_balance"]==115000
    closed=mutate(client,org,k,row,"close",counts={"note_10000":11,"note_5000":1})
    assert closed.status_code==200,closed.content
    after=client.get(url,{"date":today.isoformat()}).json()["summary"]
    assert not after["has_open"] and after["last_counted"]==115000
    assert client.get(url,{"date":yesterday.isoformat()}).json()["summary"]["last_counted"] is None
