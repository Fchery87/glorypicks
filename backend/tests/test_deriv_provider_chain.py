"""Ticket 03: Deriv appended to the provider chain with source-aware cache invalidation."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.adapters import deriv_symbols
from app.config import settings
from app.main import app
from app.models import Candle, CandleFetch, Interval
from app.routers import data as data_router
from app.routers import signal as signal_router
from app.services import market_data
from app.services.market_data import ProviderUnavailableError, fetch_candles
from app.utils import CacheManager

APP_ID = "test_app_id"


def _candles(count: int = 200, *, offset: float = 0.0) -> list[Candle]:
    """Build deterministic candles with enough shape for the signal engine."""
    return [
        Candle(
            t=i * 900,
            o=100 + offset + (i % 10) * 0.1,
            h=101 + offset + (i % 10) * 0.1,
            l=99 + offset + (i % 10) * 0.1,
            c=100.5 + offset + (i % 10) * 0.1,
            v=1000.0,
        )
        for i in range(count)
    ]


class StaticAdapter:
    """Provider double with scripted candles and call recording."""

    def __init__(self, candles: list[Candle] | None = None, *, calls: list[str], name: str) -> None:
        self.candles = candles or []
        self.calls = calls
        self.name = name
        self.constructions = 0
        self.closed = False

    async def get_historical_data(
        self, symbol: str, interval: Interval, limit: int = 200
    ) -> list[Candle]:
        self.calls.append(self.name)
        return self.candles[-limit:]

    async def close(self) -> None:
        self.closed = True


class ProviderDoubles:
    """All four adapter constructors replaced by offline doubles."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.binance = StaticAdapter([], calls=self.calls, name="binance")
        self.finnhub = StaticAdapter([], calls=self.calls, name="finnhub")
        self.alphavantage = StaticAdapter([], calls=self.calls, name="alphavantage")
        self.deriv = StaticAdapter([], calls=self.calls, name="deriv")

    def patch(self, monkeypatch: pytest.MonkeyPatch) -> "ProviderDoubles":
        mapping = {
            "BinanceAdapter": self.binance,
            "FinnhubAdapter": self.finnhub,
            "AlphaVantageAdapter": self.alphavantage,
            "DerivAdapter": self.deriv,
        }
        for attribute, adapter in mapping.items():

            def factory(
                *args: Any, _adapter: StaticAdapter = adapter, **kwargs: Any
            ) -> StaticAdapter:
                _adapter.constructions += 1
                return _adapter

            monkeypatch.setattr(market_data, attribute, factory)
        return self


def _configure(
    monkeypatch: pytest.MonkeyPatch,
    *,
    demo: bool,
    deriv_enabled: bool,
    app_id: str = APP_ID,
    finnhub_key: str = "",
    alpha_key: str = "",
) -> None:
    """Set every flag the provider chain depends on (conftest forces demo mode)."""
    monkeypatch.setattr(settings, "DEMO_MODE", demo)
    monkeypatch.setattr(settings, "DERIV_ENABLED", deriv_enabled)
    monkeypatch.setattr(settings, "DERIV_APP_ID", app_id)
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", finnhub_key)
    monkeypatch.setattr(settings, "ALPHAVANTAGE_API_KEY", alpha_key)


def _shape(chain: list[tuple[Any, Any]]) -> list[tuple[str, str]]:
    return [(type(provider).__name__, source) for provider, source in chain]


# --- provider_chain shapes -------------------------------------------------


def test_demo_mode_wins_over_deriv(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=True, deriv_enabled=True)
    chain = market_data.provider_chain("EUR/USD")
    assert _shape(chain) == [("DemoAdapter", "demo")]


def test_deriv_disabled_keeps_binance_only_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False)
    assert _shape(market_data.provider_chain("BTCUSDT")) == [("BinanceAdapter", "binance")]


def test_deriv_disabled_keeps_keyed_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False, finnhub_key="finn", alpha_key="alpha")
    assert _shape(market_data.provider_chain("AAPL")) == [
        ("FinnhubAdapter", "finnhub"),
        ("AlphaVantageAdapter", "alphavantage"),
    ]


def test_deriv_disabled_keeps_single_key_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False, alpha_key="alpha")
    assert _shape(market_data.provider_chain("AAPL")) == [("AlphaVantageAdapter", "alphavantage")]


def test_deriv_disabled_keeps_chain_for_mapped_symbol(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False, finnhub_key="finn", alpha_key="alpha")
    monkeypatch.setitem(deriv_symbols.SYMBOL_MAP, "AAPL", ("frxAAPL", "real"))
    assert _shape(market_data.provider_chain("AAPL")) == [
        ("FinnhubAdapter", "finnhub"),
        ("AlphaVantageAdapter", "alphavantage"),
    ]


