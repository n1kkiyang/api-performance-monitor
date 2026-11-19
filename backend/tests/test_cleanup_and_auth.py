"""Tests for data cleanup (retention) and password protection."""

import base64
from datetime import timedelta

from app.config import settings
from app.services.cleanup import delete_old_results
from tests.conftest import add_result, make_monitor

# ---------- Cleanup ----------


def test_cleanup_deletes_only_old_results(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, ms=1, ago=timedelta(days=45))
    add_result(db, monitor.id, ms=2, ago=timedelta(days=31))
    add_result(db, monitor.id, ms=3, ago=timedelta(days=29))
    add_result(db, monitor.id, ms=4)

    assert delete_old_results() == 2
    left = client.get(f"/api/monitors/{monitor.id}/results").json()
    assert sorted(r["response_time_ms"] for r in left) == [3, 4]


def test_cleanup_respects_retention_setting(db, monkeypatch):
    monkeypatch.setattr(settings, "retention_days", 7)
    monitor = make_monitor(db)
    add_result(db, monitor.id, ago=timedelta(days=8))
    add_result(db, monitor.id, ago=timedelta(days=6))
    assert delete_old_results() == 1


# ---------- Password protection ----------


def basic(username, password):
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_no_password_means_no_login(client):
    assert client.get("/api/monitors").status_code == 200


def test_password_required_when_set(client, monkeypatch):
    monkeypatch.setattr(settings, "dashboard_password", "s3cret")

    missing = client.get("/api/monitors")
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"].startswith("Basic")

    assert client.get("/api/monitors", headers=basic("admin", "wrong")).status_code == 401
    assert client.get("/api/monitors", headers=basic("someone", "s3cret")).status_code == 401
    assert client.get("/api/monitors", headers=basic("admin", "s3cret")).status_code == 200
    assert client.get("/docs").status_code == 401


def test_garbage_auth_header_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "dashboard_password", "s3cret")
    for header in ("Basic !!!not-base64!!!", "Bearer abc", "Basic "):
        assert client.get("/api/monitors", headers={"Authorization": header}).status_code == 401


def test_health_is_public(client, monkeypatch):
    monkeypatch.setattr(settings, "dashboard_password", "s3cret")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "connected"
