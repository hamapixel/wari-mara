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
