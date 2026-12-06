"""Premium must be granted by the server, never by the shape of a client ID."""

from fastapi.testclient import TestClient

from app.auth import issue_token
from app.main import app


def test_premium_prefix_no_longer_grants_premium() -> None:
    """A stored session whose id looks premium is still free without a grant."""
    token = issue_token("premium_attacker")
    with TestClient(app) as client:
        body = client.get("/journal/tier-limits", headers={"X-Session-Token": token}).json()
    assert body["is_premium"] is False


def test_granted_session_is_premium() -> None:
    with TestClient(app) as client:
        body = client.get(
            "/journal/tier-limits",
            headers={"X-Session-Token": issue_token("premium_review_filters")},
        ).json()
    assert body["is_premium"] is True
