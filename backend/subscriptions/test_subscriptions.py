import uuid
from datetime import datetime, timezone as tz, timedelta
from django.test import Client, RequestFactory
from django.core.exceptions import PermissionDenied
from django.utils import timezone
import pytest
from accounts.models import User, AccountSecurity
from accounts.test_auth import DATA, post
from platform_admin.models import CustomerReview
from platform_admin.test_platform import setup, provision, login, BASE
from organizations.models import Organization
from organizations.access import require_financial_access
from .models import Plan, CashReceipt, SubscriptionPeriod
from .service import access_data, add_months

pytestmark=pytest.mark.django_db
B=BASE+"billing/"

def send(client,path,data):
    return client.post(B+path,data,content_type="application/json")

def customer(admin,approved=True):
    c=Client()
    assert post(c,"register",DATA).status_code==201
    u=User.objects.get(pk=c.get("/api/v1/auth/session/").json()["user"]["id"])
    org=Organization.objects.get(founder=u)
    if approved:
        AccountSecurity.objects.update_or_create(user=u,defaults={"verified_phone":u.username})
        CustomerReview.objects.create(customer=u,reviewer=admin,status="approved",reason="Test")
    return c,u,org

def setup_billing(client,approved=True):
    admin=provision()
    c,u,org=customer(admin,approved)
    assert login(client,admin).status_code==200
    response=send(client,"plans/create/",{"name":"Essentiel","monthly_price":5000,"annual_price":50000,"active":True})
    assert response.status_code==200,response.content
    plan=Plan.objects.get(pk=response.json()["plan"]["id"])
    return c,u,org,plan

def body(org,plan,**overrides):
    return {"organization_id":str(org.pk),"plan_id":str(plan.pk),"request_id":str(uuid.uuid4()),"months":1,"amount":plan.monthly_price,"method":"cash",**overrides}

def collect(client,org,plan,**overrides):
    response=send(client,"receipts/collect/",body(org,plan,**overrides))
    assert response.status_code==201,response.content
    return response.json()["receipt"]

def test_plans_and_cash_only(client):
    c,u,org,p=setup_billing(client)
    assert send(c,"plans/create/",{"name":"Faux","monthly_price":1,"annual_price":1}).status_code==403
    assert send(client,"plans/create/",{"name":"Faux","monthly_price":True,"annual_price":1}).status_code==400
    assert send(client,"receipts/collect/",body(org,p,method="wave")).status_code==400
    assert send(client,"receipts/collect/",body(org,p,amount=1)).status_code==409
    assert CashReceipt.objects.count()==0

def test_cash_does_not_activate_and_retry_does_not_duplicate(client):
    c,u,org,p=setup_billing(client)
    data=body(org,p)
    first=send(client,"receipts/collect/",data)
    assert first.status_code==201
    assert send(client,"receipts/collect/",data).json()["receipt"]["id"]==first.json()["receipt"]["id"]
    assert send(client,"receipts/collect/",{**data,"amount":10}).status_code==409
    assert send(client,"receipts/collect/",body(org,p)).status_code==409
    assert CashReceipt.objects.count()==1
    assert access_data(org)["access"]=="pending"
    assert client.get(B+"overview/").json()["month_cash"]==5000
    rid=first.json()["receipt"]["id"]
    assert c.get(B+f"receipts/{rid}/").status_code==403
    assert send(c,f"receipts/{rid}/activate/",{}).status_code==403
    assert send(client,f"receipts/{rid}/activate/",{}).status_code==200
    assert send(client,f"receipts/{rid}/activate/",{}).status_code==200
    assert SubscriptionPeriod.objects.count()==1
    assert access_data(org)["access"]=="active"
    assert c.get("/api/v1/organizations/").json()["organizations"][0]["access"]=="active"
    assert client.get(B+"overview/").json()["active"]==1

def test_review_and_suspension_are_required(client):
    c,u,org,p=setup_billing(client,approved=False)
    assert send(client,"receipts/collect/",body(org,p)).status_code==409
    AccountSecurity.objects.update_or_create(user=u,defaults={"verified_phone":u.username})
    assert send(client,"receipts/collect/",body(org,p)).status_code==409
    CustomerReview.objects.create(customer=u,reviewer=User.objects.get(is_superuser=True),status="approved",reason="Test")
    receipt=collect(client,org,p)
    User.objects.filter(pk=u.pk).update(is_active=False)
    assert send(client,f"receipts/{receipt['id']}/activate/",{}).status_code==409
    assert not SubscriptionPeriod.objects.exists()
    User.objects.filter(pk=u.pk).update(is_active=True)
    assert send(client,f"receipts/{receipt['id']}/activate/",{}).status_code==200
    CustomerReview.objects.filter(customer=u).update(status="rejected")
    org.refresh_from_db()
    assert access_data(org)["access"]=="blocked"

