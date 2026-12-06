"""Operational tests for WAL-safe SQLite backup and restore commands."""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
BACKUP = ROOT / "scripts" / "backup_glorypicks.py"
RESTORE = ROOT / "scripts" / "restore_glorypicks.py"


def create_database(path: Path, value: str) -> None:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE records (value TEXT NOT NULL)")
    connection.execute("INSERT INTO records VALUES (?)", (value,))
    connection.commit()
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("INSERT INTO records VALUES (?)", ("latest",))
    connection.commit()
    connection.close()


def run_script(
    script: Path, *args: Path, overwrite: bool = False
) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, str(script), *(str(arg) for arg in args)]
    if overwrite:
        command.append("--overwrite")
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)


def test_backup_and_restore_preserve_wal_committed_data(tmp_path: Path) -> None:
    source = tmp_path / "source.db"
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    create_database(source, "owner")

    assert run_script(BACKUP, source, backup).returncode == 0
    assert run_script(RESTORE, backup, restored).returncode == 0

    connection = sqlite3.connect(restored)
    assert connection.execute("SELECT value FROM records ORDER BY rowid").fetchall() == [
        ("owner",),
        ("latest",),
    ]
    connection.close()


def test_backup_and_restore_refuse_missing_or_existing_paths(tmp_path: Path) -> None:
    source = tmp_path / "source.db"
    backup = tmp_path / "backup.db"
    create_database(source, "record")
    assert run_script(BACKUP, source, backup).returncode == 0
    assert run_script(BACKUP, source, backup).returncode != 0
    assert run_script(RESTORE, tmp_path / "missing.db", tmp_path / "restored.db").returncode != 0
