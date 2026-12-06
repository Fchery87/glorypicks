"""Create a consistent SQLite backup using SQLite's online backup API."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path


def backup_database(source: Path, destination: Path, *, overwrite: bool = False) -> None:
    """Back up source to destination without copying live WAL files by hand."""
    if not source.is_file():
        raise FileNotFoundError(f"Source database does not exist: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Backup destination must differ from the source database")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"Backup destination already exists: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    source_connection = sqlite3.connect(source)
    destination_connection = sqlite3.connect(destination)
    try:
        source_connection.backup(destination_connection)
        result = destination_connection.execute("PRAGMA integrity_check").fetchone()
        if result != ("ok",):
            raise RuntimeError(f"Backup integrity check failed: {result}")
        destination_connection.commit()
    finally:
        destination_connection.close()
        source_connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        backup_database(args.source, args.destination, overwrite=args.overwrite)
    except (OSError, sqlite3.Error, RuntimeError, ValueError) as error:
        print(f"backup failed: {error}", file=sys.stderr)
        return 1
    print(f"backup created: {args.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