def test_renewal_price_snapshot_and_expiration(client):
    c,u,org,p=setup_billing(client)
    first=collect(client,org,p)
    assert send(client,f"receipts/{first['id']}/activate/",{}).status_code==200
    previous=SubscriptionPeriod.objects.get(receipt_id=first["id"])
    second=collect(client,org,p,months=12,amount=50000)
    assert send(client,f"plans/{p.pk}/",{"name":"Pro","monthly_price":9000,"annual_price":90000,"active":False}).status_code==200
    assert send(client,f"receipts/{second['id']}/activate/",{}).status_code==200
    new=SubscriptionPeriod.objects.get(receipt_id=second["id"])
    assert new.starts_at==previous.ends_at
    assert new.ends_at==add_months(previous.ends_at,12)
    assert new.receipt.amount==50000 and new.receipt.plan_name=="Essentiel"
    assert access_data(org,now=new.ends_at)["access"]=="expired"

def test_entitlement_guard_checks_tenant_permission_and_time(client):
    c,u,org,p=setup_billing(client)
    request=RequestFactory().get("/")
    request.user=u
    request.session={}
    with pytest.raises(PermissionDenied):
        require_financial_access(request,org.pk,"cash.read")
    r=collect(client,org,p)
    assert send(client,f"receipts/{r['id']}/activate/",{}).status_code==200
    assert require_financial_access(request,org.pk,"cash.read").user_id==u.pk
    with pytest.raises(PermissionDenied):
        require_financial_access(request,uuid.uuid4(),"cash.read")
    with pytest.raises(PermissionDenied):
        require_financial_access(request,org.pk,"not.a.permission")
    period=SubscriptionPeriod.objects.get()
    now=timezone.now()
    SubscriptionPeriod.objects.filter(pk=period.pk).update(starts_at=now-timedelta(days=2),ends_at=now-timedelta(days=1))
    with pytest.raises(PermissionDenied):
        require_financial_access(request,org.pk,"cash.read")

def test_calendar_months_clamp_leap_year():
    d=datetime(2028,1,31,12,tzinfo=tz.utc)
    assert add_months(d,1)==datetime(2028,2,29,12,tzinfo=tz.utc)
    assert add_months(datetime(2028,2,29,12,tzinfo=tz.utc),12)==datetime(2029,2,28,12,tzinfo=tz.utc)


def test_receipt_detail_returns_fresh_activation_and_protects_access(client):
    c,u,org,p=setup_billing(client)
    r=collect(client,org,p)
    url=B+f"receipts/{r['id']}/"
    assert Client().get(url).status_code==403
    assert c.get(url).status_code==403
    first=client.get(url)
    assert first.status_code==200 and first.json()["receipt"]["activated"] is False
    assert "no-store" in first.headers["Cache-Control"]
    assert send(client,f"receipts/{r['id']}/activate/",{}).status_code==200
    fresh=client.get(url).json()["receipt"]
    assert fresh["id"]==r["id"] and fresh["amount"]==r["amount"]
    assert fresh["activated"] and fresh["starts_at"] and fresh["ends_at"]
    assert client.get(B+f"receipts/{uuid.uuid4()}/").status_code==404


def test_trial_is_manual_unique_and_converts_to_paid(client):
    from .models import Trial
    c,u,org,p=setup_billing(client)
    data={"organization_id":str(org.pk)}
    assert send(client,"trial/grant/",data).status_code==409
    assert send(client,"policy/save/",{"trial_days":91,"trial_plan":str(p.pk)}).status_code==400
    assert send(client,"policy/save/",{"trial_days":14,"trial_plan":str(p.pk)}).status_code==200
    assert send(c,"trial/grant/",data).status_code==403
    assert send(client,"trial/grant/",data).status_code==201
    assert send(client,"trial/grant/",data).status_code==409
    t=Trial.objects.get(organization=org)
    assert t.ends_at-t.starts_at==timedelta(days=14)
    assert access_data(org)["access"]=="trial"
    assert access_data(org,now=t.ends_at)["access"]=="expired"
    assert not CashReceipt.objects.exists()
    r=collect(client,org,p)
    assert access_data(org)["access"]=="trial"
    assert send(client,f"receipts/{r['id']}/activate/",{}).status_code==200
    t.refresh_from_db()
    assert t.converted_at and access_data(org)["access"]=="active"

