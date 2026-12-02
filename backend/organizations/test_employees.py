from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from django.db import connection,close_old_connections
from django.test import Client
from organizations.test_organizations import make,secure,send,create_role,invite,BASE,throttle
from organizations.test_kiosks import ready,create,employee,assign
from organizations.models import Membership,KioskAssignment
from subscriptions.service import usage

pytestmark=pytest.mark.django_db

def test_employee_number_stable_and_searchable(client):
    owner,org,p=ready(client)
    browser,u,m,other=employee(client,org)
    assert m.reference=="EMP-0001"
    assert Membership.objects.get(organization=org,user=owner).reference is None
    role=m.role
    b2=Client()
    u2,_=make(b2,"70222222")
    secure(b2,u2)
    token=invite(client,org,role,"70222222")["token"]
    assert send(b2,"accept/",{"token":token}).status_code==200
    m2=Membership.objects.get(organization=org,user=u2)
    assert m2.reference=="EMP-0002"
    result=client.get(BASE+f"{org.pk}/members/",{"q":"EMP-0002"}).json()
    assert result["total"]==1 and result["members"][0]["reference"]==m2.reference
    assert send(client,f"{org.pk}/members/{m.pk}/",{"role_id":str(role.pk),"active":False}).status_code==200
    m.refresh_from_db()
    assert m.reference=="EMP-0001"
    assert send(client,f"{org.pk}/invitations/",{"phone":u.username,"role_id":str(role.pk)}).status_code==409

def test_employee_profile_requires_founder_and_same_tenant(client):
    owner,org,p=ready(client)
    browser,u,m,other=employee(client,org)
    k=create(client,org,"Principal")
    assert assign(client,org,k,m).status_code==200
    url=BASE+f"{org.pk}/members/{m.pk}/"
    data=client.get(url+"profile/").json()
    assert data["employee"]["reference"]=="EMP-0001"
    assert data["permissions"]==["cash.read","kiosks.read"]
    assert data["assigned_count"]==1
    assert client.get(url+"kiosks/",{"state":"assigned"}).json()["items"][0]["assigned"]
    assert browser.get(url+"profile/").status_code==403
    assert browser.get(url+"kiosks/").status_code==403
    assert client.get(BASE+f"{other.pk}/members/{m.pk}/profile/").status_code==404
    assert Client().get(url+"profile/").status_code==401
    assert assign(client,org,k,m,False).status_code==200
    assert not KioskAssignment.objects.filter(member=m).exists()
    assert client.get(url+"profile/").json()["assigned_count"]==0
    assert client.get(url+"kiosks/",{"state":"assigned"}).json()["total"]==0

def test_invitation_quota_and_reactivation(client):
    owner,org,p=ready(client)
    p.max_employees=1
    p.save(update_fields=["max_employees"])
    browser,u,m,other=employee(client,org)
    role=m.role
    assert send(client,f"{org.pk}/invitations/",{"phone":"70222222","role_id":str(role.pk)}).status_code==409
    assert send(client,f"{org.pk}/members/{m.pk}/",{"role_id":str(role.pk),"active":False}).status_code==200
    b2=Client()
    u2,_=make(b2,"70222222")
    secure(b2,u2)
    token=invite(client,org,role,"70222222")["token"]
    assert send(b2,"accept/",{"token":token}).status_code==200
    assert send(client,f"{org.pk}/members/{m.pk}/",{"role_id":str(role.pk),"active":True}).status_code==409
    assert usage(org)["employees"]==1

@pytest.mark.django_db(transaction=True)
def test_concurrent_acceptance_cannot_exceed_quota(client):
    if connection.vendor!="postgresql":pytest.skip("PostgreSQL row locks required")
    owner,org,p=ready(client)
    p.max_employees=1
    p.save(update_fields=["max_employees"])
    role=create_role(client,org,["kiosks.read"])
    pending=[]
    for phone in ("70111111","70222222"):
        b=Client()
        u,_=make(b,phone)
        secure(b,u)
        pending.append((b,invite(client,org,role,phone)["token"]))
    gate=Barrier(2)
    def accept(pair):
        close_old_connections()
        try:
            gate.wait(timeout=10)
            return send(pair[0],"accept/",{"token":pair[1]}).status_code
        finally:
            close_old_connections()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(accept,pending))
    assert sorted(results)==[200,409]
    assert usage(org)["employees"]==1
    assert list(Membership.objects.filter(organization=org).exclude(user=owner).values_list("number",flat=True))==[1]
