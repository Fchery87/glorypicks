"""Ticket 05: Deriv ticks wired into the /ws router, tested with injected clients.

Every upstream socket is faked; no test contacts Deriv, Binance or Finnhub.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.adapters import deriv_symbols
from app.adapters.deriv_ws import DerivWebSocketClient
from app.main import app
from app.routers import websocket as websocket_router

Unsubscribe = Callable[[str], Awaitable[None]]
Subscribe = Callable[[str, Any], Awaitable[bool]]
Broadcast = Callable[[str, dict[str, Any]], Awaitable[None]]


class FakeSocket:
    """In-memory stand-in for a websockets connection."""

    def __init__(self, subscription_ids: dict[str, int]) -> None:
        self.sent: list[dict[str, Any]] = []
        self.incoming: asyncio.Queue[str | None] = asyncio.Queue()
        self.closed = False
        self.subscription_ids = subscription_ids

    async def send(self, message: str) -> None:
        """Record a request and answer ticks/forget like Deriv does."""
        request = json.loads(message)
        self.sent.append(request)
        if "ticks" in request:
            subscription_id = 100 + len(self.subscription_ids)
            self.subscription_ids[str(request["ticks"])] = subscription_id
            await self.push(
                {
                    "msg_type": "tick",
                    "req_id": request["req_id"],
                    "subscription": {"id": subscription_id},
                    "tick": {
                        "epoch": 1700000000,
                        "quote": 1.2345,
                        "symbol": request["ticks"],
                    },
                }
            )
        elif "forget" in request:
            await self.push({"msg_type": "forget", "req_id": request["req_id"]})

    async def recv(self) -> str:
        """Return the next queued message or fail after a close."""
        message = await self.incoming.get()
        if message is None:
            raise ConnectionError("fake socket closed")
        return message

    async def close(self) -> None:
        """Mark the socket closed and unblock a waiting reader."""
        self.closed = True
        await self.push(None)

    async def push(self, payload: dict[str, Any] | None) -> None:
        """Queue a server message for the client to read."""
        await self.incoming.put(None if payload is None else json.dumps(payload))

    def requests(self, key: str) -> list[dict[str, Any]]:
        """Return sent requests carrying the given key."""
        return [item for item in self.sent if key in item]


class FakeWebSocket:
    """Minimal accepted websocket for the router callback."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def send_json(self, message: dict[str, Any]) -> None:
        """Record a message sent to this client."""
        self.sent.append(message)


class FakeDerivManager:
    """Injected Deriv manager that delegates to a fake client when provided."""

    def __init__(
        self,
        client: Any = None,
        *,
        subscribe: Subscribe | None = None,
        unsubscribe: Unsubscribe | None = None,
    ) -> None:
        self.client = client
        self.subscribe = subscribe
        self.unsubscribe = unsubscribe
        self.calls: list[tuple[str, Any]] = []
        self.unsubscribed: list[str] = []

    async def get_client(self, symbol: str, callback: Any) -> Any:
        """Return the injected client, optionally registering a subscriber."""
        self.calls.append((symbol, callback))
        if self.subscribe is not None:
            if await self.subscribe(symbol, callback):
                return self.client
            return None
        return self.client

    async def unsubscribe_symbol(self, symbol: str) -> None:
        """Record cleanup and drop a subscriber when a client is injected."""
        self.unsubscribed.append(symbol)
        if self.unsubscribe is not None:
            await self.unsubscribe(symbol)


class FakeProviderManager:
    """Injected Binance/Finnhub manager recording its calls."""

    def __init__(self, client: Any = None) -> None:
        self.client = client
        self.calls: list[tuple[str, Any]] = []
        self.closed: list[str] = []
        self.unsubscribed: list[str] = []

    async def get_client(self, symbol: str, callback: Any) -> Any:
        """Return the injected client."""
        self.calls.append((symbol, callback))
        return self.client

    async def close_client(self, symbol: str) -> None:
        """Record a close request."""
        self.closed.append(symbol)

    async def unsubscribe_symbol(self, symbol: str) -> None:
        """Record an unsubscribe request."""
        self.unsubscribed.append(symbol)


