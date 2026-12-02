import pytest
from datetime import timedelta
from django.test import Client,RequestFactory
from django.utils import timezone
from django.core.exceptions import PermissionDenied
from organizations.test_organizations import make,secure,send,create_role,invite,BASE,throttle
from organizations.models import Kiosk,KioskAssignment,Membership,OrganizationEvent
from organizations.access import require_kiosk_access
from accounts.models import User
from platform_admin.models import CustomerReview
from subscriptions.models import Plan,Trial
from subscriptions.service import usage

pytestmark=pytest.mark.django_db

def ready(client,phone="70123456",limit=2):
    u,org=make(client,phone)
    secure(client,u)
    admin=User.objects.create_superuser(username="+223"+str(78000000+User.objects.count()),password="Example-123456!")
    CustomerReview.objects.create(customer=u,reviewer=admin,status="approved",reason="Test")
    p=Plan.objects.create(name="Test "+phone,monthly_price=1000,annual_price=12000,max_kiosks=limit)
    now=timezone.now()
    Trial.objects.create(organization=org,plan=p,starts_at=now,ends_at=now+timedelta(days=7),granted_by=admin)
    return u,org,p

def path(org,tail=""):
    return f"{org.pk}/kiosks/"+tail

def create(client,org,name):
    r=send(client,path(org,"create/"),{"name":name,"location":"Bamako"})
    assert r.status_code==201,r.content
    return Kiosk.objects.get(pk=r.json()["kiosk"]["id"])

def change(client,org,k,active):
    return send(client,path(org,f"{k.pk}/update/"),{"name":k.name,"location":k.location,"active":active})

def employee(owner_client,org,phone="70111111",perms=None):
    role=create_role(owner_client,org,perms if perms is not None else ["kiosks.read","cash.read"])
    browser=Client()
    u,other=make(browser,phone)
    secure(browser,u)
    token=invite(owner_client,org,role,phone)["token"]
    assert send(browser,"accept/",{"token":token}).status_code==200
    return browser,u,Membership.objects.get(user=u,organization=org),other

def assign(client,org,k,m,value=True):
    return send(client,path(org,f"{k.pk}/members/{m.pk}/"),{"assigned":value})

def test_kiosk_requires_subscription_and_mfa(client):
    u,org=make(client)
    assert send(client,path(org,"create/"),{"name":"Test"}).status_code==403
    secure(client,u)
    assert send(client,path(org,"create/"),{"name":"Test"}).status_code==409
    assert client.get(BASE+path(org)).json()["can_create"] is False

def test_kiosk_quota_reference_search_and_archive(client):
    u,org,p=ready(client,limit=1)
    first=create(client,org,"Principal")
    assert first.reference=="K-0001"
    assert send(client,path(org,"create/"),{"name":"Second"}).status_code==409
    assert change(client,org,first,False).status_code==200
    second=create(client,org,"Second")
    assert second.reference=="K-0002"
    assert change(client,org,first,True).status_code==409
    assert usage(org)["kiosks"]==1
    listing=client.get(BASE+path(org),{"q":"K-0002"}).json()
    assert listing["total"]==1 and listing["items"][0]["id"]==str(second.pk)
    assert client.get(BASE+path(org),{"state":"closed"}).json()["total"]==1
    assert Kiosk.objects.count()==2

def test_assignment_isolation_and_revocation(client):
    u,org,p=ready(client)
    first=create(client,org,"Principal")
    second=create(client,org,"Second")
    browser,agent,m,other=employee(client,org)
    assert browser.get(BASE+path(org)).json()["items"]==[]
    assert assign(client,org,first,m).status_code==200
    assert assign(client,org,first,m).status_code==200
    assert KioskAssignment.objects.count()==1
    assert OrganizationEvent.objects.filter(action="kiosk.assigned",target=m.pk,kiosk_context=first.pk).count()==1
    rows=browser.get(BASE+path(org)).json()["items"]
    assert len(rows)==1 and rows[0]["id"]==str(first.pk)
    assert "employees" not in rows[0]
    assert browser.get(BASE+path(org,f"{second.pk}/")).status_code==404
    assert browser.get(BASE+path(org,f"{first.pk}/members/")).status_code==403
    assert assign(browser,org,second,m).status_code==403
    assert assign(client,org,second,m).status_code==200
    assert len(browser.get(BASE+path(org)).json()["items"])==2
    assert assign(client,org,first,m,False).status_code==200
    assert browser.get(BASE+path(org,f"{first.pk}/")).status_code==404
    assert change(client,org,second,False).status_code==200
    assert browser.get(BASE+path(org)).json()["items"]==[]

def test_cross_tenant_kiosk_and_member_rejected(client):
    u,org,p=ready(client)
    k=create(client,org,"Principal")
    other=Client()
    other_user,other_org,other_plan=ready(other,"70111111")
    other_k=create(other,other_org,"Autre")
    other_member=Membership.objects.get(organization=other_org,user=other_user)
    assert other.get(BASE+path(org)).status_code==404
    assert client.get(BASE+path(org,f"{other_k.pk}/")).status_code==404
    assert assign(client,org,k,other_member).status_code==404
    assert change(client,org,other_k,False).status_code==404

def test_financial_guard_requires_assignment_permission_and_active_kiosk(client):
    u,org,p=ready(client)
    k=create(client,org,"Principal")
    browser,agent,m,other=employee(client,org)
    request=RequestFactory().get("/")
    request.user=agent
    request.session={"mfa_nonce":"a"*64}
    with pytest.raises(PermissionDenied):require_kiosk_access(request,org.pk,k.pk,"cash.read")
    assert assign(client,org,k,m).status_code==200
    assert require_kiosk_access(request,org.pk,k.pk,"cash.read")[1].pk==k.pk
    with pytest.raises(PermissionDenied):require_kiosk_access(request,org.pk,k.pk,"deposit.create")
    m.active=False
    m.save(update_fields=["active"])
    with pytest.raises(PermissionDenied):require_kiosk_access(request,org.pk,k.pk,"cash.read")
    m.active=True
    m.save(update_fields=["active"])
    assert change(client,org,k,False).status_code==200
    with pytest.raises(PermissionDenied):require_kiosk_access(request,org.pk,k.pk,"cash.read")

def test_expiry_blocks_creation_and_financial_access_but_allows_closure(client):
    u,org,p=ready(client)
    k=create(client,org,"Principal")
    request=RequestFactory().get("/")
    request.user=u
    request.session={"mfa_nonce":"a"*64}
    assert require_kiosk_access(request,org.pk,k.pk,"cash.read")[1].pk==k.pk
    Trial.objects.filter(organization=org).update(ends_at=timezone.now()-timedelta(seconds=1))
    assert send(client,path(org,"create/"),{"name":"Second"}).status_code==409
    with pytest.raises(PermissionDenied):require_kiosk_access(request,org.pk,k.pk,"cash.read")
    assert change(client,org,k,False).status_code==200
    assert change(client,org,k,True).status_code==409
