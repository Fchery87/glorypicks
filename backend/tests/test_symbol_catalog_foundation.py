"""Ticket 01: asset classes, honest symbol defaults and the catalog snapshot."""

import json
from pathlib import Path

from app.models import AssetClass
from app.models.symbol import SymbolMetadata
from app.services.symbol_snapshot import load_snapshot

ALL_CLASSES = {
    "stock",
    "crypto",
    "forex",
    "index",
    "commodity",
    "bond",
    "fixed_income",
    "etf",
    "derivative",
}


def test_asset_class_covers_all_nine_classes() -> None:
    assert {item.value for item in AssetClass} == ALL_CLASSES


def test_symbol_metadata_defaults_do_not_claim_live_data() -> None:
    entry = SymbolMetadata(symbol="US10Y", name="US 10Y", asset_class=AssetClass.BOND)
    assert entry.has_live_data is False
    assert entry.sector == ""
    assert entry.exchange == ""


def test_snapshot_loads_listing_only_entries(tmp_path: Path) -> None:
    path = tmp_path / "snapshot.json"
    path.write_text(
        json.dumps([{"symbol": "US10Y", "name": "US 10Y", "asset_class": "bond"}]),
        encoding="utf-8",
    )
    entries = load_snapshot(path)
    assert len(entries) == 1
    assert entries[0].symbol == "US10Y"
    assert entries[0].has_live_data is False