def test_dynamic_quota_role_and_employee_guard(client):
    from organizations.test_organizations import secure
    from organizations.models import Role,Membership
    from .service import capacity_available,require_capacity
    c,u,org,p=setup_billing(client)
    assert send(client,f"plans/{p.pk}/",{"name":p.name,"monthly_price":5000,"annual_price":50000,"max_employees":0,"max_roles":1,"max_kiosks":1}).status_code==200
    assert send(client,"policy/save/",{"trial_days":7,"trial_plan":str(p.pk)}).status_code==200
    assert send(client,"trial/grant/",{"organization_id":str(org.pk)}).status_code==201
    secure(c,u)
    url=f"/api/v1/organizations/{org.pk}/roles/"
    assert c.post(url,{"name":"Agent","permissions":[]},content_type="application/json").status_code==200
    assert c.post(url,{"name":"Autre","permissions":[]},content_type="application/json").status_code==409
    assert not capacity_available(org,"employees")
    with pytest.raises(PermissionDenied):
        require_capacity(org,"kiosks",used=1)
    assert send(client,f"plans/{p.pk}/",{"name":p.name,"monthly_price":5000,"annual_price":50000,"max_roles":2}).status_code==200
    assert c.post(url,{"name":"Autre","permissions":[]},content_type="application/json").status_code==200
    assert Role.objects.filter(organization=org).count()==2
    role=Role.objects.filter(organization=org).first()
    employee=User.objects.create_user(username="+22370988888",password="Example-123456!")
    Membership.objects.create(organization=org,user=employee,role=role,active=False)
    m=Membership.objects.get(user=employee,organization=org)
    assert c.post(f"/api/v1/organizations/{org.pk}/members/{m.pk}/",{"active":True,"role_id":str(role.pk)},content_type="application/json").status_code==409

def test_refund_is_a_separate_immutable_cash_record(client):
    from .models import CashRefund
    c,u,org,p=setup_billing(client)
    r=collect(client,org,p)
    path=f"receipts/{r['id']}/refund/"
    assert send(client,path,{"reason":"Erreur","cash_returned":False}).status_code==400
    assert send(c,path,{"reason":"Erreur","cash_returned":True}).status_code==403
    assert send(client,path,{"reason":"Erreur","cash_returned":True}).status_code==200
    assert send(client,path,{"reason":"Erreur","cash_returned":True}).status_code==200
    assert CashRefund.objects.count()==1 and CashReceipt.objects.count()==1
    assert send(client,f"receipts/{r['id']}/activate/",{}).status_code==409
    assert client.get(B+"receipts/"+r["id"]+"/").json()["receipt"]["refund"]["amount"]==5000
    report=client.get(B+"report/").json()
    assert report["gross"]==5000 and report["refunds"]==5000 and report["net"]==0
    r2=collect(client,org,p)
    assert send(client,f"receipts/{r2['id']}/activate/",{}).status_code==200
    assert send(client,f"receipts/{r2['id']}/refund/",{"reason":"Retour","cash_returned":True}).status_code==200
    assert access_data(org)["access"]!="active"
    assert SubscriptionPeriod.objects.count()==1

def test_refund_cannot_create_gap_in_renewal_chain(client):
    c,u,org,p=setup_billing(client)
    first=collect(client,org,p)
    assert send(client,f"receipts/{first['id']}/activate/",{}).status_code==200
    second=collect(client,org,p)
    assert send(client,f"receipts/{second['id']}/activate/",{}).status_code==200
    assert send(client,f"receipts/{first['id']}/refund/",{"reason":"Retour","cash_returned":True}).status_code==409
    assert send(client,f"receipts/{second['id']}/refund/",{"reason":"Retour","cash_returned":True}).status_code==200
    assert access_data(org)["access"]=="active"

def test_reminders_are_idempotent_and_tenant_scoped(client):
    from .reminders import generate_reminders
    from .models import ExpiryReminder,Trial
    c,u,org,p=setup_billing(client)
    assert send(client,"policy/save/",{"trial_days":7,"trial_plan":str(p.pk)}).status_code==200
    assert send(client,"trial/grant/",{"organization_id":str(org.pk)}).status_code==201
    end=Trial.objects.get(organization=org).ends_at
    assert generate_reminders(end-timedelta(days=6))==1
    assert generate_reminders(end-timedelta(days=6))==0
    assert generate_reminders(end-timedelta(hours=12))==1
    assert generate_reminders(end)==1
    assert ExpiryReminder.objects.filter(organization=org).count()==3
    assert c.get(f"/api/v1/billing/{org.pk}/").json()["reminders"]
    assert Client().get(f"/api/v1/billing/{org.pk}/").status_code==401
    assert client.get(f"/api/v1/billing/{org.pk}/").status_code==401

