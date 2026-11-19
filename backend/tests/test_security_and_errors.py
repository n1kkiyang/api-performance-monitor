"""Tests for SSRF protection, error responses, and status-change logging."""

import asyncio
import logging

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.config import settings
from app.database import get_db
from app.main import app
from app.services import url_safety
from app.services.checker import check_one, save_results
from app.services.url_safety import BlockedTargetError, blocked_reason_for_host, guard_request
from tests.conftest import make_monitor

# ---------- Which hosts are private? ----------


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "LOCALHOST",
        "api.localhost",
        "printer.local",
        "db.internal",
        "127.0.0.1",  # this machine
        "10.0.0.5",  # private network
        "172.16.3.4",  # private network
        "192.168.2.1",  # a home router
        "169.254.169.254",  # cloud metadata service: classic SSRF target
        "0.0.0.0",
        "100.64.0.1",  # carrier-grade NAT, not public
        "::1",  # this machine, IPv6
        "[::1]",
        "::ffff:127.0.0.1",  # 127.0.0.1 hidden inside an IPv6 address
        "fd00::1",  # private IPv6
        "224.0.0.1",  # multicast
    ],
)
def test_private_hosts_are_blocked(host):
    assert blocked_reason_for_host(host) is not None


@pytest.mark.parametrize("host", ["api.github.com", "140.82.114.6", "8.8.8.8", "2606:4700::1111"])
def test_public_hosts_are_allowed(host):
    assert blocked_reason_for_host(host) is None


# ---------- Rejected when saving a monitor ----------


@pytest.mark.parametrize(
    "url", ["http://127.0.0.1:5432", "http://localhost:8000/api", "http://192.168.2.1/admin"]
)
def test_create_rejects_private_urls(client, url):
    response = client.post("/api/monitors", json={"name": "x", "url": url})
    assert response.status_code == 422
    assert "not allowed" in response.json()["detail"]


def test_update_rejects_private_url(client, db):
    monitor = make_monitor(db)
    response = client.patch(f"/api/monitors/{monitor.id}", json={"url": "http://10.0.0.1"})
    assert response.status_code == 422


def test_private_urls_allowed_when_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "allow_private_targets", True)
    response = client.post("/api/monitors", json={"name": "x", "url": "http://localhost:8000"})
    assert response.status_code == 201


# ---------- Checked again before every request (DNS + redirects) ----------


def fake_dns(monkeypatch, answers):
    async def resolve(host):
        return answers[host]

    monkeypatch.setattr(url_safety, "resolve", resolve)


def guarded_check(handler, url="https://example.com/"):
    """Run a check through a client with the SSRF guard, like the real checker."""

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            follow_redirects=True,
            event_hooks={"request": [guard_request]},
        ) as client:
            return await check_one(client, {"id": 1, "url": url, "method": "GET"})

    return asyncio.run(go())


def test_name_resolving_to_private_ip_is_blocked(monkeypatch):
    # A normal-looking name that secretly points at this machine.
    fake_dns(monkeypatch, {"sneaky.example.com": ["127.0.0.1"]})
    calls = []
    result = guarded_check(lambda r: calls.append(r) or httpx.Response(200),
                           url="https://sneaky.example.com/")
    assert calls == []  # the request was never sent
    assert result["is_success"] is False
    assert result["error_message"].startswith("Blocked:")
    assert result["attempts"] == 1  # not retried


def test_redirect_to_private_address_is_blocked(monkeypatch):
    fake_dns(monkeypatch, {"example.com": ["93.184.216.34"]})
    calls = []

    def handler(request):
        calls.append(str(request.url))
        # A public site that redirects to the cloud metadata service.
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/secrets"})

    result = guarded_check(handler)
    assert calls == ["https://example.com/"]  # the redirect was NOT followed
    assert result["error_message"].startswith("Blocked:")


def test_public_target_passes_the_guard(monkeypatch):
    fake_dns(monkeypatch, {"example.com": ["93.184.216.34"]})
    assert guarded_check(lambda r: httpx.Response(200))["is_success"] is True


def test_guard_raises_blocked_error(monkeypatch):
    fake_dns(monkeypatch, {"intranet.example.com": ["10.1.2.3"]})
    request = httpx.Request("GET", "https://intranet.example.com/")
    with pytest.raises(BlockedTargetError, match="10.1.2.3"):
        asyncio.run(guard_request(request))


def test_guard_off_when_private_targets_allowed(monkeypatch):
    monkeypatch.setattr(settings, "allow_private_targets", True)
    asyncio.run(guard_request(httpx.Request("GET", "http://127.0.0.1/")))  # no error


# ---------- Error responses ----------


def test_database_down_returns_503(monkeypatch):
    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        yield  # pragma: no cover  (makes this a generator, like get_db)

    app.dependency_overrides[get_db] = broken_db
    try:
        response = TestClient(app).get("/api/monitors")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable. Is PostgreSQL running?"}


def test_unexpected_error_hides_details():
    def buggy_db():
        raise ValueError("secret internal detail")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = buggy_db
    try:
        # raise_server_exceptions=False: behave like a real browser would see it
        response = TestClient(app, raise_server_exceptions=False).get("/api/monitors")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "secret" not in response.text


# ---------- Logging only when status changes ----------


def result_for(monitor_id, ok, error=None):
    from datetime import datetime, timezone

    return {
        "monitor_id": monitor_id,
        "checked_at": datetime.now(timezone.utc),
        "attempts": 1,
        "status_code": 200 if ok else 500,
        "response_time_ms": 100.0,
        "is_success": ok,
        "is_degraded": False,
        "error_message": error,
    }


def test_status_changes_are_logged_once(db, caplog):
    monitor = make_monitor(db, name="Shop API")
    caplog.set_level(logging.INFO, logger="app.services.checker")

    save_results([result_for(monitor.id, ok=True)])  # first check, fine: quiet
    save_results([result_for(monitor.id, ok=False, error="HTTP 500")])  # UP -> DOWN
    save_results([result_for(monitor.id, ok=False, error="HTTP 500")])  # still DOWN: quiet
    save_results([result_for(monitor.id, ok=True)])  # DOWN -> UP

    messages = [r.getMessage() for r in caplog.records]
    assert messages == [
        "Monitor 'Shop API' is DOWN: HTTP 500",
        "Monitor 'Shop API' is UP again (was DOWN)",
    ]
