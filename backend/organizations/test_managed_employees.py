import pytest
from django.test import Client,RequestFactory
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from datetime import timedelta
from accounts.models import User,AccountProfile
from accounts.test_auth import post,DATA
from organizations.test_organizations import make,secure,send,create_role,invite,BASE,throttle
from organizations.test_kiosks import ready,create
from organizations.models import Membership,KioskAssignment,Organization,Invitation
from organizations.access import require_kiosk_access
from subscriptions.models import Trial
from subscriptions.service import usage
from platform_admin.views import customers

pytestmark=pytest.mark.django_db

def body(role,k,phone="70111111"):
    return {"first_name":"Agent","last_name":"Test","phone":phone,"role_id":str(role.pk),"kiosk_id":str(k.pk)}

def provision(client,org,role,k,phone="70111111"):
    r=send(client,f"{org.pk}/members/create/",body(role,k,phone))
    assert r.status_code==201,r.content
    return r.json()

def login(b,creds,password=None):
    return post(b,"login",{"phone":creds["login"],"password":password or creds["temporary_password"]})

def personal(b,creds,password="MyPersonal!456789"):
    return post(b,"employee/password",{"current_password":creds["temporary_password"],"password":password})

def test_direct_account_no_personal_organization_no_phone_verification(client):
    owner,org,p=ready(client)
    role=create_role(client,org,["kiosks.read","cash.read"])
    k=create(client,org,"Principal")
    old=Client()
    old_user,old_org=make(old,"70111111")
    invitation=invite(client,org,role,"70111111")
    count=Organization.objects.count()
    creds=provision(client,org,role,k)
    u=User.objects.get(username=creds["login"])
    m=Membership.objects.get(user=u)
    assert m.reference=="EMP-0001" and m.organization_id==org.pk
    assert KioskAssignment.objects.filter(member=m,kiosk=k).exists()
    assert Organization.objects.count()==count
    assert not customers().filter(user=u).exists()
    assert not u.is_staff and not u.is_superuser
    assert u.check_password(creds["temporary_password"]) and u.password!=creds["temporary_password"]
    assert u.account_profile.contact_phone==old_user.username
    assert Invitation.objects.get(pk=invitation["invitation"]["id"]).consumed
    assert not Membership.objects.filter(user=old_user,organization=org).exists()
    b=Client()
    r=login(b,creds)
    assert r.status_code==200,r.content
    assert r.json()["user"]["kind"]=="employee"
    assert r.json()["user"]["must_change_password"] and not r.json()["user"]["phone_verified"]
    assert b.get(BASE).status_code==403
    assert personal(b,creds).status_code==200
    assert not b.get("/api/v1/auth/session/").json()["user"]["must_change_password"]
    organizations=b.get(BASE).json()["organizations"]
    assert len(organizations)==1 and organizations[0]["id"]==str(org.pk) and not organizations[0]["founder"]
    assert b.get(BASE+f"{org.pk}/kiosks/").json()["items"][0]["id"]==str(k.pk)
    assert b.get(f"/api/v1/billing/{org.pk}/").status_code in (403,404)
    assert send(b,f"{org.pk}/roles/",{"name":"Admin","permissions":[]}).status_code==403
    assert send(b,"accept/",{"token":"x"}).status_code==403
    assert b.get(BASE+f"{old_org.pk}/").status_code==404
    assert post(b,"phone/confirm",{"code":"12345678"}).status_code==403

def test_direct_employee_requires_active_subscription_and_quota(client):
    owner,org,p=ready(client)
    role=create_role(client,org,["kiosks.read"])
    k=create(client,org,"Principal")
    p.max_employees=1
    p.save(update_fields=["max_employees"])
    provision(client,org,role,k)
    assert send(client,f"{org.pk}/members/create/",body(role,k,"70222222")).status_code==409
    assert usage(org)["employees"]==1
    p.max_employees=5
    p.save(update_fields=["max_employees"])
    assert send(client,f"{org.pk}/members/create/",body(role,k)).status_code==409
    Trial.objects.filter(organization=org).update(ends_at=timezone.now()-timedelta(seconds=1))
    assert send(client,f"{org.pk}/members/create/",body(role,k,"70222222")).status_code==409
    assert usage(org)["employees"]==1

def test_direct_employee_rejects_cross_tenant_kiosk_and_role(client):
    owner,org,p=ready(client)
    role=create_role(client,org,["kiosks.read"])
    k=create(client,org,"Principal")
    other=Client()
    _,org2,_=ready(other,"70222222")
    r2=create_role(other,org2,["kiosks.read"])
    k2=create(other,org2,"Autre")
    assert send(client,f"{org.pk}/members/create/",body(role,k2)).status_code==404
    assert send(client,f"{org.pk}/members/create/",body(r2,k)).status_code==404
    assert send(client,f"{org.pk}/members/create/",{**body(role,k),"kiosk_id":"invalid"}).status_code==400
    assert not AccountProfile.objects.filter(kind="employee").exists()

