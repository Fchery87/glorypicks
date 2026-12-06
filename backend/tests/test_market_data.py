"""Market data must report its source and never fall back to synthetic data silently."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.models import Candle, CandleFetch, Interval
from app.routers import data as data_router
from app.services import market_data
from app.services.market_data import ProviderUnavailableError, fetch_candles
from app.utils import CacheManager

APP_ID = "test_app_id"


class FailingAdapter:
    async def get_historical_data(self, *args: Any, **kwargs: Any) -> list[Candle]:
        raise RuntimeError("provider down")

    async def close(self) -> None:
        return None


def _fail_all_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(
        market_data, "provider_chain", lambda symbol: [(FailingAdapter(), "finnhub")]
    )


def test_demo_mode_reports_demo_source() -> None:
    result = asyncio.run(fetch_candles("AAPL", Interval.H1, 10))
    assert result.source == "demo"
    assert len(result.candles) == 10


def test_no_synthetic_fallback_outside_demo_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    _fail_all_providers(monkeypatch)
    with pytest.raises(ProviderUnavailableError):
        asyncio.run(fetch_candles("AAPL", Interval.H1, 10))


def test_data_endpoint_returns_503_when_providers_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    _fail_all_providers(monkeypatch)
    with TestClient(app) as client:
        response = client.get("/data?symbol=ZZFAIL&interval=1h")
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Market data is temporarily unavailable for ZZFAIL.",
        "code": "provider_unavailable",
    }


def test_listing_only_catalog_symbol_returns_503_without_demo_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "")
    monkeypatch.setattr(settings, "ALPHAVANTAGE_API_KEY", "")
    with TestClient(app) as client:
        response = client.get("/data?symbol=US10Y&interval=1h")
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Market data is temporarily unavailable for US10Y.",
        "code": "provider_unavailable",
    }


def test_data_endpoint_reports_source() -> None:
    with TestClient(app) as client:
        body = client.get("/data?symbol=AAPL&interval=1h&limit=20").json()
    assert body["source"] == "demo"
    assert len(body["candles"]) == 20


def test_ict_map_reports_source() -> None:
    with TestClient(app) as client:
        body = client.get("/signal/AAPL/ict?interval=1h").json()
    assert body["source"] == "demo"


def test_signal_reports_source_per_interval() -> None:
    with TestClient(app) as client:
        body = client.get("/signal?symbol=AAPL").json()
    assert body["data_sources"] == {"15m": "demo", "1h": "demo", "1d": "demo"}


def test_signal_returns_503_when_every_interval_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _fail_all_providers(monkeypatch)
    with TestClient(app) as client:
        response = client.get("/signal?symbol=ZZFAIL")
    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"


def test_cached_candles_keep_their_source() -> None:
    cache = CacheManager(ttl_seconds=60)
    candle = Candle(t=0, o=1, h=1, l=1, c=1, v=1)
    asyncio.run(
        cache.set_candles("AAPL", Interval.H1, CandleFetch(candles=[candle], source="finnhub"))
    )
    cached = asyncio.run(cache.get_candles("AAPL", Interval.H1))
    assert cached is not None
    assert cached.source == "finnhub"


# --- Ticket 06: Deriv synthetic candles are reachable only in DEMO_MODE -----


def _scripted_candles(
    count: int = 20, *, offset: float = 0.0, volume: float = 1000.0
) -> list[Candle]:
    """Build distinguishable candles for offline adapter doubles."""
    return [
        Candle(
            t=i * 900,
            o=100 + offset + (i % 10) * 0.1,
            h=101 + offset + (i % 10) * 0.1,
            l=99 + offset + (i % 10) * 0.1,
            c=100.5 + offset + (i % 10) * 0.1,
            v=volume,
        )
        for i in range(count)
    ]


class RecordingAdapter:
    """Offline provider double that records each call and returns scripted candles."""

    def __init__(self, name: str, candles: list[Candle], calls: list[str]) -> None:
        self.name = name
        self.candles = candles
        self.calls = calls
        self.constructions = 0

    async def get_historical_data(
        self, symbol: str, interval: Interval, limit: int = 200
    ) -> list[Candle]:
        self.calls.append(self.name)
        return list(self.candles[-limit:])

    async def close(self) -> None:
        return None


class AdapterDoubles:
    """Adapter constructors replaced by offline doubles for demo and Deriv paths."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.demo = RecordingAdapter("demo", _scripted_candles(offset=1.0), self.calls)
        self.deriv = RecordingAdapter(
            "deriv_synthetic", _scripted_candles(offset=9.0, volume=0.0), self.calls
        )
        self.binance = RecordingAdapter("binance", [], self.calls)
        self.finnhub = RecordingAdapter("finnhub", [], self.calls)
        self.deriv_kwargs: dict[str, Any] = {}

    def patch(self, monkeypatch: pytest.MonkeyPatch) -> "AdapterDoubles":
        """Replace every adapter constructor the chain may reach."""

        def demo_factory() -> RecordingAdapter:
            self.demo.constructions += 1
            return self.demo

        def deriv_factory(app_id: str, **kwargs: Any) -> RecordingAdapter:
            self.deriv.constructions += 1
            self.deriv_kwargs = {"app_id": app_id, **kwargs}
            return self.deriv

        def finnhub_factory(key: str) -> RecordingAdapter:
            return self.finnhub

        def binance_factory() -> RecordingAdapter:
            return self.binance

        monkeypatch.setattr(market_data, "DemoAdapter", demo_factory)
        monkeypatch.setattr(market_data, "DerivAdapter", deriv_factory)
        monkeypatch.setattr(market_data, "FinnhubAdapter", finnhub_factory)
        monkeypatch.setattr(market_data, "BinanceAdapter", binance_factory)
        return self