def test_deriv_enabled_appends_after_binance(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    chain = market_data.provider_chain("EUR/USD")
    assert _shape(chain) == [("BinanceAdapter", "binance"), ("DerivAdapter", "deriv")]
    deriv = chain[-1][0]
    assert isinstance(deriv, market_data.DerivAdapter)
    assert deriv.app_id == APP_ID
    assert deriv.ws_url == settings.DERIV_WS_URL


def test_deriv_enabled_appends_after_keyed_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn", alpha_key="alpha")
    monkeypatch.setitem(deriv_symbols.SYMBOL_MAP, "AAPL", ("frxAAPL", "real"))
    assert _shape(market_data.provider_chain("AAPL")) == [
        ("FinnhubAdapter", "finnhub"),
        ("AlphaVantageAdapter", "alphavantage"),
        ("DerivAdapter", "deriv"),
    ]


def test_empty_app_id_adds_no_deriv_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True, app_id="   ")
    assert _shape(market_data.provider_chain("EUR/USD")) == [("BinanceAdapter", "binance")]


def test_unmapped_symbol_adds_no_deriv_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn", alpha_key="alpha")
    assert _shape(market_data.provider_chain("AAPL")) == [
        ("FinnhubAdapter", "finnhub"),
        ("AlphaVantageAdapter", "alphavantage"),
    ]


# --- fetch_candles ---------------------------------------------------------


def test_fetch_candles_appends_deriv_after_binance(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    doubles = ProviderDoubles().patch(monkeypatch)
    doubles.deriv.candles = _candles(50, offset=5.0)

    result = asyncio.run(fetch_candles("EUR/USD", Interval.M15, 50))

    assert result.source == "deriv"
    assert result.candles == doubles.deriv.candles
    assert doubles.calls == ["binance", "deriv"]


def test_unmapped_symbol_sends_no_deriv_request(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn")
    doubles = ProviderDoubles().patch(monkeypatch)

    with pytest.raises(ProviderUnavailableError):
        asyncio.run(fetch_candles("AAPL", Interval.M15, 10))

    assert doubles.deriv.constructions == 0
    assert "deriv" not in doubles.calls


def test_empty_app_id_sends_no_deriv_request(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True, app_id="")
    doubles = ProviderDoubles().patch(monkeypatch)

    with pytest.raises(ProviderUnavailableError):
        asyncio.run(fetch_candles("EUR/USD", Interval.M15, 10))

    assert doubles.deriv.constructions == 0
    assert "deriv" not in doubles.calls


@pytest.mark.parametrize("source", ["deriv", "deriv_synthetic"])
def test_cached_deriv_candles_rejected_when_disabled(
    monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False, finnhub_key="finn")
    doubles = ProviderDoubles().patch(monkeypatch)
    doubles.finnhub.candles = _candles(20)
    cache = CacheManager(ttl_seconds=60)
    asyncio.run(
        cache.set_candles(
            "AAPL",
            Interval.H1,
            CandleFetch(candles=_candles(20, offset=1.0), source=source),  # type: ignore[arg-type]
        )
    )

    result = asyncio.run(fetch_candles("AAPL", Interval.H1, 20, cache=cache))

    assert result.source == "finnhub"
    assert doubles.calls == ["finnhub"]
    cached = asyncio.run(cache.get_candles("AAPL", Interval.H1))
    assert cached is not None
    assert cached.source == "finnhub"


def test_cached_deriv_candles_served_while_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    doubles = ProviderDoubles().patch(monkeypatch)
    cache = CacheManager(ttl_seconds=60)
    asyncio.run(
        cache.set_candles("EUR/USD", Interval.H1, CandleFetch(candles=_candles(20), source="deriv"))
    )

    result = asyncio.run(fetch_candles("EUR/USD", Interval.H1, 20, cache=cache))

    assert result.source == "deriv"
    assert doubles.calls == []


def test_cached_non_deriv_candles_served_when_deriv_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False)
    doubles = ProviderDoubles().patch(monkeypatch)
    cache = CacheManager(ttl_seconds=60)
    asyncio.run(
        cache.set_candles("AAPL", Interval.H1, CandleFetch(candles=_candles(20), source="finnhub"))
    )

    result = asyncio.run(fetch_candles("AAPL", Interval.H1, 20, cache=cache))

    assert result.source == "finnhub"
    assert doubles.calls == []


# --- GET /data -------------------------------------------------------------


def test_data_endpoint_reports_deriv_source_and_preserves_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    doubles = ProviderDoubles().patch(monkeypatch)
    doubles.deriv.candles = _candles(20, offset=3.0)
    cache = CacheManager(ttl_seconds=60)

    with TestClient(app) as client:
        monkeypatch.setattr(data_router, "_cache", cache)
        first = client.get("/data?symbol=EUR/USD&interval=15m&limit=20")
        assert first.status_code == 200
        assert first.json()["source"] == "deriv"
        assert len(first.json()["candles"]) == 20
        assert doubles.calls == ["binance", "deriv"]

        second = client.get("/data?symbol=EUR/USD&interval=15m&limit=20")
        assert second.status_code == 200
        assert second.json()["source"] == "deriv"
        assert doubles.calls == ["binance", "deriv"]


def test_data_endpoint_rejects_cached_deriv_when_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False)
    cache = CacheManager(ttl_seconds=60)
    asyncio.run(
        cache.set_candles("AAPL", Interval.H1, CandleFetch(candles=_candles(20), source="deriv"))
    )

    with TestClient(app) as client:
        monkeypatch.setattr(data_router, "_cache", cache)
        response = client.get("/data?symbol=AAPL&interval=1h")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Market data is temporarily unavailable for AAPL.",
        "code": "provider_unavailable",
    }