class Providers:
    """Patch every provider seam used by the websocket router."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.deriv = FakeDerivManager()
        self.finnhub = FakeProviderManager()
        self.binance = FakeProviderManager()
        monkeypatch.setattr(websocket_router, "deriv_ws_manager", self.deriv)
        monkeypatch.setattr(websocket_router, "finnhub_ws_manager", self.finnhub)
        monkeypatch.setattr(websocket_router, "binance_ws_manager", self.binance)
        monkeypatch.setattr(websocket_router.settings, "DERIV_ENABLED", True)
        monkeypatch.setattr(websocket_router.settings, "DERIV_APP_ID", "1234")
        monkeypatch.setattr(websocket_router.settings, "FINNHUB_API_KEY", "test_key")


@pytest.fixture(autouse=True)
def clean_manager() -> Iterator[None]:
    """Keep router connection state isolated between tests."""
    manager = websocket_router.manager
    manager.active_connections.clear()
    yield
    manager.active_connections.clear()


async def wait_until(predicate: Callable[[], bool], timeout: float = 1.0) -> None:
    """Poll until a condition holds or the timeout expires."""

    async def poll() -> None:
        while not predicate():
            await asyncio.sleep(0.005)

    await asyncio.wait_for(poll(), timeout=timeout)


@pytest.mark.asyncio
async def test_prefer_deriv_symbol_uses_deriv_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    """A prefer_deriv symbol returns a Deriv client and no legacy client."""
    providers = Providers(monkeypatch)
    deriv_client = object()
    providers.deriv.client = deriv_client
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )

    result = await websocket_router.setup_provider_stream("EUR/USD", FakeWebSocket())

    assert result is deriv_client
    assert [call[0] for call in providers.deriv.calls] == ["EUR/USD"]
    assert providers.finnhub.calls == []
    assert providers.binance.calls == []


@pytest.mark.asyncio
async def test_synthetic_symbol_uses_deriv_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    """A Deriv-only synthetic symbol returns a Deriv client in demo mode."""
    providers = Providers(monkeypatch)
    deriv_client = object()
    providers.deriv.client = deriv_client

    result = await websocket_router.setup_provider_stream("VOL100", FakeWebSocket())

    assert result is deriv_client
    assert [call[0] for call in providers.deriv.calls] == ["VOL100"]
    assert providers.finnhub.calls == []


@pytest.mark.asyncio
async def test_shared_symbols_keep_binance_and_finnhub_routes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Shared crypto/other symbols keep their existing provider selection."""
    providers = Providers(monkeypatch)
    binance_client = object()
    finnhub_client = object()
    providers.binance.client = binance_client
    providers.finnhub.client = finnhub_client

    assert await websocket_router.setup_provider_stream("BTC/USDT", FakeWebSocket()) is (
        binance_client
    )
    assert await websocket_router.setup_provider_stream("AAPL", FakeWebSocket()) is finnhub_client
    assert providers.deriv.calls == []


@pytest.mark.asyncio
async def test_deriv_disabled_or_empty_app_id_keeps_existing_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deriv is opt-in: no flag or no app id means the old route stays."""
    providers = Providers(monkeypatch)
    finnhub_client = object()
    providers.finnhub.client = finnhub_client
    monkeypatch.setitem(deriv_symbols.SYMBOL_MAP, "AAPL", ("AAPL", "prefer_deriv"))

    monkeypatch.setattr(websocket_router.settings, "DERIV_ENABLED", False)
    assert await websocket_router.setup_provider_stream("AAPL", FakeWebSocket()) is finnhub_client

    monkeypatch.setattr(websocket_router.settings, "DERIV_ENABLED", True)
    monkeypatch.setattr(websocket_router.settings, "DERIV_APP_ID", "   ")
    assert await websocket_router.setup_provider_stream("AAPL", FakeWebSocket()) is finnhub_client

    assert providers.deriv.calls == []


@pytest.mark.asyncio
async def test_synthetic_deriv_stays_behind_demo_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR 0001: synthetic indices are not streamed when DEMO_MODE is off."""
    providers = Providers(monkeypatch)
    providers.deriv.client = object()
    monkeypatch.setattr(websocket_router.settings, "DEMO_MODE", False)

    result = await websocket_router.setup_provider_stream("VOL100", FakeWebSocket())

    assert result is None
    assert providers.deriv.calls == []


