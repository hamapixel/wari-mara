from uuid import uuid4
import pytest
from django.test import Client
from .test_organizations import BASE,send,throttle
from .test_kiosks import ready,create
from .test_mobile_operations import prepare,session,body,txpath
from .test_cash_register import agent,RIGHTS,open_row,mutate,path
from .test_mobile_money import add
from .models import MobileOperation,MobileMoneyAccount,CashEntry,DebtPayment,FundingMovement
from .mobile_ledger import electronic_balance

pytestmark=pytest.mark.django_db

def base(org,k):
    return f"{org.pk}/kiosks/{k.pk}/"

def credit(client,org,k,a,row,paid=6000):
    r=send(client,txpath(org,k,"deposit/"),body(a,row,10000,"CREDIT-1",client_name="Moussa",client_phone="70123458",paid_amount=paid))
    assert r.status_code==201,r.content
    return r.json()["operation"]

def test_partial_deposit_and_repayments_in_later_session(client):
    org,k,a,row=prepare(client)
    op=credit(client,org,k,a,row)
    assert op["client_phone"]=="+22370123458" and op["paid_amount"]==6000
    assert op["cash_after"]==106000 and electronic_balance(a)==90000
    root=base(org,k)
    debts=client.get(BASE+root+"debts/",{"q":"Moussa"}).json()
    assert debts["outstanding"]==4000 and debts["items"][0]["due"]==4000
    assert client.get(BASE+txpath(org,k),{"q":"70123458"}).json()["total"]==1
    assert mutate(client,org,k,session(client,org,k),"close",counts={"note_10000":10,"note_5000":1,"note_1000":1}).status_code==200
    row=open_row(client,org,k,106000)
    pay=root+"debts/"+op["id"]+"/pay/"
    payload={"request_id":str(uuid4()),"session_id":row["id"],"version":row["version"],"amount":1500}
    r=send(client,pay,payload)
    assert r.status_code==201,r.content
    assert r.json()["due"]==2500
    row=session(client,org,k)
    assert send(client,pay,{**payload,"version":row["version"]}).status_code==409
    assert send(client,pay,{**payload,"request_id":str(uuid4()),"version":row["version"],"amount":2501}).status_code==409
    assert send(client,pay,{**payload,"request_id":str(uuid4()),"version":row["version"],"amount":2500}).status_code==201
    assert session(client,org,k)["expected"]==110000 and electronic_balance(a)==90000
    assert session(client,org,k)["funds_added"]==0
    assert client.get(BASE+root+"debts/").json()["total"]==0
    assert client.get(BASE+root+"debts/",{"state":"all"}).json()["items"][0]["paid"]==10000
    assert MobileOperation.objects.count()==1 and DebtPayment.objects.count()==2 and CashEntry.objects.count()==3

def test_unpaid_deposit_validation_and_reversal(client):
    org,k,a,row=prepare(client)
    assert send(client,txpath(org,k,"deposit/"),body(a,row,10000,"BAD",paid_amount=0)).status_code==400
    assert send(client,txpath(org,k,"deposit/"),body(a,row,10000,"BAD",paid_amount=10001)).status_code==400
    op=credit(client,org,k,a,row,0)
    assert session(client,org,k)["expected"]==100000 and CashEntry.objects.count()==0
    assert electronic_balance(a)==90000
    r=send(client,txpath(org,k,op["id"]+"/reverse/"),body(a,session(client,org,k),reason="Dépôt annulé"))
    assert r.status_code==201,r.content
    assert electronic_balance(a)==100000 and client.get(BASE+base(org,k)+"debts/").json()["total"]==0

def test_repaid_credit_cannot_be_reversed_and_other_kiosk_cannot_collect(client):
    org,k,a,row=prepare(client)
    op=credit(client,org,k,a,row)
    row=session(client,org,k)
    pay=base(org,k)+"debts/"+op["id"]+"/pay/"
    payload={"request_id":str(uuid4()),"session_id":row["id"],"version":row["version"],"amount":1000}
    other=create(client,org,"Second")
    employee,_=agent(client,org,other,RIGHTS+["debt.collect"])
    assert employee.get(BASE+base(org,k)+"debts/").status_code==403
    assert send(employee,pay,payload).status_code==403
    assert send(client,pay,payload).status_code==201
    assert send(client,txpath(org,k,op["id"]+"/reverse/"),body(a,session(client,org,k),reason="Annulation refusée")).status_code==409
    assert electronic_balance(a)==90000

