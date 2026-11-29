"""Ticket 02: Deriv historical candles and health over an injected socket."""

import asyncio
import json
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import pytest

from app.adapters.deriv import DerivAdapter
from app.models import AssetClass, Interval

APP_ID = "test_app_id"
WS_URL = "wss://example.invalid/deriv"

Reply = dict[str, Any] | str
Responder = Callable[[dict[str, Any]], Reply]
FakeFactory = Callable[[str], Awaitable["FakeDerivSocket"]]


class FakeDerivSocket:
    """Minimal async socket that records requests and serves scripted replies."""

    def __init__(
        self,
        *,
        responder: Responder | None = None,
        replies: Sequence[Reply] | None = None,
        recv_error: Exception | None = None,
    ) -> None:
        self.responder = responder
        self.replies: deque[Reply] = deque(replies or [])
        self.recv_error = recv_error
        self.sent: list[dict[str, Any]] = []
        self.closed = False

    async def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        if self.recv_error is not None:
            raise self.recv_error
        if self.responder is not None:
            reply = self.responder(self.sent[-1])
        elif self.replies:
            reply = self.replies.popleft()
        else:
            raise RuntimeError("fake socket has no reply queued")
        return reply if isinstance(reply, str) else json.dumps(reply)

    async def close(self) -> None:
        self.closed = True


def _factory_for(socket: FakeDerivSocket, calls: list[str] | None = None) -> FakeFactory:
    async def factory(url: str) -> FakeDerivSocket:
        if calls is not None:
            calls.append(url)
        return socket

    return factory


def _echoing(reply: dict[str, Any]) -> Responder:
    """Respond to each request with the same body and the request's req_id."""

    def responder(request: dict[str, Any]) -> dict[str, Any]:
        return {**reply, "req_id": request.get("req_id")}

    return responder


def _adapter(socket: FakeDerivSocket, calls: list[str] | None = None) -> DerivAdapter:
    return DerivAdapter(APP_ID, WS_URL, socket_factory=_factory_for(socket, calls))


def _candles(*entries: dict[str, Any]) -> dict[str, Any]:
    return {"msg_type": "candles", "candles": list(entries)}


async def _failing_factory(url: str) -> FakeDerivSocket:
    raise OSError("socket down")


def test_m15_history_request_uses_mapped_symbol_and_granularity() -> None:
    socket = FakeDerivSocket(responder=_echoing(_candles()))
    asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 50))

    assert len(socket.sent) == 1
    request = socket.sent[0]
    assert request["ticks_history"] == "frxEURUSD"
    assert request["style"] == "candles"
    assert request["granularity"] == 900
    assert request["count"] == 50
    assert request["end"] == "latest"
    assert request.get("subscribe", 0) == 0
    assert request["app_id"] == APP_ID
    assert isinstance(request["req_id"], int)


def test_out_of_order_candles_are_sorted_oldest_first_with_zero_volume() -> None:
    socket = FakeDerivSocket(
        responder=_echoing(
            _candles(
                {"epoch": 300, "open": 3, "high": 3.5, "low": 2.5, "close": 3.2},
                {"epoch": 100, "open": 1, "high": 1.5, "low": 0.5, "close": 1.2},
                {"epoch": 200, "open": 2, "high": 2.5, "low": 1.5, "close": 2.2},
            )
        )
    )
    candles = asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 3))

    assert [candle.t for candle in candles] == [100, 200, 300]
    assert [(c.o, c.h, c.l, c.c, c.v) for c in candles] == [
        (1.0, 1.5, 0.5, 1.2, 0.0),
        (2.0, 2.5, 1.5, 2.2, 0.0),
        (3.0, 3.5, 2.5, 3.2, 0.0),
    ]
    assert all(candle.v == 0.0 for candle in candles)


@pytest.mark.parametrize("interval", [Interval.W1, Interval.MO1])
def test_intervals_without_granularity_return_no_candles(interval: Interval) -> None:
    calls: list[str] = []
    socket = FakeDerivSocket()
    adapter = _adapter(socket, calls)

    assert asyncio.run(adapter.get_historical_data("EUR/USD", interval, 10)) == []
    assert socket.sent == []
    assert calls == []


def test_unmapped_symbol_returns_no_candles_without_a_request() -> None:
    calls: list[str] = []
    socket = FakeDerivSocket()
    adapter = _adapter(socket, calls)

    assert asyncio.run(adapter.get_historical_data("AAPL", Interval.M15, 10)) == []
    assert socket.sent == []
    assert calls == []


def test_error_reply_returns_no_candles() -> None:
    socket = FakeDerivSocket(
        responder=_echoing(
            {"msg_type": "error", "error": {"code": "InvalidSymbol", "message": "Bad symbol"}}
        )
    )

    assert asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 5)) == []


def test_empty_candles_array_returns_no_candles() -> None:
    socket = FakeDerivSocket(responder=_echoing(_candles()))

    assert asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 5)) == []


def test_socket_connect_failure_returns_no_candles() -> None:
    adapter = DerivAdapter(APP_ID, WS_URL, socket_factory=_failing_factory)

    assert asyncio.run(adapter.get_historical_data("EUR/USD", Interval.M15, 5)) == []


def test_socket_recv_failure_returns_no_candles() -> None:
    socket = FakeDerivSocket(recv_error=OSError("connection reset"))

    assert asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 5)) == []


def test_invalid_reply_does_not_crash() -> None:
    socket = FakeDerivSocket(responder=lambda request: "not json")

    assert asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 5)) == []


