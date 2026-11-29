"""Documented security controls must exist in code."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import settings
from app.main import app
from app.middleware import RequestSizeLimitMiddleware


def test_ict_map_is_rate_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "RATE_LIMIT_SIGNAL", "2/minute")
    with TestClient(app) as client:
        codes = [client.get("/signal/AAPL/ict").status_code for _ in range(3)]
        limited = client.get("/signal/AAPL/ict")
    assert codes == [200, 200, 429]
    assert limited.status_code == 429
    assert limited.json()["code"] == "rate_limited"
    assert int(limited.headers["Retry-After"]) > 0


def test_default_rate_limit_applies_to_other_routes() -> None:
    """The shared 120/minute backstop is enforced even behind included routers."""
    with TestClient(app) as client:
        codes = [client.get("/data?symbol=AAPL&interval=1h").status_code for _ in range(121)]
    assert codes[:120] == [200] * 120
    assert codes[120] == 429


def test_websocket_rejects_foreign_origin() -> None:
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect(
                "/ws?symbols=AAPL", headers={"origin": "https://evil.example"}
            ) as socket:
                socket.receive_json()
    assert excinfo.value.code == 1008


async def _status_for(headers: list[tuple[bytes, bytes]]) -> int:
    async def downstream(scope: Any, receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    middleware = RequestSizeLimitMiddleware(downstream, max_size=10)
    messages: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/",
        "headers": headers,
        "query_string": b"",
        "http_version": "1.1",
        "scheme": "http",
        "server": ("test", 80),
        "client": ("client", 1),
        "root_path": "",
    }
    await middleware(scope, receive, send)
    return int(messages[0]["status"])


def test_request_size_middleware_handles_malformed_and_large_bodies() -> None:
    assert asyncio.run(_status_for([(b"content-length", b"abc")])) == 400
    assert asyncio.run(_status_for([(b"content-length", b"11")])) == 413
    assert asyncio.run(_status_for([(b"content-length", b"5")])) == 200
