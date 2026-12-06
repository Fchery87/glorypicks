"""Cross-origin session header contract through the real middleware."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import issue_token, read_token
from app.config import settings
from app.db import Database, set_database


@pytest.mark.parametrize("header", ["x-session-id", "x-session-token"])
def test_trusted_origin_session_preflight(client: TestClient, header: str) -> None:
    origin = settings.allowed_origins_list[0]
    response = client.options(
        "/alerts",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": header,
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert header in response.headers["access-control-allow-headers"].lower()


def test_session_token_is_exposed_and_preserves_identity(client: TestClient) -> None:
    origin = settings.allowed_origins_list[0]
    response = client.get("/alerts", headers={"Origin": origin})
    assert response.status_code == 200
    token = response.headers["x-session-token"]
    assert "x-session-token" in response.headers.get("access-control-expose-headers", "").lower()
    assert response.headers["access-control-allow-origin"] == origin
    identity = read_token(token)
    assert identity is not None

    followup = client.get("/alerts", headers={"Origin": origin, "X-Session-Token": token})
    assert followup.status_code == 200
    assert read_token(followup.headers["x-session-token"]) == identity


def test_raw_session_id_cannot_resume_existing_identity(client: TestClient) -> None:
    owner_token = issue_token("session-owner")
    client.post(
        "/watchlist",
        json={"name": "Private", "symbols": ["AAPL"]},
        headers={"X-Session-Token": owner_token},
    )

    response = client.get("/watchlist", headers={"X-Session-ID": "session-owner"})

    assert response.status_code == 200
    assert response.json() == []
    assert read_token(response.headers["x-session-token"]) != "session-owner"


def test_signed_session_records_survive_database_reopen(client: TestClient, tmp_path: Path) -> None:
    database = Database(str(tmp_path / "restart.db"))
    set_database(database)
    owner_token = issue_token("restart-owner")
    owner_headers = {"X-Session-Token": owner_token}

    created = client.post(
        "/journal/trades",
        json={"symbol": "AAPL", "direction": "long", "entry_price": 100, "position_size": 1},
        headers=owner_headers,
    )
    assert created.status_code == 201

    set_database(Database(str(tmp_path / "restart.db")))
    reopened = client.get("/journal/trades", headers=owner_headers)

    assert reopened.status_code == 200
    assert [trade["symbol"] for trade in reopened.json()] == ["AAPL"]


@pytest.mark.parametrize("header", ["x-session-id", "x-session-token"])
def test_untrusted_origin_remains_blocked(client: TestClient, header: str) -> None:
    response = client.options(
        "/alerts",
        headers={
            "Origin": "https://untrusted.invalid",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": header,
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
