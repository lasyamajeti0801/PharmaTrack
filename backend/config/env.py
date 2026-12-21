"""Environment configuration and secret validation utilities."""

from __future__ import annotations

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

INSECURE_SECRET_MARKERS = (
    "dev-insecure",
    "replace-with",
    "changeme",
    "secret-key",
)


def load_project_env(base_dir: Path) -> None:
    """Load environment variables from `.env` at repository or backend root if present."""
    candidates = [base_dir.parent / ".env", base_dir / ".env"]
    for env_path in candidates:
        if env_path.is_file():
            load_dotenv(env_path, override=False)


def get_env(name: str, default: str | None = None) -> str:
    """Return string environment variable or default."""
    value = os.environ.get(name)
    if value is None:
        return "" if default is None else default
    return value


def get_bool_env(name: str, default: bool = False) -> bool:
    """Parse boolean environment variable."""
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def get_int_env(name: str, default: int) -> int:
    """Parse integer environment variable with clear error on invalid input."""
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ImproperlyConfigured(f"Environment variable {name} must be an integer.") from exc


def get_list_env(name: str, default: list[str] | None = None) -> list[str]:
    """Parse comma-separated list environment variable."""
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return list(default or [])
    return [item.strip() for item in raw.split(",") if item.strip()]


def require_env(name: str) -> str:
    """Require a non-empty environment variable."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Required environment variable '{name}' is missing or empty.")
    return value


def validate_production_secret(secret_key: str) -> str:
    """Ensure production secret key meets length and entropy baseline checks."""
    normalized = secret_key.strip()
    if len(normalized) < 32:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be at least 32 characters in production."
        )
    lowered = normalized.lower()
    if any(marker in lowered for marker in INSECURE_SECRET_MARKERS):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY uses an insecure placeholder value in production."
        )
    return normalized
