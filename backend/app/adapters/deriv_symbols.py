"""Explicit symbol map for Deriv market data.

Identifiers were confirmed against the public ``active_symbols`` call on
2026-11-29: forex pairs use the ``frx`` prefix, crypto uses ``cry``, and
``R_100`` is the Volatility 100 Index. Stocks and US ETFs are not offered by
this Deriv API, so they are deliberately absent. Symbols not listed here fail
closed: no request is sent and no Deriv name is guessed.

Catalog symbols are listed first so reverse mapping reports the canonical
GloryPicks symbol rather than a separator alias.
"""

from typing import Literal

DerivSymbolKind = Literal["real", "synthetic", "prefer_deriv"]

# Normalised GloryPicks symbol -> (Deriv symbol, kind).
SYMBOL_MAP: dict[str, tuple[str, DerivSymbolKind]] = {
    # Canonical catalog symbols.
    "EURUSD": ("frxEURUSD", "real"),
    "GBPUSD": ("frxGBPUSD", "real"),
    "USDJPY": ("frxUSDJPY", "real"),
    "BTCUSD": ("cryBTCUSD", "real"),
    "ETHUSD": ("cryETHUSD", "real"),
    "VOL100": ("R_100", "synthetic"),
    # Separator aliases accepted by the symbol router.
    "EUR/USD": ("frxEURUSD", "real"),
    "GBP/USD": ("frxGBPUSD", "real"),
    "USD/JPY": ("frxUSDJPY", "real"),
    "BTC-USD": ("cryBTCUSD", "real"),
    "ETH-USD": ("cryETHUSD", "real"),
}


def normalize(symbol: str) -> str:
    """Normalise a GloryPicks symbol for lookup."""
    return symbol.strip().upper()


def map_symbol(symbol: str) -> str | None:
    """Return the Deriv identifier for a known symbol, or None."""
    entry = SYMBOL_MAP.get(normalize(symbol))
    return entry[0] if entry is not None else None


def classify(symbol: str) -> DerivSymbolKind | None:
    """Return how a known symbol should be routed, or None if unknown."""
    entry = SYMBOL_MAP.get(normalize(symbol))
    return entry[1] if entry is not None else None
