"""Ticket 07: translate catalog USD crypto symbols to Binance USDT pairs."""

import asyncio
from typing import Any

import pytest

from app.adapters.binance import BinanceAdapter
from app.models import Interval


class RecordingResponse:
    """Minimal response double for the Binance adapter."""

    def __init__(self, payload: list[list[Any]]) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> list[list[Any]]:
        return self.payload


class RecordingClient:
    """Record request parameters without contacting Binance."""

    def __init__(self) -> None:
        self.params: list[dict[str, Any]] = []

    async def get(self, url: str, *, params: dict[str, Any]) -> RecordingResponse:
        self.params.append(params)
        return RecordingResponse([[1_700_000_000_000, "1", "2", "0.5", "1.5", "10"]])

    async def aclose(self) -> None:
        return None


@pytest.mark.parametrize(
    ("catalog_symbol", "expected_symbol"),
    [("BTCUSD", "BTCUSDT"), ("ETHUSD", "ETHUSDT"), ("SOLUSD", "SOLUSDT")],
)
def test_catalog_usd_symbols_request_binance_usdt_pairs(
    catalog_symbol: str, expected_symbol: str
) -> None:
    adapter = BinanceAdapter()
    client = RecordingClient()
    adapter.client = client  # type: ignore[assignment]

    candles = asyncio.run(adapter.get_historical_data(catalog_symbol, Interval.H1, 1))

    assert client.params[0]["symbol"] == expected_symbol
    assert candles[0].c == 1.5


@pytest.mark.parametrize(
    ("symbol", "expected_symbol"),
    [
        ("BTC/USDT", "BTCUSDT"),
        ("BTCUSDT", "BTCUSDT"),
        ("ETHUSDT", "ETHUSDT"),
        ("SOLUSDT", "SOLUSDT"),
        ("AAPL", "AAPL"),
    ],
)
def test_existing_binance_symbol_forms_keep_their_translation(
    symbol: str, expected_symbol: str
) -> None:
    adapter = BinanceAdapter()
    client = RecordingClient()
    adapter.client = client  # type: ignore[assignment]

    asyncio.run(adapter.get_historical_data(symbol, Interval.H1, 1))

    assert client.params[0]["symbol"] == expected_symbol
