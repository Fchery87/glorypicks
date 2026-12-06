"""Typed symbol catalog and per-session discovery history."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Sequence
from pathlib import Path

from app.adapters import deriv_symbols
from app.config import settings
from app.db import get_database
from app.models import AssetClass
from app.models.symbol import SymbolMetadata
from app.services.symbol_fetchers import (
    CURATED_SOURCE,
    PROVIDER_FETCH_ORDER,
    SNAPSHOT_SOURCE,
    CatalogFetchers,
    Clock,
    SymbolFetcher,
)
from app.services.symbol_snapshot import SNAPSHOT_PATH, load_snapshot

logger = logging.getLogger(__name__)


class SymbolService:
    """Searches a merged catalog and stores recent symbols scoped by session."""

    def __init__(
        self,
        fetchers: CatalogFetchers | None = None,
        clock: Clock | None = None,
        ttl_seconds: int | None = None,
        snapshot_path: Path | None = None,
        defer_initial_fetch: bool = False,
    ) -> None:
        # An empty default keeps construction offline; provider wiring is injected.
        self._fetchers: CatalogFetchers = {} if fetchers is None else fetchers
        self._clock: Clock = clock if clock is not None else time.monotonic
        self._ttl_seconds = (
            settings.SYMBOL_CATALOG_TTL_SECONDS if ttl_seconds is None else ttl_seconds
        )
        self._snapshot_path = SNAPSHOT_PATH if snapshot_path is None else snapshot_path
        self._catalog: dict[str, SymbolMetadata] = {}
        self._provenance: dict[str, str] = {}
        self._curated_order = list(_default_catalog())
        self._last_refresh = self._clock()
        self._rebuild_catalog(fetch_providers=not defer_initial_fetch)
        if defer_initial_fetch:
            self._last_refresh -= self._ttl_seconds

    def _ensure_fresh(self) -> None:
        """Refresh once the injected clock has passed the configured TTL."""
        now = self._clock()
        if now - self._last_refresh >= self._ttl_seconds:
            self._rebuild_catalog()
            self._last_refresh = now

    @staticmethod
    def _fetch_batch(fetcher: SymbolFetcher, provider: str) -> Sequence[SymbolMetadata]:
        """Call one fetcher and reject a batch that is not a sequence."""
        batch = fetcher()
        if not isinstance(batch, Sequence) or isinstance(batch, (str, bytes)):
            raise TypeError(f"{provider} returned a non-sequence batch")
        return batch

    @staticmethod
    def _merge_entry(
        catalog: dict[str, SymbolMetadata],
        provenance: dict[str, str],
        entry: SymbolMetadata,
        source: str,
    ) -> SymbolMetadata | None:
        """Add the first entry for a normalised symbol; later ones lose."""
        try:
            normalized = SymbolService.normalize_symbol(entry.symbol)
        except ValueError:
            logger.warning("Dropping malformed %s catalog entry: %r", source, entry.symbol)
            return None
        if normalized in catalog:
            return None
        accepted = entry.model_copy(update={"symbol": normalized})
        catalog[normalized] = accepted
        provenance[normalized] = source
        return accepted

    def _rebuild_catalog(self, *, fetch_providers: bool = True) -> None:
        """Fetch every provider, then merge the curated floor and snapshot."""
        catalog: dict[str, SymbolMetadata] = {}
        provenance: dict[str, str] = {}

        providers = PROVIDER_FETCH_ORDER if fetch_providers else ()
        for provider in providers:
            fetcher = self._fetchers.get(provider)
            if fetcher is None:
                continue
            try:
                batch = self._fetch_batch(fetcher, provider)
            except Exception:
                logger.warning(
                    "Failed to fetch symbol catalog batch from %s; skipping it",
                    provider,
                    exc_info=True,
                )
                continue
            accepted_count = 0
            for raw in batch:
                if not isinstance(raw, SymbolMetadata):
                    logger.warning("Dropping malformed %s catalog entry: %r", provider, raw)
                    continue
                if self._merge_entry(catalog, provenance, raw, provider) is not None:
                    accepted_count += 1
            logger.debug("Catalog batch from %s contributed %d entries", provider, accepted_count)

        # The curated entries are provider-backed and stay live (ticket 01 behaviour).
        for entry in _default_catalog().values():
            accepted = self._merge_entry(catalog, provenance, entry, CURATED_SOURCE)
            if accepted is not None:
                accepted.has_live_data = True

        # The committed snapshot is the permanent floor, never a provider override.
        try:
            snapshot_entries = load_snapshot(self._snapshot_path)
        except Exception:
            logger.warning(
                "Failed to load symbol snapshot from %s; using provider entries only",
                self._snapshot_path,
                exc_info=True,
            )
        else:
            for entry in snapshot_entries:
                self._merge_entry(catalog, provenance, entry, SNAPSHOT_SOURCE)

        logger.info("Symbol catalog rebuilt with %d entries", len(catalog))
        self._catalog = catalog
        self._provenance = provenance

    def provenance_for(self, symbol: str) -> str | None:
        """Return the internal source of a catalog entry, if it is present."""
        self._ensure_fresh()
        try:
            normalized = self.normalize_symbol(symbol)
        except ValueError:
            return None
        return self._provenance.get(normalized)

    def _recent_symbols(self, session_id: str) -> list[str]:
        rows = get_database().query(
            "SELECT symbol FROM recent_symbols WHERE session_id = ? ORDER BY position",
            (session_id,),
        )
        return [str(row["symbol"]) for row in rows]

    @staticmethod
    def normalize_symbol(symbol: str) -> str:
        """Normalize a symbol and reject malformed values."""
        normalized = symbol.strip().upper()
        if (
            not normalized
            or len(normalized) > 32
            or any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-/" for char in normalized)
        ):
            raise ValueError("Invalid symbol")
        return normalized

    def search(
        self, query: str, asset_class: AssetClass | None = None, limit: int = 20
    ) -> list[SymbolMetadata]:
        """Return catalog entries matching symbol or name."""
        self._ensure_fresh()
        needle = query.strip().upper()
        matches = (
            self._with_capability(item)
            for item in self._catalog.values()
            if (not needle or needle in item.symbol or needle in item.name.upper())
            and (asset_class is None or item.asset_class == asset_class)
        )
        return sorted(matches, key=lambda item: (item.asset_class.value, item.symbol))[:limit]

    def get(self, symbol: str) -> SymbolMetadata | None:
        """Get metadata for a normalized symbol."""
        self._ensure_fresh()
        normalized = self.normalize_symbol(symbol)
        entry = self._catalog.get(normalized)
        return self._with_capability(entry) if entry is not None else None

    def record_recent(self, session_id: str, symbol: str) -> SymbolMetadata:
        """Record a symbol, moving it to the front of the session history."""
        self._ensure_fresh()
        normalized = self.normalize_symbol(symbol)
        metadata = self._catalog.get(normalized)
        if metadata is None:
            raise KeyError(normalized)
        history = [item for item in self._recent_symbols(session_id) if item != normalized]
        history.insert(0, normalized)
        history = history[:50]
        database = get_database()
        database.execute("DELETE FROM recent_symbols WHERE session_id = ?", (session_id,))
        for position, item in enumerate(history):
            database.execute(
                "INSERT INTO recent_symbols (session_id, symbol, position) VALUES (?, ?, ?)",
                (session_id, item, position),
            )
        return self._with_capability(metadata)

    def recent(self, session_id: str, limit: int = 20) -> list[SymbolMetadata]:
        """Return most recently recorded symbols still present in the catalog."""
        self._ensure_fresh()
        return [
            self._with_capability(self._catalog[symbol])
            for symbol in self._recent_symbols(session_id)[:limit]
            if symbol in self._catalog
        ]

    def trending(self, limit: int = 20) -> list[SymbolMetadata]:
        """Return the curated, stable trending ordering, not merge order."""
        self._ensure_fresh()
        return [
            self._with_capability(self._catalog[symbol])
            for symbol in self._curated_order[:limit]
            if symbol in self._catalog
        ]

    def _with_capability(self, entry: SymbolMetadata) -> SymbolMetadata:
        """Return an entry with live capability computed from current settings."""
        source = self._provenance.get(entry.symbol)
        has_live_data = self._has_live_data(entry, source)
        return entry.model_copy(update={"has_live_data": has_live_data})

    @staticmethod
    def _has_live_data(entry: SymbolMetadata, source: str | None) -> bool:
        """Determine whether the current configuration can provide live data."""
        if settings.DEMO_MODE or source is None or source == SNAPSHOT_SOURCE:
            return False
        if source == "finnhub":
            return bool(settings.FINNHUB_API_KEY)
        if source == "alphavantage":
            return bool(settings.ALPHAVANTAGE_API_KEY)
        if source == "binance":
            return entry.asset_class == AssetClass.CRYPTO
        if source == "deriv":
            return (
                settings.DERIV_ENABLED
                and bool(settings.DERIV_APP_ID.strip())
                and deriv_symbols.classify(entry.symbol) == "real"
            )
        if source == CURATED_SOURCE:
            if entry.asset_class == AssetClass.CRYPTO:
                return True
            return bool(settings.FINNHUB_API_KEY or settings.ALPHAVANTAGE_API_KEY)
        return False


def _default_catalog() -> dict[str, SymbolMetadata]:
    entries: Iterable[SymbolMetadata] = [
        SymbolMetadata(
            symbol="AAPL",
            name="Apple Inc.",
            asset_class=AssetClass.STOCK,
            sector="Technology",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="MSFT",
            name="Microsoft Corporation",
            asset_class=AssetClass.STOCK,
            sector="Technology",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="NVDA",
            name="NVIDIA Corporation",
            asset_class=AssetClass.STOCK,
            sector="Technology",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="TSLA",
            name="Tesla, Inc.",
            asset_class=AssetClass.STOCK,
            sector="Consumer Cyclical",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="AMZN",
            name="Amazon.com, Inc.",
            asset_class=AssetClass.STOCK,
            sector="Consumer Cyclical",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="GOOGL",
            name="Alphabet Inc.",
            asset_class=AssetClass.STOCK,
            sector="Communication Services",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="SPY",
            name="SPDR S&P 500 ETF Trust",
            asset_class=AssetClass.INDEX,
            sector="Broad Market",
            exchange="NYSE Arca",
        ),
        SymbolMetadata(
            symbol="QQQ",
            name="Invesco QQQ Trust",
            asset_class=AssetClass.INDEX,
            sector="Broad Market",
            exchange="NASDAQ",
        ),
        SymbolMetadata(
            symbol="BTCUSD",
            name="Bitcoin / US Dollar",
            asset_class=AssetClass.CRYPTO,
            sector="Digital Assets",
            exchange="BINANCE",
        ),
        SymbolMetadata(
            symbol="ETHUSD",
            name="Ethereum / US Dollar",
            asset_class=AssetClass.CRYPTO,
            sector="Digital Assets",
            exchange="BINANCE",
        ),
        SymbolMetadata(
            symbol="SOLUSD",
            name="Solana / US Dollar",
            asset_class=AssetClass.CRYPTO,
            sector="Digital Assets",
            exchange="BINANCE",
        ),
        SymbolMetadata(
            symbol="EURUSD",
            name="Euro / US Dollar",
            asset_class=AssetClass.FOREX,
            sector="Currencies",
            exchange="FX",
        ),
        SymbolMetadata(
            symbol="GBPUSD",
            name="British Pound / US Dollar",
            asset_class=AssetClass.FOREX,
            sector="Currencies",
            exchange="FX",
        ),
        SymbolMetadata(
            symbol="USDJPY",
            name="US Dollar / Japanese Yen",
            asset_class=AssetClass.FOREX,
            sector="Currencies",
            exchange="FX",
        ),
    ]
    return {entry.symbol: entry for entry in entries}
