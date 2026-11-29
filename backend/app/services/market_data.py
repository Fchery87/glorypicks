"""Market data access with provider failover and data provenance."""

from __future__ import annotations

import logging

from app.adapters import (
    AlphaVantageAdapter,
    BinanceAdapter,
    DemoAdapter,
    DerivAdapter,
    FinnhubAdapter,
    deriv_symbols,
)
from app.adapters.base import ProviderAdapter
from app.config import settings
from app.models import CandleFetch, DataSource, Interval
from app.utils import CacheManager

logger = logging.getLogger(__name__)

_CRYPTO_SYMBOLS = frozenset({"BTCUSDT", "ETHUSDT", "BNBUSDT"})
_DERIV_SOURCES: frozenset[DataSource] = frozenset({"deriv", "deriv_synthetic"})


class ProviderUnavailableError(Exception):
    """No configured provider returned candles for a symbol."""

    def __init__(self, symbol: str) -> None:
        super().__init__(f"Market data is temporarily unavailable for {symbol}.")
        self.symbol = symbol


def is_crypto(symbol: str) -> bool:
    return "/" in symbol or symbol.upper() in _CRYPTO_SYMBOLS


def source_allowed_now(source: DataSource) -> bool:
    """Whether cached data from ``source`` may be served under the current settings.

    Deriv is opt-in, so cached Deriv candles and signals must not outlive
    ``DERIV_ENABLED``. Every other source keeps its existing cache behaviour.
    """
    return source not in _DERIV_SOURCES or settings.DERIV_ENABLED


def _deriv_provider(symbol: str) -> tuple[ProviderAdapter, DataSource] | None:
    """Build the appended Deriv provider when the symbol and app id allow it."""
    app_id = settings.DERIV_APP_ID.strip()
    if not settings.DERIV_ENABLED or not app_id:
        return None
    if deriv_symbols.map_symbol(symbol) is None:
        return None
    source: DataSource = (
        "deriv_synthetic" if deriv_symbols.classify(symbol) == "synthetic" else "deriv"
    )
    return DerivAdapter(app_id, ws_url=settings.DERIV_WS_URL), source


def provider_chain(symbol: str) -> list[tuple[ProviderAdapter, DataSource]]:
    """Providers to try, in order. Demo data is used only in demo mode."""
    if settings.DEMO_MODE:
        return [(DemoAdapter(), "demo")]

    chain: list[tuple[ProviderAdapter, DataSource]] = []
    if is_crypto(symbol):
        chain.append((BinanceAdapter(), "binance"))
    else:
        if settings.FINNHUB_API_KEY:
            chain.append((FinnhubAdapter(settings.FINNHUB_API_KEY), "finnhub"))
        if settings.ALPHAVANTAGE_API_KEY:
            chain.append((AlphaVantageAdapter(settings.ALPHAVANTAGE_API_KEY), "alphavantage"))

    deriv = _deriv_provider(symbol)
    if deriv is not None:
        chain.append(deriv)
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
        if cached is not None and cached.candles and source_allowed_now(cached.source):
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