@pytest.mark.asyncio
async def test_deriv_failure_returns_none_for_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed Deriv client returns None; it must not switch to another feed."""
    providers = Providers(monkeypatch)
    providers.deriv.client = None
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )

    result = await websocket_router.setup_provider_stream("EUR/USD", FakeWebSocket())

    assert result is None
    assert [call[0] for call in providers.deriv.calls] == ["EUR/USD"]
    assert providers.finnhub.calls == []
    assert providers.binance.calls == []


@pytest.mark.asyncio
async def test_deriv_tick_is_broadcast_with_glorypicks_symbol_and_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real client's translated tick passes through the router unchanged."""
    providers = Providers(monkeypatch)
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, int] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(subscription_ids)
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory, app_id="1234")
    providers.deriv.client = client
    providers.deriv.subscribe = client.subscribe
    providers.deriv.unsubscribe = client.unsubscribe
    broadcasts: list[tuple[str, dict[str, Any]]] = []

    async def capture(symbol: str, message: dict[str, Any]) -> None:
        broadcasts.append((symbol, message))

    monkeypatch.setattr(websocket_router.manager, "broadcast_to_symbol", capture)

    try:
        assert await websocket_router.setup_provider_stream("EUR/USD", FakeWebSocket()) is client
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000000, "quote": 1.2345, "symbol": "frxEURUSD"},
            }
        )
        await wait_until(lambda: len(broadcasts) == 1)
        assert broadcasts[0] == (
            "EUR/USD",
            {
                "type": "price",
                "symbol": "EUR/USD",
                "price": 1.2345,
                "ts": 1700000000000,
                "source": "deriv",
            },
        )
    finally:
        await client.close()

    # A second subscription proves the synthetic label also survives the hop.
    broadcasts.clear()
    monkeypatch.setattr(websocket_router.settings, "DEMO_MODE", True)
    synthetic = DerivWebSocketClient(
        socket_factory=factory,
        app_id="1234",
    )
    providers.deriv.client = synthetic
    providers.deriv.subscribe = synthetic.subscribe
    providers.deriv.unsubscribe = synthetic.unsubscribe
    try:
        assert await websocket_router.setup_provider_stream("VOL100", FakeWebSocket()) is synthetic
        await sockets[1].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000000, "quote": 123.75, "symbol": "R_100"},
            }
        )
        await wait_until(lambda: len(broadcasts) == 1)
        assert broadcasts[0][0] == "VOL100"
        assert broadcasts[0][1]["source"] == "deriv_synthetic"
        assert broadcasts[0][1]["symbol"] == "VOL100"
    finally:
        await synthetic.close()


