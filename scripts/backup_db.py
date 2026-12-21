"""Automated database backup utility supporting PostgreSQL (pg_dump) and SQLite snapshots."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    """Return hex SHA-256 digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def prune_old_backups(output_dir: Path, keep_last: int) -> int:
    """Remove oldest backup archives (and manifests) beyond retention count."""
    if keep_last <= 0:
        return 0
    archives = sorted(
        [*output_dir.glob("pharmatrack_*.sqlite3.gz"), *output_dir.glob("pharmatrack_*.sql.gz")],
        key=lambda p: p.name,
        reverse=True,
    )
    removed = 0
    for stale in archives[keep_last:]:
        manifest = Path(f"{stale}.manifest.json")
        stale.unlink(missing_ok=True)
        manifest.unlink(missing_ok=True)
        removed += 1
    return removed


def create_backup(
    output_dir: Path,
    *,
    database_url: str | None = None,
    sqlite_path: Path | None = None,
    keep_last: int = 7,
) -> dict[str, Any]:
    """Create a gzipped, SHA-256 verified backup of SQLite or PostgreSQL."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    db_url = database_url if database_url is not None else os.getenv("DATABASE_URL", "")

    if db_url.startswith(("postgres://", "postgresql://")) and sqlite_path is None:
        engine = "postgresql"
        archive_path = output_dir / f"pharmatrack_{ts}.sql.gz"
        proc = subprocess.run(
            ["pg_dump", "--no-owner", "--no-acl", db_url],
            capture_output=True,
            check=True,
        )
        with gzip.open(archive_path, "wb") as gz:
            gz.write(proc.stdout)
    else:
        engine = "sqlite3"
        src = sqlite_path or (Path(__file__).resolve().parent.parent / "backend" / "db.sqlite3")
        if not src.exists():
            raise FileNotFoundError(f"SQLite database not found at {src}")
        tmp_copy = output_dir / f".tmp_snapshot_{ts}.sqlite3"
        archive_path = output_dir / f"pharmatrack_{ts}.sqlite3.gz"
        with (
            closing(sqlite3.connect(src)) as src_conn,
            closing(sqlite3.connect(tmp_copy)) as dst_conn,
        ):
            src_conn.backup(dst_conn)
        try:
            with tmp_copy.open("rb") as raw_in, gzip.open(archive_path, "wb") as gz_out:
                shutil.copyfileobj(raw_in, gz_out)
        finally:
            tmp_copy.unlink(missing_ok=True)

    digest = sha256_file(archive_path)
    manifest = {
        "timestamp_utc": ts,
        "engine": engine,
        "artifact": archive_path.name,
        "size_bytes": archive_path.stat().st_size,
        "sha256": digest,
    }
    manifest_path = Path(f"{archive_path}.manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    prune_old_backups(output_dir, keep_last=keep_last)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a verified PharmaTrack DB backup.")
    parser.add_argument("--output-dir", type=Path, default=Path("backups"))
    parser.add_argument("--sqlite-path", type=Path, default=None)
    parser.add_argument("--keep-last", type=int, default=7)
    args = parser.parse_args()
    manifest = create_backup(
        args.output_dir,
        sqlite_path=args.sqlite_path,
        keep_last=args.keep_last,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
