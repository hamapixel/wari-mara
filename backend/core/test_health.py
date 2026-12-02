from unittest.mock import patch
import pytest

def test_live(client):
    assert client.get("/api/v1/health/live/").json() == {"status": "ok"}

def test_ready(client):
    with patch("core.views.check_database", return_value=True), patch("core.views.check_redis", return_value=True):
        assert client.get("/api/v1/health/ready/").status_code == 200

@pytest.mark.parametrize("db,redis", [(False, True), (True, False)])
def test_unavailable(client, db, redis):
    with patch("core.views.check_database", return_value=db), patch("core.views.check_redis", return_value=redis):
        response = client.get("/api/v1/health/ready/")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}

def test_failure_does_not_leak_details(client):
    with patch("core.views.check_database", side_effect=RuntimeError("private details")):
        response = client.get("/api/v1/health/ready/")
        assert response.status_code == 503
        assert "private" not in response.content.decode()

def test_health_read_only(client):
    assert client.post("/api/v1/health/live/").status_code == 405