def test_owner_sends_cash_and_wallet_without_debit_until_cashier_receives(client):
    _,org,_=ready(client)
    org.kind="owner"
    org.save(update_fields=["kind"])
    k=create(client,org,"Principal")
    assert add(client,org,k,amount=100000).status_code==201
    a=MobileMoneyAccount.objects.get(kiosk=k)
    b,_=agent(client,org,k,RIGHTS+["funding.receive"])
    root=base(org,k)+"owner-supplies/"
    cash=send(client,root+"create/",{"request_id":str(uuid4()),"amount":20000})
    wallet=send(client,root+"create/",{"request_id":str(uuid4()),"amount":30000,"account_id":str(a.pk)})
    assert cash.status_code==wallet.status_code==201
    assert electronic_balance(a)==100000 and CashEntry.objects.count()==0 and FundingMovement.objects.count()==0
    assert b.get(BASE+root).json()["pending"]==2
    row=open_row(b,org,k,100000)
    p={"session_id":row["id"],"version":row["version"]}
    sid=cash.json()["supply"]["id"]
    assert send(client,root+sid+"/receive/",p).status_code==403
    r=send(b,root+sid+"/receive/",p)
    assert r.status_code==200,r.content
    assert r.json()["supply"]["received"] and r.json()["supply"]["receiver"]
    row=session(b,org,k)
    assert row["expected"]==120000
    assert send(b,root+sid+"/receive/",{"session_id":row["id"],"version":row["version"]}).status_code==409
    sid=wallet.json()["supply"]["id"]
    assert send(b,root+sid+"/receive/",{"session_id":row["id"],"version":row["version"]}).status_code==200
    assert session(b,org,k)["expected"]==120000 and electronic_balance(a)==130000
    assert b.get(BASE+root).json()["pending"]==0
    assert client.get(BASE+root).json()["items"][0]["received"]
    assert FundingMovement.objects.count()==2 and CashEntry.objects.count()==1

def test_supply_permission_and_wrong_kiosk(client):
    _,org,_=ready(client)
    k=create(client,org,"Principal")
    other=create(client,org,"Second")
    root=base(org,k)+"owner-supplies/"
    r=send(client,root+"create/",{"request_id":str(uuid4()),"amount":1000})
    assert r.status_code==201,r.content
    b,_=agent(client,org,other,RIGHTS+["funding.receive"])
    row=open_row(b,org,other)
    assert b.get(BASE+root).status_code==403
    assert send(b,root+r.json()["supply"]["id"]+"/receive/",{"session_id":row["id"],"version":row["version"]}).status_code==403
    assert send(b,base(org,other)+"owner-supplies/create/",{"amount":1000,"request_id":str(uuid4())}).status_code==403
    assert FundingMovement.objects.count()==0

def test_withdrawal_identifies_customer_without_creating_debt(client):
    org,k,a,row=prepare(client)
    r=send(client,txpath(org,k,"withdrawal/"),body(a,row,10000,"RETRAIT",client_name="Awa",client_phone="70123458"))
    assert r.status_code==201,r.content
    assert r.json()["operation"]["client_name"]=="Awa"
    assert electronic_balance(a)==110000 and session(client,org,k)["expected"]==90000
    assert client.get(BASE+base(org,k)+"debts/").json()["total"]==0


