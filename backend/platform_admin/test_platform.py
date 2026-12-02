import time
from unittest.mock import patch
import pytest
from django.test import Client
from accounts.models import User,AccountSecurity
from accounts.test_auth import DATA,post
from platform_admin.security import code_at
from platform_admin.models import PlatformEvent

pytestmark=pytest.mark.django_db
BASE="/api/v1/platform/"
PASSWORD="Platform!Test-4822"

@pytest.fixture(autouse=True)
def setup(settings):
    settings.PLATFORM_FACTOR_KEY="test-only-platform-factor-key-0123456789abcdef"
    with patch("accounts.views.allow_attempt",return_value=True):
        yield

def provision():
    u=User.objects.create_superuser(username="+22370999999",password=PASSWORD,email="")
    AccountSecurity.objects.create(user=u,totp_nonce="b"*64)
    return u

def login(client,user,step=None,**overrides):
    step=int(time.time())//30 if step is None else step
    data={"phone":user.username,"password":PASSWORD,"otp":code_at(user.pk,"b"*64,step),**overrides}
    return client.post(BASE+"login/",data,content_type="application/json")

def test_anonymous_and_customer_denied(client):
    assert client.get(BASE+"dashboard/").status_code==403
    assert post(client,"register",DATA).status_code==201
    assert client.get(BASE+"customers/").status_code==403
    assert client.get(BASE+"organizations/").status_code==403
    assert client.get(BASE+"audit/").status_code==403
    assert client.get(BASE+"session/").json()["admin"] is None
    post(client,"logout",{})
    assert client.post(BASE+"login/",{"phone":DATA["phone"],"password":DATA["password"],"otp":"123456"},content_type="application/json").status_code==401

def test_admin_requires_factor_and_rejects_replay(client):
    u=provision()
    step=int(time.time())//30
    with patch("platform_admin.security.time.time",return_value=step*30):
        assert login(client,u,step,otp="invalid").status_code==400
        assert login(client,u,step,password="wrong").status_code==401
        assert login(client,u,step).status_code==200
        assert client.get(BASE+"dashboard/").status_code==200
        assert client.get("/api/v1/organizations/").status_code==401
        assert client.post(BASE+"logout/",{},content_type="application/json").status_code==200
        assert login(client,u,step).status_code==401
    assert PlatformEvent.objects.filter(action="login.success",actor=u).count()==1

def test_expired_or_revoked_admin(client):
    u=provision()
    assert login(client,u).status_code==200
    from django.contrib.sessions.backends.db import SessionStore
    s=SessionStore(session_key=client.cookies["warimara_platform_session"].value)
    s["platform_issued"]=int(time.time())-1801
    s.save()
    assert client.get(BASE+"dashboard/").status_code==403
    assert client.get(BASE+"session/").json()["admin"] is None

def test_role_revocation_checked_on_each_request(client):
    u=provision()
    assert login(client,u).status_code==200
    User.objects.filter(pk=u.pk).update(is_superuser=False)
    assert client.get(BASE+"customers/").status_code==403

def test_password_only_staff_session_denied(client):
    u=provision()
    client.force_login(u)
    assert client.get(BASE+"dashboard/").status_code==403

def test_real_dashboard_and_search(client):
    customer=Client()
    assert post(customer,"register",DATA).status_code==201
    u=provision()
    assert login(client,u).status_code==200
    stats=client.get(BASE+"dashboard/").json()
    assert stats=={"customers":1,"organizations":1,"verified":0,"unverified":1,"disabled":0}
    result=client.get(BASE+"customers/",{"q":DATA["activity_name"]}).json()
    assert result["total"]==1
    assert "password" not in result["items"][0] and "totp_nonce" not in result["items"][0]
    assert client.get(BASE+"customers/",{"q":"absent"}).json()["total"]==0
    assert client.get(BASE+"organizations/").json()["items"][0]["access"]=="pending"
    assert client.get(BASE+"audit/").json()["total"]>=3

def test_missing_secret_fails_closed(client,settings):
    settings.PLATFORM_FACTOR_KEY=""
    assert client.get(BASE+"session/").json()["configured"] is False
    assert client.post(BASE+"login/",{},content_type="application/json").status_code==503

def test_csrf_required():
    client=Client(enforce_csrf_checks=True)
    assert client.post(BASE+"login/",{},content_type="application/json").status_code==403


def test_rotate_platform_factor_invalidates_existing_session(client):
    import io
    from django.core.management import call_command
    from django.core.management.base import CommandError
    u=provision()
    step=int(time.time())//30
    with patch("platform_admin.security.time.time",return_value=step*30):
        assert login(client,u,step).status_code==200
        old_nonce="b"*64
        new_nonce="c"*64
        cmd="platform_admin.management.commands.rotate_platform_mfa"
        with patch(cmd+".sys.stdin.isatty",return_value=True), patch(cmd+".secrets.token_hex",return_value=new_nonce):
            with patch(cmd+".getpass.getpass",side_effect=[PASSWORD,"invalid"]):
                with pytest.raises(CommandError):
                    call_command("rotate_platform_mfa",u.username,stdout=io.StringIO())
            assert AccountSecurity.objects.get(user=u).totp_nonce==old_nonce
            with patch(cmd+".getpass.getpass",side_effect=[PASSWORD,code_at(u.pk,new_nonce,step)]):
                call_command("rotate_platform_mfa",u.username,stdout=io.StringIO())
        assert AccountSecurity.objects.get(user=u).totp_nonce==new_nonce
        assert client.get(BASE+"dashboard/").status_code==403
        assert client.get(BASE+"session/").json()["admin"] is None
        assert PlatformEvent.objects.filter(actor=u,action="mfa.rotated").exists()
    with patch("platform_admin.security.time.time",return_value=(step+1)*30):
        assert login(client,u,step+1).status_code==401
        assert login(client,u,step+1,otp=code_at(u.pk,new_nonce,step+1)).status_code==200


