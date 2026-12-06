"""Restore a SQLite backup atomically and refuse accidental overwrites."""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import tempfile
from pathlib import Path


def restore_database(source: Path, destination: Path, *, overwrite: bool = False) -> None:
    """Restore source to destination through a temporary validated database."""
    if not source.is_file():
        raise FileNotFoundError(f"Backup database does not exist: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Restore destination must differ from the backup database")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"Restore destination already exists: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    source_connection = sqlite3.connect(source)
    try:
        source_result = source_connection.execute("PRAGMA integrity_check").fetchone()
        if source_result != ("ok",):
            raise RuntimeError(f"Backup integrity check failed: {source_result}")

        with tempfile.NamedTemporaryFile(
            dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
        temporary_connection = sqlite3.connect(temporary_path)
        try:
            source_connection.backup(temporary_connection)
            result = temporary_connection.execute("PRAGMA integrity_check").fetchone()
            if result != ("ok",):
                raise RuntimeError(f"Restored database integrity check failed: {result}")
            temporary_connection.commit()
        finally:
            temporary_connection.close()
        os.replace(temporary_path, destination)
        temporary_path = None
    finally:
        source_connection.close()
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        restore_database(args.source, args.destination, overwrite=args.overwrite)
    except (OSError, sqlite3.Error, RuntimeError, ValueError) as error:
        print(f"restore failed: {error}", file=sys.stderr)
        return 1
    print(f"database restored: {args.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