def test_client_directory_groups_phone_and_owner_report_counts_each_credit_once(client):
    org,k,a,row=prepare(client)
    op=credit(client,org,k,a,row)
    row=session(client,org,k)
    r=send(client,txpath(org,k,"deposit/"),body(a,row,20000,"CREDIT-2",client_name="Moussa",client_phone="70123458",paid_amount=10000))
    assert r.status_code==201,r.content
    root=base(org,k)
    row=session(client,org,k)
    assert send(client,root+"debts/"+op["id"]+"/pay/",{"request_id":str(uuid4()),"session_id":row["id"],"version":row["version"],"amount":1000}).status_code==201
    r=client.get(BASE+root+"clients/")
    assert r.status_code==200,r.content
    assert r.json()["total"]==1 and r.json()["outstanding"]==13000
    assert r.json()["items"][0]["operations"]==2
    assert client.get(BASE+root+"clients/history/",{"phone":"+22370123458"}).json()["total"]==2
    assert client.get(BASE+root+"clients/",{"q":"introuvable"}).json()["total"]==0
    report=client.get(BASE+str(org.pk)+"/clients/report/")
    assert report.status_code==200,report.content
    assert report.json()["outstanding"]==13000 and report.json()["count"]==1
    other=create(client,org,"Second")
    b,_=agent(client,org,other,RIGHTS)
    assert b.get(BASE+str(org.pk)+"/clients/report/").status_code==403
    assert b.get(BASE+root+"clients/").status_code==403

def test_payment_correction_preserves_closed_session_and_restores_debt(client):
    org,k,a,row=prepare(client)
    op=credit(client,org,k,a,row)
    root=base(org,k)
    row=session(client,org,k)
    assert send(client,root+"debts/"+op["id"]+"/pay/",{"request_id":str(uuid4()),"session_id":row["id"],"version":row["version"],"amount":1000}).status_code==201
    payment=DebtPayment.objects.get()
    row=session(client,org,k)
    assert mutate(client,org,k,row,"close",counts={"note_10000":10,"note_5000":1,"note_1000":2}).status_code==200
    new=open_row(client,org,k,107000)
    endpoint=root+"debt-payments/"+str(payment.pk)+"/correct/"
    payload={"session_id":new["id"],"version":new["version"],"reason":"Encaissement erroné"}
    r=send(client,endpoint,payload)
    assert r.status_code==201,r.content
    assert r.json()["due"]==4000
    assert session(client,org,k)["expected"]==106000
    assert electronic_balance(a)==90000
    assert client.get(BASE+root+"debts/").json()["outstanding"]==4000
    assert client.get(BASE+root+"clients/").json()["outstanding"]==4000
    assert client.get(BASE+root+"debts/"+op["id"]+"/payments/").json()["items"][0]["corrected"]
    assert send(client,endpoint,{**payload,"version":session(client,org,k)["version"]}).status_code==409
    assert CashEntry.objects.count()==3 and DebtPayment.objects.count()==1

def test_supply_cancellation_keeps_audit_and_blocks_receipt(client):
    _,org,_=ready(client)
    org.kind="owner"
    org.save(update_fields=["kind"])
    k=create(client,org,"Principal")
    root=base(org,k)+"owner-supplies/"
    r=send(client,root+"create/",{"request_id":str(uuid4()),"amount":20000})
    assert r.status_code==201,r.content
    sid=r.json()["supply"]["id"]
    b,_=agent(client,org,k,RIGHTS+["funding.receive"])
    row=open_row(b,org,k,100000)
    assert send(b,root+sid+"/cancel/",{"reason":"Envoi annulé"}).status_code==403
    assert send(client,root+sid+"/cancel/",{"reason":"Envoi annulé"}).status_code==200
    assert b.get(BASE+root).json()["pending"]==0
    assert b.get(BASE+root).json()["items"][0]["cancelled"]
    assert send(b,root+sid+"/receive/",{"session_id":row["id"],"version":row["version"]}).status_code==409
    assert send(client,root+sid+"/cancel/",{"reason":"Envoi annulé"}).status_code==409
    assert FundingMovement.objects.count()==CashEntry.objects.count()==0

def test_cashier_summary_uses_current_ledger_and_receivables(client):
    org,k,a,row=prepare(client)
    credit(client,org,k,a,row)
    root=base(org,k)
    r=client.get(BASE+root+"cashier-summary/")
    assert r.status_code==200,r.content
    assert r.json()=={"wallets":[{"operator":"orange","balance":90000}],"outstanding":4000,"pending":0}
