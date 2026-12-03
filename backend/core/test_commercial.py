import runpy
from pathlib import Path
import pytest
from django.core.exceptions import ImproperlyConfigured
from subscriptions.models import Plan, BillingPolicy

@pytest.mark.django_db
def test_public_plans_show_only_active_paid_plans_and_configured_trial(client):
    trial = Plan.objects.create(name="Trial Test", monthly_price=0, annual_price=0, trial_only=True)
    Plan.objects.create(name="Public Test", monthly_price=3000, annual_price=30000, max_kiosks=2, max_employees=4)
    Plan.objects.create(name="Hidden Test", monthly_price=5000, annual_price=50000, active=False)
    BillingPolicy.objects.update_or_create(pk=1, defaults={"trial_days":14,"trial_plan":trial})
    r=client.get("/api/v1/plans/")
    assert r.status_code==200
    data=r.json()
    names={p["name"] for p in data["plans"]}
    assert "Public Test" in names and "Hidden Test" not in names and "Trial Test" not in names
    assert data["trial_days"]==14
    assert next(p for p in data["plans"] if p["name"]=="Public Test")=={"name":"Public Test","monthly_price":3000,"annual_price":30000,"max_kiosks":2,"max_employees":4}
    assert "no-store" in r["Cache-Control"]
    assert client.post("/api/v1/plans/").status_code==405

def test_api_responses_are_never_stored(client):
    r=client.get("/api/v1/health/live/")
    assert "no-store" in r["Cache-Control"] and "private" in r["Cache-Control"]

def production_environment(monkeypatch):
    for key,value in {"DJANGO_DEBUG":"0","PUBLIC_ORIGIN":"https://warimara.example","DJANGO_SECRET_KEY":"a"*60,"AUTH_FACTOR_KEY":"b"*60,"PLATFORM_FACTOR_KEY":"c"*60,"POSTGRES_PASSWORD":"d"*32,"POSTGRES_DB":"warimara","POSTGRES_USER":"warimara","REDIS_URL":"redis://redis:6379/0"}.items():
        monkeypatch.setenv(key,value)
    return Path(__file__).resolve().parents[1]/"config/settings.py"

def test_production_requires_https_and_secure_cookies(monkeypatch):
    settings=runpy.run_path(str(production_environment(monkeypatch)))
    assert not settings["DEBUG"] and settings["SECURE_SSL_REDIRECT"]
    assert settings["CSRF_COOKIE_SECURE"] and settings["SESSION_COOKIE_SECURE"]
    assert settings["CSRF_COOKIE_HTTPONLY"] and settings["SESSION_COOKIE_HTTPONLY"]
    assert settings["CSRF_TRUSTED_ORIGINS"]==["https://warimara.example"]
    assert "*" not in settings["ALLOWED_HOSTS"]
    assert settings["SECURE_PROXY_SSL_HEADER"]==("HTTP_X_FORWARDED_PROTO","https")

@pytest.mark.parametrize("key,value",[("PUBLIC_ORIGIN","http://warimara.example"),("AUTH_FACTOR_KEY","a"*60),("PLATFORM_FACTOR_KEY",""),("POSTGRES_PASSWORD","local-warimara-dev-only")])
def test_production_rejects_insecure_configuration(monkeypatch,key,value):
    path=production_environment(monkeypatch)
    monkeypatch.setenv(key,value)
    with pytest.raises(ImproperlyConfigured):runpy.run_path(str(path))