def test_ws_endpoint_uses_deriv_without_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """The endpoint skips fallback polling when a Deriv stream is available."""
    providers = Providers(monkeypatch)
    providers.deriv.client = object()
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    fallback: list[str] = []

    async def record_fallback(websocket: Any, symbol: str) -> None:
        fallback.append(symbol)
        await asyncio.sleep(60)

    async def noop(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(websocket_router, "fallback_polling_stream", record_fallback)
    monkeypatch.setattr(websocket_router, "stream_signal_updates", noop)
    monkeypatch.setattr(websocket_router, "send_heartbeat", noop)

    with TestClient(app) as client:
        with client.websocket_connect("/ws?symbol=EUR/USD&session_id=test-session") as socket:
            assert socket.receive_json()["type"] == "connected"

    assert [call[0] for call in providers.deriv.calls] == ["EUR/USD"]
    assert fallback == []


def test_ws_endpoint_starts_fallback_when_deriv_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed Deriv client leaves the existing polling path running."""
    providers = Providers(monkeypatch)
    providers.deriv.client = None
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    fallback: list[str] = []

    async def record_fallback(websocket: Any, symbol: str) -> None:
        fallback.append(symbol)
        await asyncio.sleep(60)

    async def noop(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(websocket_router, "fallback_polling_stream", record_fallback)
    monkeypatch.setattr(websocket_router, "stream_signal_updates", noop)
    monkeypatch.setattr(websocket_router, "send_heartbeat", noop)

    with TestClient(app) as client:
        with client.websocket_connect("/ws?symbol=EUR/USD&session_id=test-session") as socket:
            assert socket.receive_json()["type"] == "connected"

    assert [call[0] for call in providers.deriv.calls] == ["EUR/USD"]
    assert fallback == ["EUR/USD"]


@pytest.mark.asyncio
async def test_two_connections_forget_only_after_last_disconnect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two subscribers share one socket; forget happens on the last leave."""
    providers = Providers(monkeypatch)
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, int] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(subscription_ids)
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory, app_id="1234")
    providers.deriv = FakeDerivManager(
        client, subscribe=client.subscribe, unsubscribe=client.unsubscribe
    )
    monkeypatch.setattr(websocket_router, "deriv_ws_manager", providers.deriv)

    first, second = FakeWebSocket(), FakeWebSocket()
    manager = websocket_router.manager
    try:
        assert await websocket_router.setup_provider_stream("EUR/USD", first) is client
        assert await websocket_router.setup_provider_stream("EUR/USD", second) is client
        manager.register(first, "EUR/USD")
        manager.register(second, "EUR/USD")
        assert client.subscriber_count("EUR/USD") == 2

        manager.disconnect(first, "EUR/USD")
        await wait_until(lambda: client.subscriber_count("EUR/USD") == 1)
        assert not sockets[0].requests("forget")
        assert not sockets[0].closed
        assert providers.finnhub.closed == []
        assert providers.binance.closed == []

        manager.disconnect(second, "EUR/USD")
        await wait_until(lambda: sockets[0].closed)
        assert len(sockets[0].requests("forget")) == 1
        assert client.subscriber_count("EUR/USD") == 0
        assert providers.finnhub.unsubscribed == ["EUR/USD"]
        assert providers.binance.closed == ["EUR/USD"]
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.asyncio
async def test_duplicate_disconnect_only_drops_one_subscriber(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A repeated disconnect must not consume another client's subscription."""
    providers = Providers(monkeypatch)
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, int] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(subscription_ids)
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory, app_id="1234")
    providers.deriv = FakeDerivManager(
        client, subscribe=client.subscribe, unsubscribe=client.unsubscribe
    )
    monkeypatch.setattr(websocket_router, "deriv_ws_manager", providers.deriv)

    first, second = FakeWebSocket(), FakeWebSocket()
    manager = websocket_router.manager
    try:
        assert await websocket_router.setup_provider_stream("EUR/USD", first) is client
        assert await websocket_router.setup_provider_stream("EUR/USD", second) is client
        manager.register(first, "EUR/USD")
        manager.register(second, "EUR/USD")

        manager.disconnect(first, "EUR/USD")
        manager.disconnect(first, "EUR/USD")
        await asyncio.sleep(0.01)

        assert client.subscriber_count("EUR/USD") == 1
        assert not sockets[0].requests("forget")
        assert not sockets[0].closed
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_deriv_setup_exception_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """An unexpected setup error also leaves the polling fallback available."""
    providers = Providers(monkeypatch)
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )

    class ExplodingDerivManager:
        async def get_client(self, symbol: str, callback: Any) -> Any:
            raise RuntimeError("socket factory exploded")

        async def unsubscribe_symbol(self, symbol: str) -> None:
            return None

    monkeypatch.setattr(websocket_router, "deriv_ws_manager", ExplodingDerivManager())

    result = await websocket_router.setup_provider_stream("EUR/USD", FakeWebSocket())

    assert result is None
    assert providers.finnhub.calls == []
    assert providers.binance.calls == []


