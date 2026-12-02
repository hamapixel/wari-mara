import json
from unittest.mock import patch
import pytest
from django.test import Client
from accounts.models import AccountSecurity, User
from accounts.test_auth import DATA, post
from organizations.models import Organization, Membership, Role, Invitation, OrganizationEvent
from organizations.access import require_financial_access
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from datetime import timedelta

pytestmark = pytest.mark.django_db
BASE = "/api/v1/organizations/"

@pytest.fixture(autouse=True)
def throttle():
    with patch("accounts.views.allow_attempt",return_value=True):
        yield

def make(client,phone="70123456",**kwargs):
    assert post(client,"register",{**DATA,"phone":phone,**kwargs}).status_code==201
    user=User.objects.get(username="+223"+phone)
    return user, Organization.objects.get(founder=user)

def secure(client,user,mfa=True):
    state,_=AccountSecurity.objects.get_or_create(user=user)
    state.verified_phone=user.username
    if mfa:
        state.totp_nonce="a"*64
    state.save()
    session=client.session
    if mfa:
        session["mfa_nonce"]=state.totp_nonce
    session.save()

def send(client,path,data):
    return client.post(BASE+path,json.dumps(data),content_type="application/json")

def create_role(client,org,permissions=None):
    response=send(client,f"{org.pk}/roles/",{"name":"Caissier","permissions":permissions if permissions is not None else ["deposit.create","team.read"]})
    assert response.status_code==200,response.content
    return Role.objects.get(pk=response.json()["role"]["id"])

def invite(client,org,role,phone):
    r=send(client,f"{org.pk}/invitations/",{"phone":phone,"role_id":str(role.pk)})
    assert r.status_code==201,r.content
    return r.json()

def test_registration_creates_foundation(client):
    user,org=make(client)
    assert org.name==DATA["activity_name"]
    assert Membership.objects.filter(organization=org,user=user,active=True).count()==1
    data=client.get(BASE).json()
    assert data["organizations"][0]["founder"]
    assert data["organizations"][0]["access"]=="pending"
    assert not data["strong"]

def test_unauthenticated_and_cross_tenant(client):
    assert client.get(BASE).status_code==401
    _,org=make(client)
    other=Client()
    user,other_org=make(other,"70111111")
    secure(other,user)
    assert other.get(BASE+str(org.pk)+"/").status_code==404
    assert send(other,f"{org.pk}/roles/",{"name":"X","permissions":[]}).status_code==404
    assert [x["id"] for x in other.get(BASE).json()["organizations"]]==[str(other_org.pk)]

def test_founder_requires_mfa_and_phone(client):
    user,org=make(client)
    data={"name":"Caissier","permissions":["deposit.create"]}
    assert send(client,f"{org.pk}/roles/",data).status_code==403
    secure(client,user,mfa=False)
    assert send(client,f"{org.pk}/roles/",data).status_code==403
    secure(client,user)
    assert send(client,f"{org.pk}/roles/",data).status_code==200
    assert OrganizationEvent.objects.filter(organization=org,action="role.created").exists()

def test_role_validation_and_cross_role(client):
    user,org=make(client)
    secure(client,user)
    role=create_role(client,org)
    assert send(client,f"{org.pk}/roles/",{"name":"Admin","permissions":["roles.manage"]}).status_code==400
    other=Client()
    other_user,other_org=make(other,"70111111")
    secure(other,other_user)
    assert send(other,f"{other_org.pk}/roles/{role.pk}/",{"name":"Vol","permissions":[]}).status_code==404
    assert send(other,f"{other_org.pk}/invitations/",{"phone":"70222222","role_id":str(role.pk)}).status_code==404

def test_invitation_bound_to_verified_phone_and_once(client):
    owner,org=make(client)
    secure(client,owner)
    role=create_role(client,org)
    inv=invite(client,org,role,"70111111")
    assert Invitation.objects.get(pk=inv["invitation"]["id"]).digest!=inv["token"]
    other=Client()
    employee,_=make(other,"70111111")
    assert send(other,"accept/",{"token":inv["token"]}).status_code==403
    wrong=Client()
    w,_=make(wrong,"70222222")
    secure(wrong,w)
    assert send(wrong,"accept/",{"token":inv["token"]}).status_code==404
    secure(other,employee)
    assert send(other,"accept/",{"token":inv["token"]}).status_code==200
    assert send(other,"accept/",{"token":inv["token"]}).status_code==404
    data=other.get(BASE+str(org.pk)+"/").json()
    assert not data["organization"]["founder"]
    assert "deposit.create" in data["organization"]["permissions"]
    assert not data["invitations"]
    assert all(m["phone"] is None for m in data["members"])
    assert send(other,f"{org.pk}/roles/",{"name":"Escalade","permissions":[]}).status_code==403