def test_client_receipt_history_and_cross_organization(client):
    from organizations.test_organizations import make
    c,u,org,p=setup_billing(client)
    other=Client()
    other_user,other_org=make(other,"70111111")
    r=collect(client,org,p)
    base=f"/api/v1/billing/{org.pk}/receipts/"
    assert c.get(base).json()["total"]==1
    assert c.get(base+r["id"]+"/").json()["receipt"]["id"]==r["id"]
    assert other.get(base).status_code==404
    assert other.get(f"/api/v1/billing/{other_org.pk}/receipts/{r['id']}/").status_code==404
    assert c.get(B+"report/").status_code==403
    assert client.get(B+"report/?start=2020-01-01&end=2026-01-01").status_code==400


def test_receipt_public_reference_is_sequential_stable_and_searchable(client):
    from .models import ReceiptSequence
    c,u,org,p=setup_billing(client)
    data=body(org,p)
    first=send(client,"receipts/collect/",data)
    assert first.status_code==201
    r=first.json()["receipt"]
    year=CashReceipt.objects.get(pk=r["id"]).received_at.year
    assert r["reference"]==f"WM-{year}-000001"
    assert send(client,"receipts/collect/",data).json()["receipt"]["reference"]==r["reference"]
    assert send(client,f"receipts/{r['id']}/activate/",{}).json()["receipt"]["reference"]==r["reference"]
    second=collect(client,org,p)
    assert second["reference"]==f"WM-{year}-000002"
    assert ReceiptSequence.objects.get(pk=year).last_number==2
    assert client.get(B+"receipts/",{"q":r["reference"]}).json()["total"]==1
    assert c.get(f"/api/v1/billing/{org.pk}/receipts/",{"q":r["reference"]}).json()["items"][0]["reference"]==r["reference"]
    assert send(client,f"receipts/{second['id']}/refund/",{"reason":"Retour","cash_returned":True}).json()["receipt"]["reference"]==second["reference"]
    third=collect(client,org,p)
    assert third["reference"]==f"WM-{year}-000003"

def test_receipt_sequence_restarts_each_calendar_year(client):
    from .models import ReceiptSequence
    c,u,org,p=setup_billing(client)
    admin=User.objects.get(is_superuser=True)
    def create(year):
        return CashReceipt.objects.create(request_id=uuid.uuid4(),organization=org,plan=p,plan_name=p.name,months=1,amount=p.monthly_price,received_by=admin,received_at=datetime(year,1,1,tzinfo=tz.utc))
    assert create(2026).reference=="WM-2026-000001"
    assert create(2027).reference=="WM-2027-000001"
    assert create(2026).reference=="WM-2026-000002"
    assert ReceiptSequence.objects.count()==2

def test_trial_only_formula_has_no_cash_payment_and_immutable_type(client):
    c,u,org,p=setup_billing(client)
    data={"name":"Gratuit","monthly_price":0,"annual_price":0,"trial_only":True,"max_employees":1}
    assert send(client,"plans/create/",{**data,"trial_only":False}).status_code==400
    assert send(client,"plans/create/",{**data,"monthly_price":1}).status_code==400
    response=send(client,"plans/create/",data)
    assert response.status_code==200
    free=Plan.objects.get(pk=response.json()["plan"]["id"])
    assert free.trial_only and free.max_employees==1
    assert send(client,f"plans/{free.pk}/",{**data,"trial_only":False,"monthly_price":1,"annual_price":12}).status_code==409
    assert send(client,"receipts/collect/",body(org,free,amount=1)).status_code==404
    assert send(client,"receipts/collect/",body(org,free,amount=0)).status_code==400
    assert send(client,"policy/save/",{"trial_days":14,"trial_plan":str(free.pk)}).status_code==200
    assert send(client,"trial/grant/",{"organization_id":str(org.pk)}).status_code==201
    assert access_data(org)["access"]=="trial"
    assert not CashReceipt.objects.exists()
    assert all(x["id"]!=str(free.pk) for x in c.get(f"/api/v1/billing/{org.pk}/").json()["plans"])
