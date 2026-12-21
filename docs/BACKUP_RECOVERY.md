# PharmaTrack Database Backup & Disaster Recovery Runbook

## Recovery Objectives
- **Recovery Point Objective (RPO):** 24 hours (daily automated snapshots; 1 hour recommended via WAL archiving in production PostgreSQL).
- **Recovery Time Objective (RTO):** Under 15 minutes for verified archive restoration.

## Creating Verified Backups

```bash
# Production PostgreSQL (reads DATABASE_URL from environment)
python scripts/backup_db.py --output-dir ./backups --keep-last 14

# Local SQLite snapshot
python scripts/backup_db.py --output-dir ./backups --sqlite-path backend/db.sqlite3 --keep-last 7
```

Each backup creates:
1. `pharmatrack_<UTC_TIMESTAMP>.sql.gz` (or `.sqlite3.gz`)
2. `pharmatrack_<UTC_TIMESTAMP>.*.gz.manifest.json` containing the SHA-256 checksum and file metadata.

## Verifying and Restoring Backups

Always verify archive checksums before restoration:

```bash
python scripts/restore_db.py backups/pharmatrack_20261221T120000Z.sql.gz --verify-only
```

Restore PostgreSQL or SQLite:

```bash
# PostgreSQL (uses DATABASE_URL)
python scripts/restore_db.py backups/pharmatrack_20261221T120000Z.sql.gz

# SQLite
python scripts/restore_db.py backups/pharmatrack_20261221T120000Z.sqlite3.gz --target-sqlite backend/db.sqlite3
```
