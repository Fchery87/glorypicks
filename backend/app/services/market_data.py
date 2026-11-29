"""Market data access with provider failover and data provenance."""

from __future__ import annotations

import logging

from app.adapters import AlphaVantageAdapter, BinanceAdapter, DemoAdapter, FinnhubAdapter
from app.adapters.base import ProviderAdapter
from app.config import settings
from app.models import CandleFetch, DataSource, Interval
from app.utils import CacheManager

logger = logging.getLogger(__name__)

_CRYPTO_SYMBOLS = frozenset({"BTCUSDT", "ETHUSDT", "BNBUSDT"})


class ProviderUnavailableError(Exception):
    """No configured provider returned candles for a symbol."""

    def __init__(self, symbol: str) -> None:
        super().__init__(f"Market data is temporarily unavailable for {symbol}.")
        self.symbol = symbol


def is_crypto(symbol: str) -> bool:
    return "/" in symbol or symbol.upper() in _CRYPTO_SYMBOLS


def provider_chain(symbol: str) -> list[tuple[ProviderAdapter, DataSource]]:
    """Providers to try, in order. Demo data is used only in demo mode."""
    if settings.DEMO_MODE:
        return [(DemoAdapter(), "demo")]
    if is_crypto(symbol):
        return [(BinanceAdapter(), "binance")]
    chain: list[tuple[ProviderAdapter, DataSource]] = []
    if settings.FINNHUB_API_KEY:
        chain.append((FinnhubAdapter(settings.FINNHUB_API_KEY), "finnhub"))
    if settings.ALPHAVANTAGE_API_KEY:
        chain.append((AlphaVantageAdapter(settings.ALPHAVANTAGE_API_KEY), "alphavantage"))
    return chain


async def fetch_candles(
    symbol: str,
    interval: Interval,
    limit: int = 200,
    *,
    cache: CacheManager | None = None,
) -> CandleFetch:
    """Return candles from the first provider that has them, or raise."""
    if cache is not None:
        cached = await cache.get_candles(symbol, interval)
        if cached is not None and cached.candles:
            return CandleFetch(candles=cached.candles[-limit:], source=cached.source)

    chain = provider_chain(symbol)
    try:
        for provider, source in chain:
            try:
                candles = await provider.get_historical_data(symbol, interval, limit)
            except Exception as exc:
                logger.warning("%s failed for %s %s: %s", source, symbol, interval.value, exc)
                continue
            if candles:
                result = CandleFetch(candles=candles[-limit:], source=source)
                if cache is not None:
                    await cache.set_candles(symbol, interval, result)
                return result
    finally:
        for provider, _ in chain:
            await provider.close()

    raise ProviderUnavailableError(symbol)