def _configure_deriv(
    monkeypatch: pytest.MonkeyPatch,
    *,
    demo: bool,
    deriv_enabled: bool,
    app_id: str = APP_ID,
    finnhub_key: str = "",
) -> None:
    """Set every flag the gate depends on (conftest forces demo mode on)."""
    monkeypatch.setattr(settings, "DEMO_MODE", demo)
    monkeypatch.setattr(settings, "DERIV_ENABLED", deriv_enabled)
    monkeypatch.setattr(settings, "DERIV_APP_ID", app_id)
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", finnhub_key)
    monkeypatch.setattr(settings, "ALPHAVANTAGE_API_KEY", "")


def test_data_endpoint_uses_deriv_for_mapped_synthetic_in_demo_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_deriv(monkeypatch, demo=True, deriv_enabled=True)
    doubles = AdapterDoubles().patch(monkeypatch)

    with TestClient(app) as client:
        response = client.get("/data?symbol=VOL100&interval=15m&limit=20")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "deriv_synthetic"
    assert body["candles"] == [candle.model_dump() for candle in doubles.deriv.candles]
    assert body["candles"][0]["v"] == 0.0
    assert doubles.calls == ["deriv_synthetic"]
    assert doubles.demo.constructions == 0
    assert doubles.deriv_kwargs["app_id"] == APP_ID


@pytest.mark.parametrize("symbol", ["EUR/USD", "AAPL"])
@pytest.mark.parametrize("deriv_enabled", [True, False])
def test_data_endpoint_keeps_demo_for_non_synthetic_symbols_in_demo_mode(
    monkeypatch: pytest.MonkeyPatch, symbol: str, deriv_enabled: bool
) -> None:
    _configure_deriv(monkeypatch, demo=True, deriv_enabled=deriv_enabled)
    doubles = AdapterDoubles().patch(monkeypatch)

    with TestClient(app) as client:
        response = client.get(f"/data?symbol={symbol}&interval=15m&limit=20")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "demo"
    assert body["candles"] == [candle.model_dump() for candle in doubles.demo.candles]
    assert doubles.calls == ["demo"]
    assert doubles.deriv.constructions == 0


def test_data_endpoint_keeps_demo_for_synthetic_when_deriv_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_deriv(monkeypatch, demo=True, deriv_enabled=False)
    doubles = AdapterDoubles().patch(monkeypatch)

    with TestClient(app) as client:
        response = client.get("/data?symbol=VOL100&interval=15m&limit=20")

    assert response.status_code == 200
    assert response.json()["source"] == "demo"
    assert doubles.calls == ["demo"]
    assert doubles.deriv.constructions == 0


