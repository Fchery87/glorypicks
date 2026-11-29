"""Data retrieval router for historical candles."""

from fastapi import APIRouter, Query

from app.config import settings
from app.models import HistoricalDataResponse, Interval
from app.services.market_data import fetch_candles
from app.utils import CacheManager

router = APIRouter()

# Global cache instance (initialized in main.py)
_cache: CacheManager | None = None


def set_cache(cache: CacheManager) -> None:
    """Set the global cache instance."""
    global _cache
    _cache = cache


@router.get("/data", response_model=HistoricalDataResponse)
async def get_historical_data(
    symbol: str = Query(..., description="Trading symbol (e.g., AAPL, BTC/USDT)"),
    interval: Interval = Query(..., description="Timeframe interval"),
    limit: int = Query(200, ge=1, le=500, description="Number of candles to return"),
) -> HistoricalDataResponse:
    """Fetch historical OHLCV candles and report which provider supplied them."""
    fetch = await fetch_candles(
        symbol, interval, limit, cache=_cache if settings.CACHE_ENABLED else None
    )
    return HistoricalDataResponse(
        symbol=symbol, interval=interval, candles=fetch.candles, source=fetch.source
    )
