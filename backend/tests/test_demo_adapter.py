"""Demo candles must be reproducible so tests and demos are stable."""

import asyncio

from app.adapters.demo import DemoAdapter
from app.models import Candle, Interval

FIXED_NOW = 1_700_000_000


def _fetch(symbol: str, interval: Interval, limit: int = 50) -> list[Candle]:
    adapter = DemoAdapter(clock=lambda: FIXED_NOW)
    return asyncio.run(adapter.get_historical_data(symbol, interval, limit))


def test_same_inputs_return_identical_candles() -> None:
    assert _fetch("AAPL", Interval.H1) == _fetch("AAPL", Interval.H1)


def test_different_symbols_return_different_series() -> None:
    assert [c.c for c in _fetch("AAPL", Interval.H1)] != [c.c for c in _fetch("MSFT", Interval.H1)]


def test_timestamps_ascend_on_interval_boundaries() -> None:
    candles = _fetch("AAPL", Interval.H4)
    timestamps = [c.t for c in candles]
    assert timestamps == sorted(timestamps)
    assert all(t % (4 * 3600) == 0 for t in timestamps)
    assert timestamps[1] - timestamps[0] == 4 * 3600