def test_data_endpoint_returns_503_when_deriv_has_no_candles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    ProviderDoubles().patch(monkeypatch)

    with TestClient(app) as client:
        monkeypatch.setattr(data_router, "_cache", CacheManager(ttl_seconds=60))
        response = client.get("/data?symbol=EUR/USD&interval=15m")

    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"


# --- cached signal sources -------------------------------------------------


def test_cached_signal_drops_deriv_sources_when_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn")
    monkeypatch.setitem(deriv_symbols.SYMBOL_MAP, "AAPL", ("frxAAPL", "real"))
    doubles = ProviderDoubles().patch(monkeypatch)
    doubles.deriv.candles = _candles(200)
    cache = CacheManager(ttl_seconds=60)
    monkeypatch.setattr(signal_router, "_cache", cache)

    with_deriv = asyncio.run(signal_router.compute_signal("AAPL"))
    assert set(with_deriv.data_sources.values()) == {"deriv"}

    calls_after_first = list(doubles.calls)
    monkeypatch.setattr(settings, "DERIV_ENABLED", False)
    doubles.finnhub.candles = _candles(200, offset=2.0)

    without_deriv = asyncio.run(signal_router.compute_signal("AAPL"))
    assert set(without_deriv.data_sources.values()) == {"finnhub"}
    assert len(doubles.calls) > len(calls_after_first)

    cached = asyncio.run(cache.get_signal("AAPL"))
    assert cached is not None
    assert set(cached.data_sources.values()) == {"finnhub"}


def test_cached_deriv_signal_kept_while_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    doubles = ProviderDoubles().patch(monkeypatch)
    doubles.deriv.candles = _candles(200)
    cache = CacheManager(ttl_seconds=60)
    monkeypatch.setattr(signal_router, "_cache", cache)

    first = asyncio.run(signal_router.compute_signal("EUR/USD"))
    calls_after_first = list(doubles.calls)
    second = asyncio.run(signal_router.compute_signal("EUR/USD"))

    assert second == first
    assert doubles.calls == calls_after_first


# --- Ticket 05: catalog crypto routing -------------------------------------


@pytest.mark.parametrize("symbol", ["BTCUSD", "ETHUSD", "SOLUSD"])
def test_catalog_crypto_uses_binance_outside_demo(
    monkeypatch: pytest.MonkeyPatch, symbol: str
) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False)
    doubles = ProviderDoubles().patch(monkeypatch)
    chain = market_data.provider_chain(symbol)
    assert [source for _, source in chain] == ["binance"]
    assert doubles.binance.constructions == 1


@pytest.mark.parametrize("symbol", ["BTC/USDT", "BTCUSDT"])
def test_existing_binance_forms_keep_working(monkeypatch: pytest.MonkeyPatch, symbol: str) -> None:
    _configure(monkeypatch, demo=False, deriv_enabled=False)
    doubles = ProviderDoubles().patch(monkeypatch)
    chain = market_data.provider_chain(symbol)
    assert [source for _, source in chain] == ["binance"]
    assert doubles.binance.constructions == 1


def test_catalog_crypto_keeps_demo_in_demo_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo boundary is unchanged for catalog crypto symbols."""
    _configure(monkeypatch, demo=True, deriv_enabled=True)
    ProviderDoubles().patch(monkeypatch)
    assert _shape(market_data.provider_chain("BTCUSD")) == [("DemoAdapter", "demo")]


def test_catalog_crypto_appends_deriv_after_binance(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deriv stays appended for its real crypto map entries, never first."""
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    doubles = ProviderDoubles().patch(monkeypatch)
    chain = market_data.provider_chain("BTCUSD")
    assert [source for _, source in chain] == ["binance", "deriv"]
    assert doubles.binance.constructions == 1
    assert doubles.deriv.constructions == 1


def test_catalog_crypto_fetch_prefers_binance_over_deriv(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Binance hit for BTCUSD wins even when the Deriv fallback has candles."""
    _configure(monkeypatch, demo=False, deriv_enabled=True)
    doubles = ProviderDoubles().patch(monkeypatch)
    doubles.binance.candles = _candles(20, offset=1.0)
    doubles.deriv.candles = _candles(20, offset=5.0)

    result = asyncio.run(fetch_candles("BTCUSD", Interval.H1, 20))

    assert result.source == "binance"
    assert result.candles == doubles.binance.candles
    assert doubles.calls == ["binance"]
