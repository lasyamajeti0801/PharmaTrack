"""Tests for PostgreSQL database configuration and wait_for_db command."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.utils import OperationalError

from config.database import get_database_config


def test_postgres_config_from_env_vars(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify PostgreSQL backend config is built from POSTGRES_* variables."""
    monkeypatch.delenv("USE_SQLITE", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_DB", "pharmatrack_prod")
    monkeypatch.setenv("POSTGRES_USER", "pharma_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret_pw")
    monkeypatch.setenv("POSTGRES_HOST", "db.internal")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_SSLMODE", "require")

    cfg = get_database_config(tmp_path)

    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["NAME"] == "pharmatrack_prod"
    assert cfg["USER"] == "pharma_user"
    assert cfg["PASSWORD"] == "secret_pw"
    assert cfg["HOST"] == "db.internal"
    assert cfg["PORT"] == "5433"
    assert cfg["ATOMIC_REQUESTS"] is True
    assert cfg["OPTIONS"]["sslmode"] == "require"


def test_postgres_config_from_database_url(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify PostgreSQL backend config parses DATABASE_URL."""
    monkeypatch.delenv("USE_SQLITE", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://pharma:pass123@postgres.local:5432/pharmatrack_db",
    )

    cfg = get_database_config(tmp_path)

    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["NAME"] == "pharmatrack_db"
    assert cfg["USER"] == "pharma"
    assert cfg["HOST"] == "postgres.local"
    assert cfg["PORT"] == "5432"


def test_sqlite_fallback_when_requested(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify SQLite fallback when USE_SQLITE=true even if POSTGRES_DB is set."""
    monkeypatch.setenv("USE_SQLITE", "true")
    monkeypatch.setenv("POSTGRES_DB", "pharmatrack")

    cfg = get_database_config(tmp_path)

    assert cfg["ENGINE"] == "django.db.backends.sqlite3"
    assert cfg["NAME"] == tmp_path / "db.sqlite3"


def test_wait_for_db_succeeds_after_retry() -> None:
    """Verify wait_for_db retries OperationalError and succeeds when DB responds."""
    cursor_mock = MagicMock()
    cursor_ctx = MagicMock()
    cursor_ctx.__enter__.return_value = cursor_mock
    conn_mock = MagicMock()
    conn_mock.cursor.side_effect = [OperationalError("starting"), cursor_ctx]

    with patch("apps.core.management.commands.wait_for_db.connections", {"default": conn_mock}):
        call_command("wait_for_db", "--timeout=5", "--interval=0.01")

    assert conn_mock.cursor.call_count == 2


def test_wait_for_db_raises_on_timeout() -> None:
    """Verify wait_for_db raises CommandError when database never responds."""
    conn_mock = MagicMock()
    conn_mock.cursor.side_effect = OperationalError("refused")

    with (
        patch("apps.core.management.commands.wait_for_db.connections", {"default": conn_mock}),
        pytest.raises(CommandError, match="Database unavailable"),
    ):
        call_command("wait_for_db", "--timeout=0", "--interval=0.01")