def test_reset_revokes_sessions_and_expiry_blocks_temporary_login(client):
    owner,org,p=ready(client)
    role=create_role(client,org,["kiosks.read"])
    k=create(client,org,"Principal")
    creds=provision(client,org,role,k)
    b=Client()
    assert login(b,creds).status_code==200
    assert personal(b,creds).status_code==200
    m=Membership.objects.get(pk=creds["employee"]["id"])
    url=f"{org.pk}/members/{m.pk}/reset-password/"
    assert send(b,url,{}).status_code==403
    r=send(client,url,{})
    assert r.status_code==200,r.content
    new=r.json()
    assert new["temporary_password"]!=creds["temporary_password"]
    assert b.get("/api/v1/auth/session/").json()["user"] is None
    assert login(b,creds,"MyPersonal!456789").status_code==401
    AccountProfile.objects.filter(user=m.user).update(temporary_until=timezone.now()-timedelta(seconds=1))
    assert login(b,new).status_code==403
    assert send(client,url,{}).status_code==200

def test_managed_financial_guard_requires_password_assignment_and_subscription(client):
    owner,org,p=ready(client)
    role=create_role(client,org,["kiosks.read","cash.read"])
    k=create(client,org,"Principal")
    other=create(client,org,"Second")
    creds=provision(client,org,role,k)
    user=User.objects.get(username=creds["login"])
    req=RequestFactory().get("/")
    req.user=user
    req.session={}
    with pytest.raises(PermissionDenied):require_kiosk_access(req,org.pk,k.pk,"cash.read")
    b=Client()
    assert login(b,creds).status_code==200
    assert personal(b,creds).status_code==200
    req.user=User.objects.get(pk=user.pk)
    assert require_kiosk_access(req,org.pk,k.pk,"cash.read")[1].pk==k.pk
    with pytest.raises(PermissionDenied):require_kiosk_access(req,org.pk,other.pk,"cash.read")
    with pytest.raises(PermissionDenied):require_kiosk_access(req,org.pk,k.pk,"deposit.create")
    Trial.objects.filter(organization=org).update(ends_at=timezone.now()-timedelta(seconds=1))
    with pytest.raises(PermissionDenied):require_kiosk_access(req,org.pk,k.pk,"cash.read")

def test_public_registration_cannot_create_managed_account(client):
    assert post(client,"register",{**DATA,"kind":"employee"}).status_code==400
    assert not AccountProfile.objects.exists()


def test_employee_phone_login_and_shared_identity_budget(client):
    _,org,_=ready(client)
    role=create_role(client,org,["kiosks.read"])
    k=create(client,org,"Principal")
    creds=provision(client,org,role,k)
    from unittest.mock import patch
    b=Client()
    with patch("accounts.views.allow_attempt",return_value=True) as rate:
        r=post(b,"login",{"phone":"70111111","password":creds["temporary_password"],"login_mode":"employee"})
        assert r.status_code==200,r.content
        assert r.json()["user"]["employee_login"]==creds["login"]
        assert rate.call_args.args[-1]==creds["login"]
    assert r.json()["user"]["must_change_password"]

def test_employee_phone_ambiguity_requires_wm_and_never_authenticates_founder(client):
    owner,org,_=ready(client)
    role=create_role(client,org,["kiosks.read"])
    k=create(client,org,"Principal")
    creds=provision(client,org,role,k)
    other=Client()
    _,org2,_=ready(other,"70222222")
    role2=create_role(other,org2,["kiosks.read"])
    k2=create(other,org2,"Principal")
    provision(other,org2,role2,k2)
    b=Client()
    assert post(b,"login",{"phone":"70111111","password":creds["temporary_password"],"login_mode":"employee"}).status_code==401
    assert post(b,"login",{"phone":owner.username,"password":DATA["password"],"login_mode":"employee"}).status_code==401
    assert login(b,creds).status_code==200


def test_employee_personal_password_eight_characters_preserves_validators(client):
    _,org,_=ready(client)
    role=create_role(client,org,["kiosks.read"])
    k=create(client,org,"Principal")
    creds=provision(client,org,role,k)
    b=Client()
    assert login(b,creds).status_code==200
    for weak in ("Ab!1234","12345678","password"):
        assert personal(b,creds,weak).status_code==400
    assert personal(b,creds,"Q7!zR4#v").status_code==200
    assert login(Client(),creds,"Q7!zR4#v").status_code==200
