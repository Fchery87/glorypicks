"""Ticket 02: injected fetchers, TTL refresh and graceful catalog merging.

Every fetcher and the clock are injected here, so these tests never contact a
provider and never sleep.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import pytest

from app.config import Settings, settings
from app.models import AssetClass
from app.models.symbol import SymbolMetadata
from app.services.symbol_fetchers import (
    CURATED_SOURCE,
    PROVIDER_FETCH_ORDER,
    SNAPSHOT_SOURCE,
)
from app.services.symbol_service import SymbolService

SNAPSHOT_ENTRIES: list[dict[str, str]] = [
    {"symbol": "US10Y", "name": "US 10Y", "asset_class": "bond"},
    {"symbol": "XAUUSD", "name": "Gold / US Dollar", "asset_class": "commodity"},
]


class FakeClock:
    """Deterministic clock: time moves only when the test says so."""

    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class ChangingFetcher:
    """Fetcher whose result can be replaced without rebuilding the service."""

    def __init__(self, entries: Sequence[SymbolMetadata]) -> None:
        self.entries = entries
        self.calls = 0

    def __call__(self) -> Sequence[SymbolMetadata]:
        self.calls += 1
        return self.entries


def make_entry(
    symbol: str, name: str, asset_class: AssetClass = AssetClass.STOCK
) -> SymbolMetadata:
    return SymbolMetadata(symbol=symbol, name=name, asset_class=asset_class)


def write_snapshot(path: Path, entries: object | None = None) -> Path:
    path.write_text(json.dumps(SNAPSHOT_ENTRIES if entries is None else entries), encoding="utf-8")
    return path


def test_default_ttl_is_configured_and_drives_refresh(tmp_path: Path) -> None:
    assert settings.SYMBOL_CATALOG_TTL_SECONDS == 3600
    assert Settings().SYMBOL_CATALOG_TTL_SECONDS == 3600

    clock = FakeClock()
    fetcher = ChangingFetcher([make_entry("FRESH", "Fresh entry")])
    service = SymbolService(
        fetchers={"finnhub": fetcher},
        clock=clock,
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert fetcher.calls == 1  # initial load only

    clock.advance(settings.SYMBOL_CATALOG_TTL_SECONDS - 1)
    assert service.search("FRESH") != []
    assert fetcher.calls == 1  # still inside the TTL

    clock.advance(1)
    assert service.search("FRESH") != []
    assert fetcher.calls == 2  # TTL expired, refreshed once


def test_provider_fetch_is_deferred_until_first_catalog_access(tmp_path: Path) -> None:
    clock = FakeClock()
    fetcher = ChangingFetcher([make_entry("LAZY", "Lazy entry")])
    service = SymbolService(
        fetchers={"finnhub": fetcher},
        clock=clock,
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
        defer_initial_fetch=True,
    )
    assert fetcher.calls == 0
    assert service.get("LAZY") is not None
    assert fetcher.calls == 1


def test_injected_clock_is_used_for_every_catalog_access(tmp_path: Path) -> None:
    clock = FakeClock()
    fetcher = ChangingFetcher([make_entry("ONE", "One")])
    service = SymbolService(
        fetchers={"finnhub": fetcher},
        clock=clock,
        ttl_seconds=10,
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert fetcher.calls == 1

    for accessor in (
        lambda: service.search("ONE"),
        lambda: service.get("ONE"),
        lambda: service.trending(limit=1),
        lambda: service.recent("one", limit=1),
    ):
        clock.advance(10)
        accessor()
    assert fetcher.calls == 5  # one per expired access, no sleeping and no network


def test_provider_precedence_and_first_duplicate_wins(tmp_path: Path) -> None:
    assert PROVIDER_FETCH_ORDER == ("finnhub", "alphavantage", "binance", "deriv")

    calls: list[str] = []

    def finnhub() -> Sequence[SymbolMetadata]:
        calls.append("finnhub")
        return [
            make_entry("DUP", "finnhub first"),
            make_entry(" dup ", "finnhub second"),
            make_entry("SHARED", "finnhub shared"),
        ]

    def alphavantage() -> Sequence[SymbolMetadata]:
        calls.append("alphavantage")
        return [make_entry("Shared", "alpha shared"), make_entry("ALPHA", "alpha only")]

    def binance() -> Sequence[SymbolMetadata]:
        calls.append("binance")
        return [
            make_entry("SHARED", "binance shared"),
            make_entry("CRYPTO1", "binance crypto", AssetClass.CRYPTO),
        ]

    def deriv() -> Sequence[SymbolMetadata]:
        calls.append("deriv")
        return [
            make_entry("SHARED", "deriv shared"),
            make_entry("DERIV1", "deriv only", AssetClass.DERIVATIVE),
        ]

    service = SymbolService(
        fetchers={
            "finnhub": finnhub,
            "alphavantage": alphavantage,
            "binance": binance,
            "deriv": deriv,
        },
        clock=FakeClock(),
        ttl_seconds=60,
        snapshot_path=write_snapshot(
            tmp_path / "snapshot.json",
            [
                {"symbol": "SHARED", "name": "snapshot shared", "asset_class": "bond"},
                {"symbol": "BOND1", "name": "Bond one", "asset_class": "bond"},
            ],
        ),
    )
    assert calls == list(PROVIDER_FETCH_ORDER)
    assert service.get("DUP") is not None
    assert service.get("DUP").name == "finnhub first"  # first occurrence inside a provider
    assert service.get("SHARED") is not None
    assert service.get("SHARED").name == "finnhub shared"  # highest-precedence provider wins
    assert service.get("ALPHA") is not None and service.get("ALPHA").name == "alpha only"
    assert service.get("CRYPTO1") is not None and service.get("CRYPTO1").name == "binance crypto"
    assert service.get("DERIV1") is not None and service.get("DERIV1").name == "deriv only"
    assert service.get("BOND1") is not None and service.get("BOND1").asset_class == AssetClass.BOND


def test_snapshot_is_a_permanent_floor(tmp_path: Path) -> None:
    service = SymbolService(
        fetchers={},
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert service.get("US10Y") is not None
    assert service.get("US10Y").asset_class == AssetClass.BOND
    assert service.get("XAUUSD") is not None
    assert service.get("XAUUSD").asset_class == AssetClass.COMMODITY


def test_curated_entries_are_listing_only_without_configured_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "")
    monkeypatch.setattr(settings, "ALPHAVANTAGE_API_KEY", "")
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    service = SymbolService(
        fetchers={},
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    entries = service.search("", limit=100)
    live = [entry for entry in entries if entry.has_live_data]
    assert {entry.symbol for entry in live} == {"BTCUSD", "ETHUSD", "SOLUSD"}
    assert service.get("US10Y") is not None and service.get("US10Y").has_live_data is False
    assert service.get("XAUUSD") is not None and service.get("XAUUSD").has_live_data is False


def test_live_capability_uses_current_settings_without_catalog_refresh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "")
    monkeypatch.setattr(settings, "ALPHAVANTAGE_API_KEY", "")
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    service = SymbolService(
        fetchers={},
        clock=FakeClock(),
        ttl_seconds=3600,
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )

    assert service.get("AAPL") is not None and service.get("AAPL").has_live_data is False

    monkeypatch.setattr(settings, "FINNHUB_API_KEY", "configured")
    assert service.get("AAPL") is not None and service.get("AAPL").has_live_data is True

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    assert service.get("AAPL") is not None and service.get("AAPL").has_live_data is False


def test_deriv_capability_requires_real_opt_in_and_excludes_synthetic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "DERIV_ENABLED", False)
    monkeypatch.setattr(settings, "DERIV_APP_ID", "")
    service = SymbolService(
        fetchers={
            "deriv": lambda: [
                make_entry("EURUSD", "Euro / US Dollar", AssetClass.FOREX),
                make_entry("VOL100", "Volatility 100", AssetClass.INDEX),
            ]
        },
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )

    assert service.get("EURUSD") is not None and service.get("EURUSD").has_live_data is False
    assert service.get("VOL100") is not None and service.get("VOL100").has_live_data is False

    monkeypatch.setattr(settings, "DERIV_ENABLED", True)
    monkeypatch.setattr(settings, "DERIV_APP_ID", "personal-test-app")
    assert service.get("EURUSD") is not None and service.get("EURUSD").has_live_data is True
    assert service.get("VOL100") is not None and service.get("VOL100").has_live_data is False


def test_trending_keeps_curated_insertion_order_after_merge(tmp_path: Path) -> None:
    service = SymbolService(
        fetchers={"finnhub": lambda: [make_entry("EXTRA", "Extra entry")]},
        clock=FakeClock(),
        ttl_seconds=60,
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    symbols = [entry.symbol for entry in service.trending(limit=100)]
    assert symbols == [
        "AAPL",
        "MSFT",
        "NVDA",
        "TSLA",
        "AMZN",
        "GOOGL",
        "SPY",
        "QQQ",
        "BTCUSD",
        "ETHUSD",
        "SOLUSD",
        "EURUSD",
        "GBPUSD",
        "USDJPY",
    ]
    assert "US10Y" not in symbols
    assert "EXTRA" not in symbols


def test_provenance_is_stored_for_each_entry(tmp_path: Path) -> None:
    service = SymbolService(
        fetchers={
            "finnhub": lambda: [make_entry("FH1", "Finnhub one")],
            "binance": lambda: [make_entry("BN1", "Binance one", AssetClass.CRYPTO)],
        },
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert service.provenance_for("FH1") == "finnhub"
    assert service.provenance_for("BN1") == "binance"
    assert service.provenance_for("AAPL") == CURATED_SOURCE
    assert service.provenance_for("US10Y") == SNAPSHOT_SOURCE
    assert service.provenance_for("does.not.exist") is None


def test_failing_batch_is_skipped_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def broken() -> Sequence[SymbolMetadata]:
        raise TimeoutError("finnhub timed out")

    service = SymbolService(
        fetchers={
            "finnhub": broken,
            "binance": lambda: [make_entry("BN1", "Binance one", AssetClass.CRYPTO)],
        },
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert service.get("BN1") is not None
    assert service.get("US10Y") is not None
    assert service.get("AAPL") is not None
    assert "finnhub" in caplog.text.lower()


def test_all_provider_batches_can_fail_without_empty_catalog(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def broken() -> Sequence[SymbolMetadata]:
        raise RuntimeError("provider down")

    service = SymbolService(
        fetchers={"finnhub": broken, "alphavantage": broken, "binance": broken, "deriv": broken},
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    entries = service.search("", limit=100)
    assert entries != []
    assert service.get("US10Y") is not None
    assert service.get("AAPL") is not None
    assert caplog.text.lower().count("failed") >= 4


def test_malformed_batch_is_skipped_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def malformed() -> Sequence[SymbolMetadata]:
        return cast(Sequence[SymbolMetadata], {"symbol": "NOPE", "name": "Nope"})

    service = SymbolService(
        fetchers={
            "alphavantage": malformed,
            "binance": lambda: [make_entry("BN1", "Binance one", AssetClass.CRYPTO)],
        },
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert service.get("BN1") is not None
    assert service.get("NOPE") is None
    assert service.get("US10Y") is not None
    assert "alphavantage" in caplog.text.lower()


def test_malformed_entries_are_dropped_but_valid_ones_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def messy() -> Sequence[SymbolMetadata]:
        return cast(
            Sequence[SymbolMetadata],
            [
                make_entry("KEEP", "Keep this"),
                {"symbol": "BAD", "name": "Bad", "asset_class": "stock"},
                make_entry("bad symbol!", "Invalid symbol"),
                "junk",
            ],
        )

    service = SymbolService(
        fetchers={"finnhub": messy},
        clock=FakeClock(),
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    assert service.get("KEEP") is not None
    assert service.get("BAD") is None
    assert service.search("Invalid symbol") == []
    assert "finnhub" in caplog.text.lower()


def test_missing_snapshot_is_logged_and_service_starts(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    service = SymbolService(
        fetchers={"finnhub": lambda: [make_entry("FH1", "Finnhub one")]},
        clock=FakeClock(),
        snapshot_path=tmp_path / "missing.json",
    )
    assert service.get("FH1") is not None
    assert service.get("AAPL") is not None
    assert "snapshot" in caplog.text.lower()


def test_invalid_snapshot_is_logged_and_service_starts(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "snapshot.json"
    path.write_text("{ not valid json", encoding="utf-8")
    service = SymbolService(
        fetchers={"binance": lambda: [make_entry("BN1", "Binance one", AssetClass.CRYPTO)]},
        clock=FakeClock(),
        snapshot_path=path,
    )
    assert service.get("BN1") is not None
    assert service.get("AAPL") is not None
    assert "snapshot" in caplog.text.lower()


def test_recent_drops_symbols_absent_from_a_refreshed_catalog(tmp_path: Path) -> None:
    clock = FakeClock()
    fetcher = ChangingFetcher([make_entry("VANISH", "Vanishing entry")])
    service = SymbolService(
        fetchers={"finnhub": fetcher},
        clock=clock,
        ttl_seconds=10,
        snapshot_path=write_snapshot(tmp_path / "snapshot.json"),
    )
    service.record_recent("one", "VANISH")
    assert [item.symbol for item in service.recent("one")] == ["VANISH"]

    fetcher.entries = []
    clock.advance(10)
    service.search("")  # trigger the refresh
    assert service.get("VANISH") is None
    assert service.recent("one") == []
