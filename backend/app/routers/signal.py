"""Signal generation router."""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.config import settings
from app.db import get_database
from app.engine import SignalEngine
from app.engine.kill_zones import KillZoneDetector, KillZoneType
from app.middleware.rate_limit import limiter, signal_limit
from app.models import (
    Candle,
    CandleFetch,
    DataSource,
    ICTMapResponse,
    Interval,
    SignalResponse,
)
from app.services.market_data import (
    ProviderUnavailableError,
    fetch_candles,
    source_allowed_now,
)
from app.utils import CacheManager
from app.utils.time import utc_now, utc_timestamp

logger = logging.getLogger(__name__)

router = APIRouter()

# Global cache instance
_cache: CacheManager | None = None
# Global signal engine instance with ICT strategies
_signal_engine: SignalEngine | None = None
# Initialize kill zone detector
_kill_zone_detector = KillZoneDetector()


def set_cache(cache: CacheManager) -> Any:
    """Set the global cache instance."""
    global _cache
    _cache = cache


def set_signal_engine(engine: SignalEngine) -> Any:
    """Set the global signal engine instance."""
    global _signal_engine
    _signal_engine = engine


def _active_cache() -> CacheManager | None:
    return _cache if settings.CACHE_ENABLED else None


def _engine() -> SignalEngine:
    global _signal_engine
    if _signal_engine is None:
        _signal_engine = SignalEngine()
    return _signal_engine


async def _fetch_optional(symbol: str, interval: Interval) -> CandleFetch | None:
    try:
        return await fetch_candles(symbol, interval, 200, cache=_active_cache())
    except ProviderUnavailableError:
        return None


async def compute_signal(symbol: str, style: str = "swing") -> SignalResponse:
    """Build the multi-timeframe signal. Shared by the HTTP route and WebSocket stream."""
    cache = _active_cache()
    if cache is not None:
        cached_signal = await cache.get_signal(symbol, style=style)
        if cached_signal is not None and all(
            source_allowed_now(source) for source in cached_signal.data_sources.values()
        ):
            return cached_signal

    fetches: dict[Interval, CandleFetch] = {}
    for interval in (Interval.M15, Interval.H1, Interval.D1):
        fetch = await _fetch_optional(symbol, interval)
        if fetch is not None:
            fetches[interval] = fetch
    if not fetches:
        raise ProviderUnavailableError(symbol)

    def candles_for(interval: Interval) -> list[Candle]:
        fetch = fetches.get(interval)
        return fetch.candles if fetch is not None else []

    signal = _engine().generate_signal(
        symbol=symbol,
        candles_15m=candles_for(Interval.M15),
        candles_1h=candles_for(Interval.H1),
        candles_1d=candles_for(Interval.D1),
        style=style,
    )
    data_sources: dict[str, DataSource] = {
        interval.value: fetch.source for interval, fetch in fetches.items()
    }
    signal = signal.model_copy(update={"data_sources": data_sources})
    if cache is not None:
        await cache.set_signal(symbol, signal, style=style)

    # Keep a durable copy for later review.
    price_at_signal = None
    if Interval.M15 in fetches and fetches[Interval.M15].candles:
        price_at_signal = fetches[Interval.M15].candles[-1].close
    get_database().record_signal(
        signal.model_dump(mode="json"),
        {
            "price_at_signal": price_at_signal,
            **(signal.trade_plan.model_dump(mode="json") if signal.trade_plan else {}),
        },
    )
    return signal


@router.get("/signal", response_model=SignalResponse)
@limiter.limit(signal_limit)
async def get_signal(
    request: Request,
    symbol: str = Query(..., description="Trading symbol (e.g., AAPL, BTC/USDT)"),
    style: str = Query("swing", pattern="^(swing|scalp)$"),
) -> SignalResponse:
    """Generate the multi-timeframe trading signal for a symbol."""
    try:
        return await compute_signal(symbol, style)
    except ProviderUnavailableError:
        raise
    except Exception:
        logger.exception("Error generating signal for %s", symbol)
        raise HTTPException(status_code=500, detail="Error generating signal")


