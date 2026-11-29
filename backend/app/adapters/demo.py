"""Deterministic demo data provider. Used only when DEMO_MODE is enabled."""

import random
import time
from collections.abc import Callable

from app.adapters.base import ProviderAdapter
from app.models import AssetClass, Candle, Interval

_SECONDS_PER_CANDLE: dict[Interval, int] = {
    Interval.M1: 60,
    Interval.M5: 5 * 60,
    Interval.M15: 15 * 60,
    Interval.M30: 30 * 60,
    Interval.H1: 60 * 60,
    Interval.H2: 2 * 60 * 60,
    Interval.H4: 4 * 60 * 60,
    Interval.D1: 24 * 60 * 60,
    Interval.W1: 7 * 24 * 60 * 60,
    Interval.MO1: 30 * 24 * 60 * 60,
}


class DemoAdapter(ProviderAdapter):
    """Generates reproducible random-walk candles seeded by symbol and interval."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        super().__init__("demo")
        self._clock = clock
        self._base_prices = {
            "AAPL": 175.0,
            "MSFT": 380.0,
            "GOOGL": 140.0,
            "TSLA": 240.0,
            "SPY": 450.0,
            "NVDA": 500.0,
            "AMZN": 150.0,
        }

    async def check_health(self) -> tuple[bool, str | None]:
        return (True, None)

    def supports_asset_class(self, asset_class: AssetClass) -> bool:
        return True

    def _get_base_price(self, symbol: str) -> float:
        symbol_upper = symbol.upper()
        if symbol_upper in self._base_prices:
            return self._base_prices[symbol_upper]
        return random.Random(f"base:{symbol_upper}").uniform(50, 500)

    @staticmethod
    def _volatility(seconds_per_candle: int) -> float:
        if seconds_per_candle <= 15 * 60:
            return 0.005
        if seconds_per_candle <= 4 * 60 * 60:
            return 0.01
        return 0.02

    @staticmethod
    def _generate_candle(
        rng: random.Random, timestamp: int, prev_close: float, volatility: float
    ) -> Candle:
        open_price = prev_close * (1 + rng.gauss(0, volatility))
        high = open_price * (1 + abs(rng.gauss(0, volatility / 2)))
        low = open_price * (1 - abs(rng.gauss(0, volatility / 2)))
        close = rng.uniform(low, high)
        volume = int(rng.uniform(1_000_000, 10_000_000) * rng.uniform(0.5, 1.5))
        return Candle(
            t=timestamp,
            o=round(open_price, 2),
            h=round(high, 2),
            l=round(low, 2),
            c=round(close, 2),
            v=volume,
        )

    async def get_historical_data(
        self, symbol: str, interval: Interval, limit: int = 200
    ) -> list[Candle]:
        seconds = _SECONDS_PER_CANDLE[interval]
        rng = random.Random(f"{symbol.upper()}:{interval.value}:{limit}")
        end_time = int(self._clock()) // seconds * seconds
        timestamps = [end_time - i * seconds for i in range(limit)][::-1]

        volatility = self._volatility(seconds)
        current_price = self._get_base_price(symbol) * rng.uniform(0.85, 1.0)
        trend_direction = rng.choice([1, -1])
        trend_strength = rng.uniform(0.0001, 0.0005)

        candles: list[Candle] = []
        for timestamp in timestamps:
            candle = self._generate_candle(
                rng, timestamp, current_price, volatility + trend_direction * trend_strength
            )
            candles.append(candle)
            current_price = candle.c
            if rng.random() < 0.05:
                trend_direction *= -1
        return candles

    async def get_real_time_price(self, symbol: str) -> float:
        rng = random.Random(f"price:{symbol.upper()}:{int(self._clock()) // 5}")
        return round(self._get_base_price(symbol) * rng.uniform(0.995, 1.005), 2)

    async def close(self) -> None:
        return None
