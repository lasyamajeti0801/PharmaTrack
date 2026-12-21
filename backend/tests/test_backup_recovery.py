"""Tests for Task 098 database backup, retention pruning, checksum verification, and restore."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pytest
from scripts.backup_db import create_backup
from scripts.restore_db import restore_backup


def _init_sample_sqlite(db_path: Path, value: str) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY, label TEXT)")
        conn.execute("DELETE FROM ledger")
        conn.execute("INSERT INTO ledger (id, label) VALUES (1, ?)", (value,))
        conn.commit()


def _read_sample_sqlite(db_path: Path) -> str:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT label FROM ledger WHERE id = 1").fetchone()
    assert row is not None
    return str(row[0])


def test_backup_restore_roundtrip_and_checksum_validation(tmp_path: Path):
    src_db = tmp_path / "source.sqlite3"
    backup_dir = tmp_path / "backups"
    _init_sample_sqlite(src_db, "BATCH-OK-098")

    manifest = create_backup(backup_dir, sqlite_path=src_db, keep_last=5)
    archive = backup_dir / manifest["artifact"]
    assert archive.exists()
    assert Path(f"{archive}.manifest.json").exists()

    # Overwrite database with corrupted content and restore from snapshot
    _init_sample_sqlite(src_db, "CORRUPTED")
    res = restore_backup(archive, target_sqlite=src_db)
    assert res["verified"] is True
    assert res["restored"] is True
    assert _read_sample_sqlite(src_db) == "BATCH-OK-098"

    # Tampered archive must be rejected before restore
    archive.write_bytes(b"tampered-bytes")
    with pytest.raises(ValueError, match="checksum mismatch"):
        restore_backup(archive, target_sqlite=src_db)


def test_backup_retention_pruning_keeps_latest_archives(tmp_path: Path):
    src_db = tmp_path / "source.sqlite3"
    backup_dir = tmp_path / "backups"
    _init_sample_sqlite(src_db, "RETENTION-CHECK")

    for i in range(3):
        create_backup(backup_dir, sqlite_path=src_db, keep_last=2)
        if i < 2:
            time.sleep(1.05)

    archives = list(backup_dir.glob("pharmatrack_*.sqlite3.gz"))
    manifests = list(backup_dir.glob("pharmatrack_*.manifest.json"))
    assert len(archives) == 2
    assert len(manifests) == 2
