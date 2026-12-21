"""Database configuration helper supporting PostgreSQL and local SQLite fallback."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def _parse_database_url(database_url: str) -> dict[str, Any]:
    parsed = urlparse(database_url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ValueError(f"Unsupported DATABASE_URL scheme: {parsed.scheme}")

    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parsed.path.lstrip("/"),
        "USER": parsed.username or "",
        "PASSWORD": parsed.password or "",
        "HOST": parsed.hostname or "localhost",
        "PORT": str(parsed.port or 5432),
        "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
        "ATOMIC_REQUESTS": True,
        "OPTIONS": {
            "connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
        },
    }


def get_database_config(base_dir: Path) -> dict[str, Any]:
    """Build Django DATABASES['default'] configuration from environment variables."""
    use_sqlite = os.environ.get("USE_SQLITE", "").lower() in {"1", "true", "yes"}
    database_url = os.environ.get("DATABASE_URL", "").strip()
    postgres_db = os.environ.get("POSTGRES_DB", "").strip()

    if not use_sqlite and database_url:
        return _parse_database_url(database_url)

    if not use_sqlite and postgres_db:
        options: dict[str, Any] = {
            "connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
        }
        sslmode = os.environ.get("POSTGRES_SSLMODE", "").strip()
        if sslmode:
            options["sslmode"] = sslmode

        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": postgres_db,
            "USER": os.environ.get("POSTGRES_USER", "pharmatrack"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
            "ATOMIC_REQUESTS": True,
            "OPTIONS": options,
        }

    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": base_dir / "db.sqlite3",
        "ATOMIC_REQUESTS": True,
    }
