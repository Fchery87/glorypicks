"""Load the committed fallback catalog snapshot."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.symbol import SymbolMetadata

SNAPSHOT_PATH = Path(__file__).resolve().parents[1] / "data" / "symbol_snapshot.json"


def load_snapshot(path: Path = SNAPSHOT_PATH) -> list[SymbolMetadata]:
    """Read listing-only entries from a JSON snapshot file.

    Raises if the file is missing, unreadable or malformed so callers can decide
    how to degrade; the committed file is validated by the test suite.
    """
    payload: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Symbol snapshot must be a JSON list")
    return [SymbolMetadata.model_validate(entry) for entry in payload]
