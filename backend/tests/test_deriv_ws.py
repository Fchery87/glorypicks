"""Ticket 04: multiplexed Deriv live socket client, tested entirely offline."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from app.adapters.deriv_ws import DerivWebSocketClient, DerivWebSocketManager, reverse_map_symbol

SocketFactory = Callable[[], Awaitable["FakeSocket"]]
Responder = Callable[[dict[str, Any]], dict[str, Any] | None]


class FakeSocket:
    """In-memory stand-in for a websockets connection."""

    def __init__(self, responder: Responder | None = None) -> None:
        self.sent: list[dict[str, Any]] = []
        self.incoming: asyncio.Queue[str | None] = asyncio.Queue()
        self.closed = False
        self.responder = responder

    async def send(self, message: str) -> None:
        """Record an outgoing request and optionally answer it."""
        payload = json.loads(message)
        self.sent.append(payload)
        if self.responder is not None:
            reply = self.responder(payload)
            if reply is not None:
                await self.push(reply)

    async def recv(self) -> str:
        """Return the next incoming message or fail after a close."""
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
        return [message for message in self.sent if key in message]


def accepting_responder(subscription_ids: dict[str, str]) -> Responder:
    """Acknowledge ticks subscriptions and forget requests like Deriv does."""

    def respond(request: dict[str, Any]) -> dict[str, Any] | None:
        if "ticks" in request:
            subscription_id = f"sub-{len(subscription_ids) + 1}"
            subscription_ids[str(request["ticks"])] = subscription_id
            return {
                "msg_type": "tick",
                "req_id": request["req_id"],
                "subscription": {"id": subscription_id},
                "tick": {
                    "epoch": 1700000000,
                    "quote": 1.25,
                    "symbol": request["ticks"],
                },
            }
        if "forget" in request:
            return {"msg_type": "forget", "req_id": request["req_id"]}
        return None

    return respond


def test_reverse_map_uses_the_catalog_symbol_for_aliases() -> None:
    assert reverse_map_symbol("frxEURUSD") == "EURUSD"
    assert reverse_map_symbol("cryBTCUSD") == "BTCUSD"


async def noop_callback(message: dict[str, Any]) -> None:
    """Discard a price message."""
    return None


async def wait_until(predicate: Callable[[], bool], timeout: float = 1.0) -> None:
    """Poll until a condition holds or the timeout expires."""

    async def poll() -> None:
        while not predicate():
            await asyncio.sleep(0.005)

    await asyncio.wait_for(poll(), timeout=timeout)


@pytest.mark.asyncio
async def test_several_subscriptions_share_one_socket_with_unique_req_ids() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    try:
        assert await client.subscribe("EUR/USD", noop_callback)
        assert await client.subscribe("VOL100", noop_callback)

        assert len(sockets) == 1
        requests = sockets[0].requests("ticks")
        assert [request["ticks"] for request in requests] == ["frxEURUSD", "R_100"]
        req_ids = [request["req_id"] for request in requests]
        assert len(set(req_ids)) == 2
        assert client.subscription_ids == {
            "EUR/USD": subscription_ids["frxEURUSD"],
            "VOL100": subscription_ids["R_100"],
        }
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_tick_becomes_price_message_with_translated_symbol_and_source() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    received: list[dict[str, Any]] = []

    async def callback(message: dict[str, Any]) -> None:
        received.append(message)

    try:
        assert await client.subscribe("EUR/USD", callback)
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000000, "quote": 1.2345, "symbol": "frxEURUSD"},
            }
        )
        await wait_until(lambda: len(received) == 2)
        assert received[-1] == {
            "type": "price",
            "symbol": "EUR/USD",
            "price": 1.2345,
            "ts": 1700000000000,
            "source": "deriv",
        }

        assert await client.subscribe("VOL100", callback)
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000001, "quote": 123.75, "symbol": "R_100"},
            }
        )
        await wait_until(lambda: len(received) == 4)
        assert received[-1] == {
            "type": "price",
            "symbol": "VOL100",
            "price": 123.75,
            "ts": 1700000001000,
            "source": "deriv_synthetic",
        }
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_midstream_error_is_logged_and_skipped_without_closing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    received: list[dict[str, Any]] = []

    async def callback(message: dict[str, Any]) -> None:
        received.append(message)

    try:
        assert await client.subscribe("EUR/USD", callback)
        await sockets[0].push(
            {
                "msg_type": "error",
                "error": {"code": "RateLimit", "message": "too many requests"},
                "req_id": 987654,
            }
        )
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000002, "quote": 1.5, "symbol": "frxEURUSD"},
            }
        )
        await wait_until(lambda: len(received) == 2)
        assert received[-1]["price"] == 1.5
        assert not sockets[0].closed
        assert "too many requests" in caplog.text
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_rejected_subscription_surfaces_as_failed_connect() -> None:
    sockets: list[FakeSocket] = []

    def reject(request: dict[str, Any]) -> dict[str, Any] | None:
        if "ticks" in request:
            return {
                "msg_type": "error",
                "req_id": request["req_id"],
                "error": {"code": "PermissionDenied", "message": "not allowed"},
            }
        return None

    async def factory() -> FakeSocket:
        socket = FakeSocket(reject)
        sockets.append(socket)
        return socket

    manager = DerivWebSocketManager(socket_factory=factory)
    assert await manager.get_client("EUR/USD", noop_callback) is None
    assert len(sockets) == 1
    assert sockets[0].closed
    assert not sockets[0].requests("ticks")[0].get("subscription")


@pytest.mark.asyncio
async def test_forget_only_on_last_unsubscribe_and_reconnect_after_close() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    try:
        assert await client.subscribe("EUR/USD", noop_callback)
        assert await client.subscribe("EUR/USD", noop_callback)
        assert client.subscriber_count("EUR/USD") == 2

        await client.unsubscribe("EUR/USD")
        assert not sockets[0].requests("forget")
        assert not sockets[0].closed

        await client.unsubscribe("EUR/USD")
        forget_requests = sockets[0].requests("forget")
        assert len(forget_requests) == 1
        assert forget_requests[0]["forget"] == subscription_ids["frxEURUSD"]
        subscribe_req_ids = [item["req_id"] for item in sockets[0].requests("ticks")]
        assert forget_requests[0]["req_id"] > max(subscribe_req_ids)
        assert sockets[0].closed

        assert await client.subscribe("EUR/USD", noop_callback)
        assert len(sockets) == 2
        first_req_ids = [item["req_id"] for item in sockets[0].requests("ticks")]
        second_req_ids = [item["req_id"] for item in sockets[1].requests("ticks")]
        assert second_req_ids[0] > max(first_req_ids)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_manager_unsubscribes_one_subscriber_at_a_time() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    manager = DerivWebSocketManager(socket_factory=factory)
    try:
        assert await manager.get_client("EUR/USD", noop_callback) is not None
        assert await manager.get_client("EUR/USD", noop_callback) is not None
        await manager.unsubscribe_symbol("EUR/USD")
        assert not sockets[0].requests("forget")
        await manager.unsubscribe_symbol("EUR/USD")
        assert sockets[0].requests("forget")[0]["forget"] == subscription_ids["frxEURUSD"]
        assert sockets[0].closed
    finally:
        await manager.close_all()


@pytest.mark.asyncio
async def test_unknown_symbol_sends_no_request() -> None:
    sockets: list[FakeSocket] = []

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder({}))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    assert not await client.subscribe("AAPL", noop_callback)
    assert sockets == []
    assert client.subscription_ids == {}


@pytest.mark.asyncio
async def test_connection_failure_returns_no_client() -> None:
    async def factory() -> FakeSocket:
        raise OSError("network unavailable")

    manager = DerivWebSocketManager(socket_factory=factory)
    assert await manager.get_client("EUR/USD", noop_callback) is None


@pytest.mark.asyncio
async def test_concurrent_subscriptions_to_one_symbol_keep_one_upstream_subscription() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    first: list[dict[str, Any]] = []
    second: list[dict[str, Any]] = []

    async def first_callback(message: dict[str, Any]) -> None:
        first.append(message)

    async def second_callback(message: dict[str, Any]) -> None:
        second.append(message)

    try:
        results = await asyncio.gather(
            client.subscribe("EUR/USD", first_callback),
            client.subscribe("EUR/USD", second_callback),
        )
        assert results == [True, True]
        assert len(sockets[0].requests("ticks")) == 1
        assert client.subscriber_count("EUR/USD") == 2
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000003, "quote": 1.75, "symbol": "frxEURUSD"},
            }
        )
        # The first subscriber also receives the subscription-ack tick.
        await wait_until(lambda: len(first) == 2 and len(second) == 1)
        assert first[-1]["price"] == 1.75
        assert second[-1]["price"] == 1.75
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_non_finite_tick_is_logged_and_skipped(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    received: list[dict[str, Any]] = []

    async def callback(message: dict[str, Any]) -> None:
        received.append(message)

    try:
        assert await client.subscribe("EUR/USD", callback)
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000004, "quote": "nan", "symbol": "frxEURUSD"},
            }
        )
        await sockets[0].push(
            {
                "msg_type": "tick",
                "tick": {"epoch": 1700000005, "quote": 1.8, "symbol": "frxEURUSD"},
            }
        )
        await wait_until(lambda: len(received) == 2)
        assert received[-1]["price"] == 1.8
        assert "malformed Deriv tick" in caplog.text
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_unexpected_close_reopens_a_fresh_socket_on_next_subscribe() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory)
    try:
        assert await client.subscribe("EUR/USD", noop_callback)
        await sockets[0].close()
        await wait_until(lambda: client.socket is None)
        assert await client.subscribe("EUR/USD", noop_callback)
        assert len(sockets) == 2
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_subscription_ack_tick_is_delivered_to_subscriber() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    received: list[dict[str, Any]] = []

    async def callback(message: dict[str, Any]) -> None:
        received.append(message)

    client = DerivWebSocketClient(socket_factory=factory)
    try:
        assert await client.subscribe("EUR/USD", callback)
        assert len(received) == 1
        assert received[0]["symbol"] == "EUR/USD"
        assert received[0]["price"] == 1.25
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_requests_do_not_carry_app_id_in_the_body() -> None:
    sockets: list[FakeSocket] = []
    subscription_ids: dict[str, str] = {}

    async def factory() -> FakeSocket:
        socket = FakeSocket(accepting_responder(subscription_ids))
        sockets.append(socket)
        return socket

    client = DerivWebSocketClient(socket_factory=factory, app_id="1234")
    try:
        assert await client.subscribe("EUR/USD", noop_callback)
        assert sockets[0].sent
        assert all("app_id" not in request for request in sockets[0].sent)
        await client.unsubscribe("EUR/USD")
        assert all("app_id" not in request for request in sockets[0].sent)
    finally:
        await client.close()