def test_unrelated_messages_are_skipped_until_the_matching_reply() -> None:
    replies: deque[Reply] = deque(
        [
            {"msg_type": "tick", "req_id": 0, "tick": {"quote": 1.0}},
            {
                "msg_type": "candles",
                "req_id": 0,
                "candles": [{"epoch": 1, "open": 1, "high": 1, "low": 1, "close": 1}],
            },
        ]
    )

    def responder(request: dict[str, Any]) -> Reply:
        reply = replies.popleft()
        if isinstance(reply, dict) and reply.get("msg_type") == "candles":
            return {**reply, "req_id": request["req_id"]}
        return reply

    socket = FakeDerivSocket(responder=responder)
    candles = asyncio.run(_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 1))

    assert [candle.t for candle in candles] == [1]


def test_check_health_returns_true_on_ping_reply() -> None:
    socket = FakeDerivSocket(responder=_echoing({"msg_type": "ping"}))

    healthy, error = asyncio.run(_adapter(socket).check_health())

    assert healthy is True
    assert error is None
    assert socket.sent[0]["ping"] == 1


def test_check_health_returns_false_on_error_reply() -> None:
    socket = FakeDerivSocket(
        responder=_echoing(
            {"msg_type": "error", "error": {"code": "RateLimit", "message": "Too many requests"}}
        )
    )

    healthy, error = asyncio.run(_adapter(socket).check_health())

    assert healthy is False
    assert error is not None
    assert "Too many requests" in error


def test_check_health_returns_false_on_socket_failure() -> None:
    adapter = DerivAdapter(APP_ID, WS_URL, socket_factory=_failing_factory)

    healthy, error = asyncio.run(adapter.check_health())

    assert healthy is False
    assert error is not None
    assert "socket down" in error


def test_each_request_uses_a_unique_req_id() -> None:
    def responder(request: dict[str, Any]) -> dict[str, Any]:
        msg_type = "ping" if "ping" in request else "candles"
        return {"msg_type": msg_type, "req_id": request["req_id"], "candles": []}

    socket = FakeDerivSocket(responder=responder)
    adapter = _adapter(socket)

    asyncio.run(adapter.get_historical_data("EUR/USD", Interval.M15, 5))
    asyncio.run(adapter.check_health())

    first_id = socket.sent[0]["req_id"]
    second_id = socket.sent[1]["req_id"]
    assert isinstance(first_id, int)
    assert isinstance(second_id, int)
    assert first_id != second_id


def test_close_releases_the_socket_and_next_call_reconnects() -> None:
    first = FakeDerivSocket(responder=_echoing(_candles()))
    second = FakeDerivSocket(responder=_echoing(_candles()))
    sockets = iter([first, second])
    calls: list[str] = []

    async def factory(url: str) -> FakeDerivSocket:
        calls.append(url)
        return next(sockets)

    adapter = DerivAdapter(APP_ID, WS_URL, socket_factory=factory)
    asyncio.run(adapter.get_historical_data("EUR/USD", Interval.M15, 5))
    assert first.closed is False

    asyncio.run(adapter.close())
    assert first.closed is True

    asyncio.run(adapter.get_historical_data("EUR/USD", Interval.M15, 5))
    assert len(calls) == 2
    assert second.sent[0]["ticks_history"] == "frxEURUSD"


def test_close_without_a_socket_is_safe() -> None:
    adapter = DerivAdapter(APP_ID, WS_URL, socket_factory=_failing_factory)

    asyncio.run(adapter.close())


class StalledDerivSocket:
    """Socket that accepts a request but never replies."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.closed = False

    async def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        await asyncio.Event().wait()
        return ""

    async def close(self) -> None:
        self.closed = True


def _stalled_adapter(socket: StalledDerivSocket) -> DerivAdapter:
    async def factory(url: str) -> StalledDerivSocket:
        return socket

    return DerivAdapter(APP_ID, WS_URL, socket_factory=factory, request_timeout=0.05)


@pytest.mark.parametrize(
    ("asset_class", "expected"),
    [
        (AssetClass.FOREX, True),
        (AssetClass.CRYPTO, True),
        (AssetClass.INDEX, True),
        (AssetClass.STOCK, False),
    ],
)
def test_supports_asset_class(asset_class: AssetClass, expected: bool) -> None:
    adapter = DerivAdapter(APP_ID, WS_URL, socket_factory=_failing_factory)

    assert adapter.supports_asset_class(asset_class) is expected


def test_stalled_socket_returns_no_candles_and_is_released() -> None:
    socket = StalledDerivSocket()

    assert (
        asyncio.run(_stalled_adapter(socket).get_historical_data("EUR/USD", Interval.M15, 5)) == []
    )
    assert socket.closed is True


def test_check_health_returns_false_on_stalled_socket() -> None:
    socket = StalledDerivSocket()

    healthy, error = asyncio.run(_stalled_adapter(socket).check_health())

    assert healthy is False
    assert error is not None
    assert socket.closed is True


def test_check_health_discards_a_failed_socket_for_the_next_request() -> None:
    broken = FakeDerivSocket(recv_error=OSError("connection reset"))
    replacement = FakeDerivSocket(responder=_echoing(_candles()))
    sockets = iter([broken, replacement])
    calls: list[str] = []

    async def factory(url: str) -> FakeDerivSocket:
        calls.append(url)
        return next(sockets)

    adapter = DerivAdapter(APP_ID, WS_URL, socket_factory=factory)

    healthy, _ = asyncio.run(adapter.check_health())
    assert healthy is False
    assert broken.closed is True

    assert asyncio.run(adapter.get_historical_data("EUR/USD", Interval.M15, 5)) == []
    assert len(calls) == 2
    assert replacement.sent[0]["ticks_history"] == "frxEURUSD"
