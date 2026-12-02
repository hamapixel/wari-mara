import json
from unittest.mock import patch
import pytest
from django.test import Client
from accounts.identity import normalize_phone
from accounts.models import AccountProfile, User

BASE = "/api/v1/auth/"
DATA = {
    "phone": "70 12 34 56", "first_name": "Awa", "last_name": "Demo",
    "activity_name": "Kiosque Démo", "kind": "independent",
    "email": "", "password": "Local!Example-4822",
}

@pytest.fixture(autouse=True)
def throttle():
    with patch("accounts.views.allow_attempt", return_value=True):
        yield

def post(client, path, data):
    return client.post(BASE + path + "/", json.dumps(data), content_type="application/json")

@pytest.mark.parametrize("raw", ["70123456", "+223 70 12 34 56", "0022370123456"])
def test_normalize_phone(raw):
    assert normalize_phone(raw) == "+22370123456"

@pytest.mark.parametrize("raw", ["123", "+22170123456", "7012345x", None])
def test_invalid_phone(raw):
    with pytest.raises(ValueError):
        normalize_phone(raw)

@pytest.mark.django_db
def test_register_pending_and_session(client):
    response = post(client, "register", DATA)
    assert response.status_code == 201
    assert response.json()["user"]["access"] == "pending"
    assert response.json()["user"]["phone_verified"] is False
    user = User.objects.get(username="+22370123456")
    assert user.check_password(DATA["password"])
    assert user.password != DATA["password"]
    assert not user.is_staff and not user.is_superuser
    assert AccountProfile.objects.count() == 1
    assert client.get(BASE + "session/").json()["user"]["id"] == str(user.pk)
    assert "no-store" in response["Cache-Control"]

@pytest.mark.django_db
def test_logout_and_login(client):
    assert post(client, "register", DATA).status_code == 201
    assert post(client, "logout", {}).status_code == 200
    assert client.get(BASE + "session/").json()["user"] is None
    assert post(client, "login", {"phone": "+22370123456", "password": "wrong"}).status_code == 401
    response = post(client, "login", {"phone": "+22370123456", "password": DATA["password"]})
    assert response.status_code == 200
    assert response.json()["user"]["access"] == "pending"

@pytest.mark.django_db
def test_duplicate_normalized_phone(client):
    assert post(client, "register", DATA).status_code == 201
    post(client, "logout", {})
    assert post(client, "register", {**DATA, "phone": "+22370123456"}).status_code == 409
    assert User.objects.count() == 1

@pytest.mark.django_db
@pytest.mark.parametrize("change", [{"password": "123"}, {"kind": "superadmin"}, {"email": "invalid"}, {"activity_name": ""}])
def test_invalid_registration(client, change):
    assert post(client, "register", {**DATA, **change}).status_code == 400
    assert not User.objects.exists()

@pytest.mark.django_db
def test_owner_is_pending_and_no_privilege_escalation(client):
    response = post(client, "register", {**DATA, "kind": "owner", "is_superuser": True, "access": "active"})
    assert response.status_code == 201
    assert response.json()["user"]["access"] == "pending"
    assert not User.objects.get().is_superuser

@pytest.mark.django_db
def test_privileged_account_cannot_use_customer_login(client):
    User.objects.create_superuser(username="+22370123456", password=DATA["password"], email="")
    response = post(client, "login", {"phone": DATA["phone"], "password": DATA["password"]})
    assert response.status_code == 401
    assert client.get(BASE + "session/").json()["user"] is None

@pytest.mark.django_db
def test_inactive_account_denied(client):
    post(client, "register", DATA)
    post(client, "logout", {})
    User.objects.update(is_active=False)
    assert post(client, "login", {"phone": DATA["phone"], "password": DATA["password"]}).status_code == 401

@pytest.mark.django_db
def test_csrf_and_cookie_flags():
    client = Client(enforce_csrf_checks=True)
    assert post(client, "register", DATA).status_code == 403
    token = client.get(BASE + "session/").json()["csrf_token"]
    response = client.post(BASE + "register/", json.dumps(DATA), content_type="application/json", HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="http://localhost:8050")
    assert response.status_code == 201
    assert response.cookies["sessionid"]["httponly"]
    assert response.cookies["csrftoken"]["httponly"]
    assert post(client, "logout", {}).status_code == 403
    token = response.json()["csrf_token"]
    assert client.post(BASE + "logout/", "{}", content_type="application/json", HTTP_X_CSRFTOKEN=token).status_code == 200

@pytest.mark.django_db
@pytest.mark.parametrize("result,status", [(False,429),(None,503)])
def test_rate_limit_fail_closed(client, result, status):
    with patch("accounts.views.allow_attempt", return_value=result):
        assert post(client, "register", DATA).status_code == status
        assert not User.objects.exists()
