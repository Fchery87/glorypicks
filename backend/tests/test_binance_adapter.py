"""Ticket 07: catalog USD crypto forms must request Binance USDT pairs offline."""

import asyncio
from typing import Any

import pytest

from app.adapters.binance import BinanceAdapter
from app.models import Candle, Interval

# Scripted Binance kline rows: [open time (ms), open, high, low, close, volume, ...].
_KLINES: list[list[Any]] = [
    [1_700_000_000_000, "100.0", "101.0", "99.0", "100.5", "10.0", 0, 0, 0, 0, 0, 0],
    [1_700_000_060_000, "100.5", "102.0", "100.0", "101.5", "20.0", 0, 0, 0, 0, 0, 0],
]


class FakeResponse:
    """Minimal httpx-like response; no network involved."""

    def __init__(self, payload: list[list[Any]], status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        return None

    def json(self) -> list[list[Any]]:
        return self.payload


class RecordingClient:
    """Client double that records request params and serves scripted klines."""

    def __init__(self, payload: list[list[Any]] | None = None) -> None:
        self.payload = _KLINES if payload is None else payload
        self.requests: list[dict[str, Any]] = []

    async def get(self, url: str, *, params: dict[str, Any] | None = None) -> FakeResponse:
        self.requests.append({"url": url, "params": params or {}})
        return FakeResponse(self.payload)

    async def aclose(self) -> None:
        return None


def _record(
    symbol: str, *, interval: Interval = Interval.H1, limit: int = 2
) -> tuple[dict[str, Any], list[Candle]]:
    """Run one fetch through an injected client and return its request and candles."""
    client = RecordingClient()
    adapter = BinanceAdapter()
    adapter.client = client  # type: ignore[assignment]
    candles = asyncio.run(adapter.get_historical_data(symbol, interval, limit))
    assert len(client.requests) == 1
    return client.requests[0], candles


# --- Ticket 07: catalog USD forms become real Binance USDT pairs ------------


@pytest.mark.parametrize(
    ("requested", "expected"),
    [("BTCUSD", "BTCUSDT"), ("ETHUSD", "ETHUSDT"), ("SOLUSD", "SOLUSDT")],
)
def test_catalog_usd_forms_request_usdt_pairs(requested: str, expected: str) -> None:
    """Symbol translation happens before the offline request is recorded."""
    request, _ = _record(requested)
    assert request["params"]["symbol"] == expected


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        ("BTC/USDT", "BTCUSDT"),
        ("BTCUSDT", "BTCUSDT"),
        ("ETHUSDT", "ETHUSDT"),
        ("SOLUSDT", "SOLUSDT"),
        ("link/usdt", "LINKUSDT"),
        ("Eth/Usdt", "ETHUSDT"),
        ("AVAXUSD", "AVAXUSD"),
    ],
)
def test_existing_symbol_forms_are_unchanged(requested: str, expected: str) -> None:
    """Only the three catalog USD forms are translated; all others keep their path."""
    request, _ = _record(requested)
    assert request["params"]["symbol"] == expected


def test_candles_still_parse_from_scripted_klines() -> None:
    request, candles = _record("BTCUSD")

    assert request["url"] == f"{BinanceAdapter.BASE_URL}/klines"
    assert request["params"] == {"symbol": "BTCUSDT", "interval": "1h", "limit": 2}
    assert [candle.t for candle in candles] == [1_700_000_000, 1_700_000_060]
    assert [(c.o, c.h, c.l, c.c, c.v) for c in candles] == [
        (100.0, 101.0, 99.0, 100.5, 10.0),
        (100.5, 102.0, 100.0, 101.5, 20.0),
    ]


def test_interval_translation_and_limit_cap_are_unchanged() -> None:
    """The existing interval mapping and Binance's 1000-candle cap still apply."""
    client = RecordingClient()
    adapter = BinanceAdapter()
    adapter.client = client  # type: ignore[assignment]
    asyncio.run(adapter.get_historical_data("BTCUSD", Interval.M15, 5000))

    assert client.requests[0]["params"] == {
        "symbol": "BTCUSDT",
        "interval": "15m",
        "limit": 1000,
    }
