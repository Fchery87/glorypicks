"""Explicit symbol map for Deriv market data.

Deriv identifiers must be confirmed against the public ``active_symbols`` call
before enabling the provider. Symbols not listed here fail closed: no request
is sent and no Deriv name is guessed.
"""

from typing import Literal

DerivSymbolKind = Literal["real", "synthetic", "prefer_deriv"]

# Normalised GloryPicks symbol -> (Deriv symbol, kind).
SYMBOL_MAP: dict[str, tuple[str, DerivSymbolKind]] = {
    "EUR/USD": ("frxEURUSD", "real"),
    "VOL100": ("R_100", "synthetic"),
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
