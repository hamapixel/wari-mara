import io
import re
import time
from datetime import timedelta
from unittest.mock import patch
import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from accounts.models import AccountChallenge, AccountSecurity, User
from accounts.security import issue_code, totp_at
from accounts.test_auth import DATA, BASE, post

pytestmark = pytest.mark.django_db

@pytest.fixture(autouse=True)
def setup_security(settings):
    settings.AUTH_MAIL_ENABLED = True
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    with patch("accounts.views.allow_attempt", return_value=True):
        yield

def register(client, **overrides):
    assert post(client, "register", {**DATA, **overrides}).status_code == 201
    return User.objects.get(username="+22370123456")

def verify_phone(client, user):
    out = io.StringIO()
    call_command("issue_phone_code", user.username, stdout=out)
    code = out.getvalue().strip().splitlines()[-1]
    assert post(client, "phone/confirm", {"code": code}).status_code == 200
    return code

def email_code():
    return re.search(r"\b[0-9]{8}\b", mail.outbox[-1].body).group()

def test_phone_code_not_plaintext_and_single_use(client):
    user = register(client)
    code = verify_phone(client, user)
    assert AccountChallenge.objects.get(user=user).digest != code
    assert post(client, "phone/confirm", {"code": code}).status_code == 400
    assert client.get(BASE+"session/").json()["user"]["phone_verified"]

def test_expired_and_attempt_limit(client):
    user = register(client)
    code = issue_code(user, "phone", user.username)
    wrong = "11111111" if code != "11111111" else "22222222"
    for _ in range(5):
        assert post(client,"phone/confirm",{"code":wrong}).status_code == 400
    assert post(client,"phone/confirm",{"code":code}).status_code == 400
    code = issue_code(user, "phone", user.username)
    AccountChallenge.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
    assert post(client,"phone/confirm",{"code":code}).status_code == 400

def test_email_and_reset_revokes_session(client):
    user = register(client,email="agent@example.test")
    assert post(client,"email/send",{}).status_code == 200
    assert post(client,"email/confirm",{"code":email_code()}).status_code == 200
    assert client.get(BASE+"session/").json()["user"]["email_verified"]
    other=Client()
    assert post(other,"reset/send",{"phone":user.username}).status_code == 200
    code=email_code()
    assert post(other,"reset/confirm",{"phone":user.username,"code":code,"password":"New!Long-Password-932"}).status_code == 200
    assert client.get(BASE+"session/").json()["user"] is None
    assert post(other,"reset/confirm",{"phone":user.username,"code":code,"password":"Other!Long-Password-934"}).status_code == 400
    assert post(other,"login",{"phone":user.username,"password":"New!Long-Password-932"}).status_code == 200

def test_unverified_email_cannot_recover(client):
    user=register(client,email="agent@example.test")
    post(client,"logout",{})
    a=post(client,"reset/send",{"phone":user.username})
    b=post(client,"reset/send",{"phone":"70111111"})
    assert a.json()["message"] == b.json()["message"]
    assert not AccountChallenge.objects.exists()

def test_mfa_and_replay(client):
    user=register(client,kind="owner")
    assert post(client,"mfa/start",{"password":DATA["password"]}).status_code == 409
    verify_phone(client,user)
    other=Client()
    assert post(other,"login",{"phone":user.username,"password":DATA["password"]}).status_code == 200
    response=post(client,"mfa/start",{"password":DATA["password"]})
    assert response.status_code == 200 and response.json()["enrollment_key"]
    state=AccountSecurity.objects.get(user=user)
    step=int(time.time())//30
    with patch("accounts.security.time.time",return_value=step*30):
        code=totp_at(user.pk,state.enrollment_nonce,step)
        assert post(client,"mfa/confirm",{"otp":code}).status_code == 200
        assert other.get(BASE+"session/").json()["user"] is None
        post(client,"logout",{})
        assert post(client,"login",{"phone":user.username,"password":DATA["password"],"otp":code}).status_code == 428
    with patch("accounts.security.time.time",return_value=(step+1)*30):
        state.refresh_from_db()
        next_code=totp_at(user.pk,state.totp_nonce,step+1)
        assert post(client,"login",{"phone":user.username,"password":DATA["password"],"otp":next_code}).status_code == 200
        assert post(other,"login",{"phone":user.username,"password":DATA["password"],"otp":next_code}).status_code == 428

def test_reset_does_not_bypass_mfa(client):
    user=register(client,email="agent@example.test")
    post(client,"email/send",{})
    assert post(client,"email/confirm",{"code":email_code()}).status_code == 200
    AccountSecurity.objects.filter(user=user).update(totp_nonce="a"*64)
    other=Client()
    post(other,"reset/send",{"phone":user.username})
    assert post(other,"reset/confirm",{"phone":user.username,"code":email_code(),"password":"New!Long-Password-932"}).status_code == 400
    user.refresh_from_db()
    assert user.check_password(DATA["password"])
    assert AccountSecurity.objects.get(user=user).totp_nonce

def test_csrf_and_unauthenticated_security():
    client=Client(enforce_csrf_checks=True)
    assert post(client,"phone/confirm",{"code":"12345678"}).status_code == 403
    assert Client().post(BASE+"mfa/start/", "{}",content_type="application/json").status_code == 401
