"""Checksum-verified database restoration utility for PharmaTrack."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scripts.backup_db import sha256_file


def verify_backup_integrity(archive_path: Path) -> dict[str, Any]:
    """Validate backup archive existence and SHA-256 digest against manifest."""
    if not archive_path.exists():
        raise FileNotFoundError(f"Backup archive not found: {archive_path}")
    manifest_path = Path(f"{archive_path}.manifest.json")
    if not manifest_path.exists():
        raise FileNotFoundError(f"Backup manifest missing: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha = sha256_file(archive_path)
    expected_sha = manifest.get("sha256", "")
    if actual_sha != expected_sha:
        raise ValueError(
            f"Backup checksum mismatch for {archive_path.name}: "
            f"expected {expected_sha}, got {actual_sha}"
        )
    return manifest


def restore_backup(
    archive_path: Path,
    *,
    target_sqlite: Path | None = None,
    database_url: str | None = None,
    verify_only: bool = False,
) -> dict[str, Any]:
    """Verify backup integrity and restore into target SQLite file or PostgreSQL."""
    manifest = verify_backup_integrity(archive_path)
    if verify_only:
        return {"verified": True, "restored": False, "manifest": manifest}

    engine = manifest.get("engine", "sqlite3")
    if engine == "postgresql":
        db_url = database_url if database_url is not None else os.getenv("DATABASE_URL", "")
        if not db_url:
            raise ValueError("DATABASE_URL is required to restore a PostgreSQL dump.")
        with gzip.open(archive_path, "rb") as gz_in:
            sql_bytes = gz_in.read()
        subprocess.run(["psql", db_url], input=sql_bytes, check=True)
    else:
        dest = target_sqlite or (Path(__file__).resolve().parent.parent / "backend" / "db.sqlite3")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_dest = dest.with_suffix(".restoring.sqlite3")
        try:
            with gzip.open(archive_path, "rb") as gz_in, tmp_dest.open("wb") as raw_out:
                shutil.copyfileobj(gz_in, raw_out)
            shutil.move(str(tmp_dest), str(dest))
        finally:
            tmp_dest.unlink(missing_ok=True)

    return {"verified": True, "restored": True, "manifest": manifest}


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify & restore PharmaTrack DB backup.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--target-sqlite", type=Path, default=None)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    result = restore_backup(
        args.archive,
        target_sqlite=args.target_sqlite,
        verify_only=args.verify_only,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