@pytest.mark.asyncio
async def test_legacy_cleanup_runs_even_if_deriv_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One provider's cleanup error must not strand the others."""
    providers = Providers(monkeypatch)

    class FailingDerivManager:
        async def unsubscribe_symbol(self, symbol: str) -> None:
            raise RuntimeError("forget failed")

    monkeypatch.setattr(websocket_router, "deriv_ws_manager", FailingDerivManager())
    socket = FakeWebSocket()
    websocket_router.manager.register(socket, "AAPL")
    websocket_router.manager.disconnect(socket, "AAPL")
    await asyncio.sleep(0.01)

    assert providers.finnhub.unsubscribed == ["AAPL"]
    assert providers.binance.closed == ["AAPL"]


def test_endpoint_waits_for_cleanup_before_close(monkeypatch: pytest.MonkeyPatch) -> None:
    """Closing /ws finishes the forget before the connection context exits."""
    providers = Providers(monkeypatch)
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, int] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(subscription_ids)
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory, app_id="1234")
    providers.deriv = FakeDerivManager(
        client, subscribe=client.subscribe, unsubscribe=client.unsubscribe
    )
    monkeypatch.setattr(websocket_router, "deriv_ws_manager", providers.deriv)

    async def noop(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(websocket_router, "fallback_polling_stream", noop)
    monkeypatch.setattr(websocket_router, "stream_signal_updates", noop)
    monkeypatch.setattr(websocket_router, "send_heartbeat", noop)

    with TestClient(app) as http_client:
        with http_client.websocket_connect(
            "/ws?symbol=EUR/USD&session_id=test-session"
        ) as socket:
            assert socket.receive_json()["type"] == "connected"

    assert len(sockets[0].requests("forget")) == 1
    assert sockets[0].closed


@pytest.mark.asyncio
async def test_cleanup_task_does_not_close_socket_still_in_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A queued cleanup must not tear down a subscription a new client uses."""
    providers = Providers(monkeypatch)
    monkeypatch.setitem(
        deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv")
    )
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, int] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(subscription_ids)
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory, app_id="1234")
    providers.deriv = FakeDerivManager(
        client, subscribe=client.subscribe, unsubscribe=client.unsubscribe
    )
    monkeypatch.setattr(websocket_router, "deriv_ws_manager", providers.deriv)

    first, second, third = FakeWebSocket(), FakeWebSocket(), FakeWebSocket()
    manager = websocket_router.manager
    try:
        assert await websocket_router.setup_provider_stream("EUR/USD", first) is client
        assert await websocket_router.setup_provider_stream("EUR/USD", second) is client
        manager.register(first, "EUR/USD")
        manager.register(second, "EUR/USD")

        # Queue cleanup for the first client, then add a third subscriber
        # before the task gets a chance to run.
        manager.disconnect(first, "EUR/USD")
        assert await websocket_router.setup_provider_stream("EUR/USD", third) is client
        manager.register(third, "EUR/USD")
        await wait_until(lambda: client.subscriber_count("EUR/USD") == 2)

        assert not sockets[0].requests("forget")
        assert not sockets[0].closed

        manager.disconnect(second, "EUR/USD")
        manager.disconnect(third, "EUR/USD")
        await wait_until(lambda: sockets[0].closed)
        assert len(sockets[0].requests("forget")) == 1
        assert client.subscriber_count("EUR/USD") == 0
    finally:
        await client.close()