def test_provider_chain_has_no_deriv_for_synthetic_outside_demo_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_deriv(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn")
    doubles = AdapterDoubles().patch(monkeypatch)

    chain = market_data.provider_chain("VOL100")

    assert [source for _, source in chain] == ["finnhub"]
    assert doubles.deriv.constructions == 0


def test_data_endpoint_has_no_deriv_synthetic_path_outside_demo_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_deriv(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn")
    doubles = AdapterDoubles().patch(monkeypatch)

    with TestClient(app) as client:
        response = client.get("/data?symbol=VOL100&interval=15m&limit=20")

    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"
    assert doubles.calls == ["finnhub"]
    assert doubles.deriv.constructions == 0


def test_data_endpoint_rejects_cached_deriv_synthetic_outside_demo_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_deriv(monkeypatch, demo=False, deriv_enabled=True, finnhub_key="finn")
    doubles = AdapterDoubles().patch(monkeypatch)
    doubles.finnhub.candles = _scripted_candles(offset=2.0)
    cache = CacheManager(ttl_seconds=60)
    asyncio.run(
        cache.set_candles(
            "VOL100",
            Interval.M15,
            CandleFetch(
                candles=_scripted_candles(offset=9.0, volume=0.0), source="deriv_synthetic"
            ),
        )
    )

    with TestClient(app) as client:
        monkeypatch.setattr(data_router, "_cache", cache)
        response = client.get("/data?symbol=VOL100&interval=15m&limit=20")

    assert response.status_code == 200
    assert response.json()["source"] == "finnhub"
    assert doubles.calls == ["finnhub"]
    assert doubles.deriv.constructions == 0


# --- Ticket 05: catalog crypto symbols route to Binance --------------------


@pytest.mark.parametrize("symbol", ["BTCUSD", "ETHUSD", "SOLUSD", "BTC/USDT", "BTCUSDT"])
def test_catalog_crypto_symbols_are_crypto(symbol: str) -> None:
    """Catalog forms join the existing Binance forms as crypto symbols."""
    assert market_data.is_crypto(symbol)


@pytest.mark.parametrize("symbol", ["AAPL", "EURUSD"])
def test_non_crypto_symbols_stay_non_crypto(symbol: str) -> None:
    """Recognising catalog crypto must not reroute other asset classes."""
    assert not market_data.is_crypto(symbol)


@pytest.mark.parametrize("symbol", ["BTCUSD", "ETHUSD", "SOLUSD"])
def test_data_endpoint_reports_binance_for_catalog_crypto(
    monkeypatch: pytest.MonkeyPatch, symbol: str
) -> None:
    _configure_deriv(monkeypatch, demo=False, deriv_enabled=False)
    doubles = AdapterDoubles().patch(monkeypatch)
    doubles.binance.candles = _scripted_candles(offset=3.0)

    with TestClient(app) as client:
        monkeypatch.setattr(data_router, "_cache", CacheManager(ttl_seconds=60))
        response = client.get("/data", params={"symbol": symbol, "interval": "1h", "limit": 20})

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "binance"
    assert body["candles"] == [candle.model_dump() for candle in doubles.binance.candles]
    assert doubles.calls == ["binance"]


def test_data_endpoint_keeps_existing_binance_form(monkeypatch: pytest.MonkeyPatch) -> None:
    """The pre-existing BTC/USDT form must still report binance."""
    _configure_deriv(monkeypatch, demo=False, deriv_enabled=False)
    doubles = AdapterDoubles().patch(monkeypatch)
    doubles.binance.candles = _scripted_candles(offset=4.0)

    with TestClient(app) as client:
        monkeypatch.setattr(data_router, "_cache", CacheManager(ttl_seconds=60))
        response = client.get("/data", params={"symbol": "BTC/USDT", "interval": "1h", "limit": 20})

    assert response.status_code == 200
    assert response.json()["source"] == "binance"
    assert doubles.calls == ["binance"]
