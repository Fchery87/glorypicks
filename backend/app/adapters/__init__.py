"""Adapter initialization and provider management."""

from app.adapters import deriv_symbols
from app.adapters.alphavantage import AlphaVantageAdapter
from app.adapters.base import ProviderAdapter
from app.adapters.binance import BinanceAdapter
from app.adapters.demo import DemoAdapter
from app.adapters.deriv import DerivAdapter
from app.adapters.finnhub import FinnhubAdapter

__all__ = [
    "ProviderAdapter",
    "FinnhubAdapter",
    "AlphaVantageAdapter",
    "BinanceAdapter",
    "DemoAdapter",
    "DerivAdapter",
    "deriv_symbols",
]