def test_independent_portal_sessions_and_csrf(client):
    from django.test import Client
    from django.conf import settings
    browser=Client(enforce_csrf_checks=True)
    customer_csrf=browser.get("/api/v1/auth/session/").json()["csrf_token"]
    assert browser.post("/api/v1/auth/register/",DATA,content_type="application/json",HTTP_X_CSRFTOKEN=customer_csrf).status_code==201
    customer_session=browser.cookies[settings.SESSION_COOKIE_NAME].value
    customer_csrf=browser.get("/api/v1/auth/session/").json()["csrf_token"]
    admin_csrf=browser.get(BASE+"session/").json()["csrf_token"]
    assert browser.cookies["warimara_platform_csrf"]["path"]==BASE
    u=provision()
    data={"phone":u.username,"password":PASSWORD,"otp":code_at(u.pk,"b"*64,int(time.time())//30)}
    assert browser.post(BASE+"login/",data,content_type="application/json",HTTP_X_CSRFTOKEN=customer_csrf).status_code==403
    assert browser.post(BASE+"login/",data,content_type="application/json",HTTP_X_CSRFTOKEN=admin_csrf).status_code==200
    assert browser.cookies[settings.SESSION_COOKIE_NAME].value==customer_session
    assert browser.cookies["warimara_platform_session"]["path"]==BASE
    assert browser.cookies["warimara_platform_session"]["httponly"]
    assert browser.get("/api/v1/auth/session/").json()["user"] is not None
    assert browser.get(BASE+"dashboard/").status_code==200
    admin_csrf=browser.get(BASE+"session/").json()["csrf_token"]
    assert browser.post("/api/v1/auth/logout/",{},content_type="application/json",HTTP_X_CSRFTOKEN=admin_csrf).status_code==403
    assert browser.post(BASE+"logout/",{},content_type="application/json",HTTP_X_CSRFTOKEN=admin_csrf).status_code==200
    assert browser.get("/api/v1/auth/session/").json()["user"] is not None

def test_customer_logout_does_not_end_platform_session(client):
    assert post(client,"register",DATA).status_code==201
    u=provision()
    assert login(client,u).status_code==200
    assert post(client,"logout",{}).status_code==200
    assert client.get(BASE+"dashboard/").status_code==200

def test_copied_session_cookie_cannot_cross_realms(client):
    from django.conf import settings
    assert post(client,"register",DATA).status_code==201
    customer_key=client.cookies[settings.SESSION_COOKIE_NAME].value
    u=provision()
    assert login(client,u).status_code==200
    platform_key=client.cookies["warimara_platform_session"].value
    fake=Client()
    fake.cookies["warimara_platform_session"]=customer_key
    assert fake.get(BASE+"dashboard/").status_code==403
    fake=Client()
    fake.cookies[settings.SESSION_COOKIE_NAME]=platform_key
    assert fake.get("/api/v1/auth/session/").json()["user"] is None
    assert client.get(BASE+"dashboard/").status_code==200
    assert client.get("/api/v1/auth/session/").json()["user"] is not None

def test_customer_status_and_permanent_old_session_revocation(client):
    from django.conf import settings
    from organizations.models import Organization
    customer=Client()
    assert post(customer,"register",DATA).status_code==201
    uid=customer.get("/api/v1/auth/session/").json()["user"]["id"]
    old_key=customer.cookies[settings.SESSION_COOKIE_NAME].value
    org=Organization.objects.get(founder_id=uid)
    path=BASE+f"customers/{uid}/status/"
    assert customer.post(path,{"enabled":False,"reason":"Test"},content_type="application/json").status_code==403
    u=provision()
    assert login(client,u).status_code==200
    assert client.get(BASE+f"customers/{uid}/").status_code==200
    assert client.get(BASE+f"organizations/{org.pk}/").json()["members"]==1
    assert client.post(path,{"enabled":False},content_type="application/json").status_code==400
    assert client.post(BASE+f"customers/{u.pk}/status/",{"enabled":False,"reason":"Test"},content_type="application/json").status_code==404
    assert client.post(path,{"enabled":False,"reason":"Contrôle"},content_type="application/json").status_code==200
    assert not User.objects.get(pk=uid).is_active
    assert client.post(path,{"enabled":True,"reason":"Contrôle terminé"},content_type="application/json").status_code==200
    assert User.objects.get(pk=uid).is_active
    replay=Client()
    replay.cookies[settings.SESSION_COOKIE_NAME]=old_key
    assert replay.get("/api/v1/auth/session/").json()["user"] is None
    assert PlatformEvent.objects.filter(target=uid,action="customer.suspended",reason="Contrôle").exists()
    assert client.get(BASE+f"customers/{uid}/").json()["customer"]["enabled"]
