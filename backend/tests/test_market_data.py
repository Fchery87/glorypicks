"""Market data must report its source and never fall back to synthetic data silently."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.models import Candle, CandleFetch, Interval
from app.services import market_data
from app.services.market_data import ProviderUnavailableError, fetch_candles
from app.utils import CacheManager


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
