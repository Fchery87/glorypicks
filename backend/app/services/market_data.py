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

# Binance forms plus the canonical forms advertised by the symbol catalog.
_CRYPTO_SYMBOLS = frozenset({"BTCUSDT", "ETHUSDT", "BNBUSDT", "BTCUSD", "ETHUSD", "SOLUSD"})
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
    ``DERIV_ENABLED``. Synthetic Deriv data is confined to demo mode even when
    Deriv stays enabled. Every other source keeps its existing cache behaviour.
    """
    if source not in _DERIV_SOURCES:
        return True
    if not settings.DERIV_ENABLED:
        return False
    return source != "deriv_synthetic" or settings.DEMO_MODE


def _deriv_source(symbol: str) -> DataSource | None:
    """Classify a mapped symbol for Deriv, withholding synthetic outside demo."""
    kind = deriv_symbols.classify(symbol)
    if kind is None:
        return None
    if kind == "synthetic":
        return "deriv_synthetic" if settings.DEMO_MODE else None
    return "deriv"


def _deriv_provider(symbol: str) -> tuple[ProviderAdapter, DataSource] | None:
    """Build the Deriv provider when the symbol, flags and app id allow it."""
    app_id = settings.DERIV_APP_ID.strip()
    if not settings.DERIV_ENABLED or not app_id:
        return None
    source = _deriv_source(symbol)
    if source is None:
        return None
    return DerivAdapter(app_id, ws_url=settings.DERIV_WS_URL), source


def provider_chain(symbol: str) -> list[tuple[ProviderAdapter, DataSource]]:
    """Providers to try, in order. Demo data is used only in demo mode.

    In demo mode only explicitly mapped synthetic symbols may use Deriv; every
    other symbol keeps the deterministic DemoAdapter. Outside demo mode Deriv
    is appended after the configured providers, never for synthetic symbols.
    """
    if settings.DEMO_MODE:
        if deriv_symbols.classify(symbol) == "synthetic":
            deriv = _deriv_provider(symbol)
            if deriv is not None:
                return [deriv]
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