@router.get("/signal/{symbol}/history")
async def get_signal_history(
    symbol: str, limit: int = Query(50, ge=1, le=200)
) -> list[dict[str, Any]]:
    """Return recorded signals for one symbol, newest first."""
    return get_database().list_signals(symbol, limit)


@router.get("/signal/{symbol}/ict", response_model=ICTMapResponse)
@limiter.limit(signal_limit)
async def get_ict_analysis(
    request: Request,
    symbol: str,
    interval: Interval = Query(Interval.H1),
    min_rr: float = Query(1.5, ge=1.0, le=5.0),
) -> ICTMapResponse:
    """Chart-ready ICT analysis for one symbol and interval."""
    try:
        fetch = await fetch_candles(symbol, interval, 200, cache=_active_cache())
        return _engine().generate_ict_map(
            symbol=symbol,
            candles=fetch.candles,
            interval=interval,
            min_rr=min_rr,
            source=fetch.source,
        )
    except ProviderUnavailableError:
        raise
    except Exception:
        logger.exception("Error generating ICT analysis for %s", symbol)
        raise HTTPException(status_code=500, detail="Error generating ICT analysis")


@router.get("/killzone")
async def get_kill_zone_status() -> Any:
    """
    Get current ICT Kill Zone status.

    Returns information about:
    - Current kill zone (London, NY, London Close, Asian)
    - Whether it's an optimal entry window
    - Time until next kill zone
    - Expected volatility level
    """
    try:
        current_timestamp = utc_timestamp()
        kill_zone_info = _kill_zone_detector.get_current_kill_zone(current_timestamp)

        # Get recommended timeframes
        recommended_timeframes = _kill_zone_detector.get_recommended_timeframes(
            kill_zone_info.zone_type
        )

        # Get bias information
        bias_info = _kill_zone_detector.get_kill_zone_bias(kill_zone_info.zone_type)

        return {
            "zone_type": kill_zone_info.zone_type.value,
            "zone_name": kill_zone_info.zone_type.value.replace("_", " ").title(),
            "is_active": kill_zone_info.is_active,
            "time_until_next": kill_zone_info.time_until_next,
            "time_remaining": kill_zone_info.time_remaining,
            "session": kill_zone_info.session.value,
            "optimal_for_entries": kill_zone_info.optimal_for_entries,
            "volatility_expected": kill_zone_info.volatility_expected,
            "rationale": kill_zone_info.rationale,
            "recommended_timeframes": recommended_timeframes,
            "bias": bias_info.get("bias"),
            "timestamp": current_timestamp,
            "formatted_time": utc_now().strftime("%Y-%m-%d %H:%M UTC"),
        }

    except Exception as e:
        logger.error(f"Error getting kill zone status: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting kill zone status: {str(e)}")


@router.get("/killzone/all")
async def get_all_kill_zones() -> Any:
    """
    Get information about all kill zones and their schedules.

    Returns schedule for all kill zone types.
    """
    try:
        zones = {}

        for zone_type in KillZoneType:
            if zone_type != KillZoneType.OFF_HOURS:
                bias = _kill_zone_detector.get_kill_zone_bias(zone_type)
                zones[zone_type.value] = {
                    "name": zone_type.value.replace("_", " ").title(),
                    "time_window": {
                        "london_kill_zone": "3:00 AM - 5:00 AM EST",
                        "ny_kill_zone": "9:30 AM - 11:30 AM EST",
                        "london_close": "11:00 AM - 12:00 PM EST",
                        "asian_session": "8:00 PM - 12:00 AM EST",
                    }.get(zone_type.value),
                    "bias": bias.get("bias"),
                    "optimal_strategies": bias.get("optimal_strategies", []),
                    "entry_criteria": bias.get("entry_criteria", []),
                    "warnings": bias.get("warnings", []),
                }

        return {
            "current_time": utc_now().strftime("%Y-%m-%d %H:%M UTC"),
            "timezone_note": "All times in EST (New York)",
            "kill_zones": zones,
        }

    except Exception as e:
        logger.error(f"Error getting all kill zones: {e}")
        raise HTTPException(
            status_code=500, detail=f"Error getting kill zone information: {str(e)}"
        )
