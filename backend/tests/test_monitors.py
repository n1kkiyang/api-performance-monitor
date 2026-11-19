"""Tests for /api/monitors: create, list, get, delete, and input validation."""

from sqlalchemy import func, select

from app.models import CheckResult
from tests.conftest import add_result, make_monitor


def test_create_monitor(client):
    response = client.post(
        "/api/monitors", json={"name": "GitHub", "url": "https://api.github.com"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "GitHub"
    assert body["url"] == "https://api.github.com/"  # normalized by Pydantic
    assert body["method"] == "GET"
    assert body["interval_seconds"] == 60
    assert body["is_active"] is True


def test_create_rejects_bad_input(client):
    bad_inputs = [
        {"name": "x", "url": "not-a-url"},
        {"name": "", "url": "https://example.com"},
        {"name": "x", "url": "https://example.com", "interval_seconds": 1},
        {"name": "x", "url": "https://example.com", "method": "DELETE"},
        {"url": "https://example.com"},  # name missing
    ]
    for data in bad_inputs:
        assert client.post("/api/monitors", json=data).status_code == 422, data


def test_list_monitors_in_creation_order(client, db):
    make_monitor(db, name="First")
    make_monitor(db, name="Second")
    names = [m["name"] for m in client.get("/api/monitors").json()]
    assert names == ["First", "Second"]


def test_get_monitor(client, db):
    monitor = make_monitor(db, name="Mine")
    response = client.get(f"/api/monitors/{monitor.id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Mine"


def test_get_missing_monitor_returns_404(client):
    response = client.get("/api/monitors/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Monitor not found"


def test_delete_monitor_also_deletes_its_results(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id)
    add_result(db, monitor.id)

    assert client.delete(f"/api/monitors/{monitor.id}").status_code == 204
    assert client.get(f"/api/monitors/{monitor.id}").status_code == 404
    assert db.scalar(select(func.count()).select_from(CheckResult)) == 0


def test_delete_missing_monitor_returns_404(client):
    assert client.delete("/api/monitors/9999").status_code == 404


# ---------- Update (PATCH) ----------


def test_update_changes_only_sent_fields(client, db):
    monitor = make_monitor(db, name="Old", interval_seconds=60)
    response = client.patch(f"/api/monitors/{monitor.id}", json={"name": "New"})
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "New"
    assert body["interval_seconds"] == 60  # unchanged
    assert body["url"] == "https://example.com/"  # unchanged


def test_update_url_and_interval(client, db):
    monitor = make_monitor(db)
    body = client.patch(
        f"/api/monitors/{monitor.id}",
        json={"url": "https://api.github.com", "interval_seconds": 300},
    ).json()
    assert body["url"] == "https://api.github.com/"
    assert body["interval_seconds"] == 300


def test_pause_and_resume(client, db):
    monitor = make_monitor(db)
    assert client.patch(f"/api/monitors/{monitor.id}", json={"is_active": False}).json()[
        "is_active"
    ] is False
    assert client.patch(f"/api/monitors/{monitor.id}", json={"is_active": True}).json()[
        "is_active"
    ] is True


def test_update_keeps_history(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id)
    client.patch(f"/api/monitors/{monitor.id}", json={"interval_seconds": 120})
    assert len(client.get(f"/api/monitors/{monitor.id}/results").json()) == 1


def test_update_validates_input(client, db):
    monitor = make_monitor(db)
    for data in ({"url": "nope"}, {"name": ""}, {"interval_seconds": 5}, {"method": "POST"}):
        assert client.patch(f"/api/monitors/{monitor.id}", json=data).status_code == 422, data


def test_update_ignores_null_values(client, db):
    monitor = make_monitor(db, name="Keep me")
    response = client.patch(f"/api/monitors/{monitor.id}", json={"name": None})
    assert response.status_code == 200
    assert response.json()["name"] == "Keep me"


def test_update_missing_monitor_returns_404(client):
    assert client.patch("/api/monitors/9999", json={"name": "x"}).status_code == 404


# ---------- Success rules on create/update ----------


def test_create_with_success_rules(client):
    body = client.post(
        "/api/monitors",
        json={
            "name": "x",
            "url": "https://example.com",
            "expected_status_code": 204,
            "degraded_threshold_ms": 800,
        },
    ).json()
    assert body["expected_status_code"] == 204
    assert body["degraded_threshold_ms"] == 800


def test_success_rules_default_to_none(client):
    body = client.post("/api/monitors", json={"name": "x", "url": "https://example.com"}).json()
    assert body["expected_status_code"] is None
    assert body["degraded_threshold_ms"] is None


def test_success_rules_are_validated(client):
    for rules in ({"expected_status_code": 99}, {"expected_status_code": 600},
                  {"degraded_threshold_ms": 0}, {"degraded_threshold_ms": 60001}):
        data = {"name": "x", "url": "https://example.com", **rules}
        assert client.post("/api/monitors", json=data).status_code == 422, rules


def test_update_can_set_and_clear_success_rules(client, db):
    monitor = make_monitor(db)
    url = f"/api/monitors/{monitor.id}"
    body = client.patch(url, json={"expected_status_code": 204, "degraded_threshold_ms": 500}).json()
    assert (body["expected_status_code"], body["degraded_threshold_ms"]) == (204, 500)

    # Sending null clears a rule; leaving a field out keeps it.
    body = client.patch(url, json={"expected_status_code": None}).json()
    assert body["expected_status_code"] is None
    assert body["degraded_threshold_ms"] == 500
