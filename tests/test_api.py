from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeClock


def test_ticket_flow(client: TestClient, clock: FakeClock) -> None:
    response = client.post(
        "/tickets",
        json={
            "description": "  Broken light  ",
            "department": "lights_signs",
        },
    )
    assert response.status_code == 201
    ticket = response.json()
    assert ticket["ticket_id"] == 11
    assert ticket["description"] == "Broken light"
    clock.now += timedelta(days=1)
    response = client.patch("/tickets/11", json={"status": "Closed"})
    assert response.status_code == 200
    assert response.json()["closed_at"] is not None
    assert client.get("/tickets?department=lights_signs&status=Closed").json() == [
        response.json()
    ]
    response = client.patch("/tickets/11", json={"status": "Open"})
    assert response.status_code == 200
    assert response.json()["closed_at"] is None
    assert client.get("/tickets?department=trees_parks").json() == []
    assert client.patch("/tickets/10", json={"status": "Closed"}).status_code == 409
    assert client.patch("/tickets/999", json={"status": "Closed"}).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"description": "", "department": "trash"},
        {"description": "   ", "department": "trash"},
        {"description": "Hi", "department": "trash"},
        {"description": "x" * 1001, "department": "trash"},
        {"description": "Valid text", "department": "unknown"},
        {"description": "Valid text", "department": "trash", "priority": "high"},
        {},
    ],
)
def test_bad_create(client: TestClient, body: dict) -> None:
    assert client.post("/tickets", json=body).status_code == 422


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=101",
        "limit=abc",
        "department=unknown",
        "status=closed",
    ],
)
def test_bad_query(client: TestClient, query: str) -> None:
    assert client.get(f"/tickets?{query}").status_code == 422


@pytest.mark.parametrize(
    "ticket_id,body",
    [
        ("0", {"status": "Closed"}),
        ("abc", {"status": "Closed"}),
        ("10", {"status": "Archived"}),
        ("10", {}),
        ("10", {"status": "Open", "extra": True}),
    ],
)
def test_bad_patch(client: TestClient, ticket_id: str, body: dict) -> None:
    assert client.patch(f"/tickets/{ticket_id}", json=body).status_code == 422


def test_stats_and_dashboard(client: TestClient) -> None:
    assert client.get("/stats").json()["total"] == 1
    client.post(
        "/tickets", json={"description": "Missed pickup", "department": "trash"}
    )
    response = client.get("/stats")
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["web_reports"] == 1
    assert response.json()["open"] == 2
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "plotly.js" in response.text
    assert "Plotly.newPlot" in response.text


def test_startup_and_restart(tmp_path, monkeypatch, clock: FakeClock) -> None:
    from pathlib import Path

    from hephaestus import api
    from hephaestus.storage import Config, load_config

    original = load_config("config.json")
    config = Config(
        str(Path(original.archive_file).resolve()),
        str(Path(original.departments_file).resolve()),
        str(tmp_path / "reports.json"),
    )
    monkeypatch.setattr(api, "load_config", lambda path: config)
    with TestClient(api.app) as client:
        api.app.state.desk.clock = clock
        assert client.get("/stats").json()["total"] == 6000
        response = client.post(
            "/tickets", json={"description": "Broken light", "department": "lights_signs"}
        )
        assert response.status_code == 201
        ticket_id = response.json()["ticket_id"]
        assert ticket_id == 23144081
        clock.now += timedelta(days=1)
        closed = client.patch(f"/tickets/{ticket_id}", json={"status": "Closed"})
        assert closed.status_code == 200
        assert closed.json()["closed_at"] is not None
    with TestClient(api.app) as client:
        reports = client.get("/tickets?department=lights_signs&status=Closed").json()
        assert closed.json() in reports
        assert client.get("/stats").json()["web_reports"] == 1
        assert client.get("/stats").json()["total"] == 6001
