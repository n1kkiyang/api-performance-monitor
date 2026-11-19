"""Tests for the dashboard summary endpoint and serving the React app."""

from datetime import timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.spa import SPAStaticFiles
from tests.conftest import add_result, make_monitor

# ---------- /api/monitors/summary ----------


def test_summary_empty(client):
    assert client.get("/api/monitors/summary").json() == []


def test_summary_matches_per_monitor_stats(client, db):
    busy = make_monitor(db, name="busy")
    quiet = make_monitor(db, name="never checked")
    add_result(db, busy.id, ms=100, ago=timedelta(minutes=5))
    add_result(db, busy.id, ok=False, ms=300, status=500, ago=timedelta(minutes=1))

    summary = client.get("/api/monitors/summary").json()
    assert [row["monitor"]["name"] for row in summary] == ["busy", "never checked"]

    # Exactly the same numbers as the one-monitor endpoint.
    for row in summary:
        monitor_id = row["monitor"]["id"]
        assert row["stats"] == client.get(f"/api/monitors/{monitor_id}/stats").json()

    quiet_stats = summary[1]["stats"]
    assert quiet_stats["total_checks"] == 0
    assert quiet_stats["last_is_success"] is None
    assert summary[0]["stats"]["last_is_success"] is False  # newest check failed
    assert quiet.id == summary[1]["monitor"]["id"]


def test_summary_respects_hours(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, ago=timedelta(hours=30))
    assert client.get("/api/monitors/summary?hours=24").json()[0]["stats"]["total_checks"] == 0
    assert client.get("/api/monitors/summary?hours=48").json()[0]["stats"]["total_checks"] == 1
    assert client.get("/api/monitors/summary?hours=0").status_code == 422


def test_summary_route_does_not_break_monitor_by_id(client, db):
    monitor = make_monitor(db)
    assert client.get(f"/api/monitors/{monitor.id}").status_code == 200
    assert client.get("/api/monitors/not-a-number").status_code == 422


# ---------- Serving the React app (deep links) ----------


def spa_client(tmp_path):
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    app = FastAPI()
    app.mount("/", SPAStaticFiles(directory=tmp_path, html=True))
    return TestClient(app)


def test_spa_serves_index_and_files(tmp_path):
    client = spa_client(tmp_path)
    assert client.get("/").text == "<html>app</html>"
    assert client.get("/assets/app.js").text == "console.log(1)"


def test_spa_deep_link_returns_the_app(tmp_path):
    client = spa_client(tmp_path)
    response = client.get("/monitors/5")
    assert response.status_code == 200
    assert response.text == "<html>app</html>"


def test_spa_missing_file_is_still_404(tmp_path):
    client = spa_client(tmp_path)
    assert client.get("/assets/missing.js").status_code == 404
