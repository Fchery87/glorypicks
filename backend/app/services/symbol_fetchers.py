"""Injectable provider-fetcher seams for the symbol catalog.

No fetcher is wired by default: constructing ``SymbolService`` without
``fetchers`` is entirely offline. A caller supplies one callable per provider
(and a clock), and the service merges those batches in ``PROVIDER_FETCH_ORDER``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.models.symbol import SymbolMetadata

Clock = Callable[[], float]
"""Clock returning seconds; injected so tests never sleep."""

SymbolFetcher = Callable[[], Sequence[SymbolMetadata]]
"""One provider's symbol batch. Failures are raised to the service."""

CatalogFetchers = Mapping[str, SymbolFetcher]

PROVIDER_FETCH_ORDER: tuple[str, ...] = (
    "finnhub",
    "alphavantage",
    "binance",
    "deriv",
)
"""Fixed precedence: the first occurrence of a normalised symbol wins."""

SNAPSHOT_SOURCE = "snapshot"
CURATED_SOURCE = "curated"