def test_suspend_and_permission_changes_apply_immediately(client):
    owner,org=make(client)
    secure(client,owner)
    role=create_role(client,org)
    employee_client=Client()
    employee,_=make(employee_client,"70111111")
    secure(employee_client,employee)
    inv=invite(client,org,role,"70111111")
    assert send(employee_client,"accept/",{"token":inv["token"]}).status_code==200
    m=Membership.objects.get(organization=org,user=employee)
    assert send(client,f"{org.pk}/roles/{role.pk}/",{"name":"Caissier","permissions":[]}).status_code==200
    assert employee_client.get(BASE+str(org.pk)+"/").json()["organization"]["permissions"]==[]
    assert send(client,f"{org.pk}/members/{m.pk}/",{"role_id":str(role.pk),"active":False}).status_code==200
    assert employee_client.get(BASE+str(org.pk)+"/").status_code==404
    founder=Membership.objects.get(organization=org,user=owner)
    assert send(client,f"{org.pk}/members/{founder.pk}/",{"role_id":str(role.pk),"active":False}).status_code==403

def test_cancel_and_expiry(client):
    owner,org=make(client)
    secure(client,owner)
    role=create_role(client,org)
    employee_client=Client()
    employee,_=make(employee_client,"70111111")
    secure(employee_client,employee)
    i=invite(client,org,role,"70111111")
    assert send(client,f"{org.pk}/invitations/{i['invitation']['id']}/cancel/",{}).status_code==200
    assert send(employee_client,"accept/",{"token":i["token"]}).status_code==404
    i=invite(client,org,role,"70111111")
    Invitation.objects.filter(pk=i["invitation"]["id"]).update(expires_at=timezone.now()-timedelta(seconds=1))
    assert send(employee_client,"accept/",{"token":i["token"]}).status_code==404

def test_csrf_and_financial_barrier():
    client=Client(enforce_csrf_checks=True)
    assert send(client,"accept/",{"token":"fake"}).status_code==403
    with pytest.raises(PermissionDenied):
        require_financial_access(None,None,"deposit.create")


def test_member_directory_paginates_and_searches_beyond_old_limit(client):
    owner,org=make(client)
    secure(client,owner)
    role=create_role(client,org)
    users=[User(username=f"+22372{i:06d}",first_name="Agent",last_name=f"Equipe {i:03d}") for i in range(205)]
    User.objects.bulk_create(users)
    Membership.objects.bulk_create([Membership(organization=org,user=u,role=role) for u in users])
    url=BASE+f"{org.pk}/members/"
    result=client.get(url).json()
    assert result["total"]==206 and result["pages"]==21
    assert len(result["members"])==10
    last=client.get(url,{"page":21}).json()
    assert len(last["members"])==6
    assert not {m["id"] for m in result["members"]} & {m["id"] for m in last["members"]}
    assert client.get(url,{"page":999}).json()["page"]==21
    found=client.get(url,{"q":"Equipe 204"}).json()
    assert found["total"]==1 and found["members"][0]["name"]=="Agent Equipe 204"
    assert client.get(url,{"q":"+223 72000204"}).json()["total"]==1
    assert client.get(url,{"q":"Caissier"}).json()["total"]==205
    assert client.get(url,{"q":"introuvable"}).json()["members"]==[]
    assert client.get(url,{"page":0}).status_code==400
    assert client.get(url,{"q":"x"*121}).status_code==400

def test_directory_scope_and_private_phone_search(client):
    owner,org=make(client)
    secure(client,owner)
    role=create_role(client,org)
    employee_client=Client()
    employee,other_org=make(employee_client,"70111111")
    secure(employee_client,employee)
    inv=invite(client,org,role,"70111111")
    assert send(employee_client,"accept/",{"token":inv["token"]}).status_code==200
    url=BASE+f"{org.pk}/members/"
    rows=employee_client.get(url).json()["members"]
    assert len(rows)==2 and all(m["phone"] is None for m in rows)
    assert employee_client.get(url,{"q":owner.username}).json()["total"]==0
    assert client.get(BASE+f"{other_org.pk}/members/").status_code==404
    role.permissions=[]
    role.save(update_fields=["permissions"])
    assert employee_client.get(url).status_code==403

def test_directory_requires_verified_mfa_session(client):
    user,org=make(client)
    url=BASE+f"{org.pk}/members/"
    assert client.get(url).status_code==403
    secure(client,user,mfa=False)
    assert client.get(url).status_code==403
    secure(client,user)
    assert client.get(url).status_code==200
