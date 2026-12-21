"""Tests for environment configuration and secret validation utilities."""

from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.env import (
    get_bool_env,
    get_int_env,
    get_list_env,
    load_project_env,
    require_env,
    validate_production_secret,
)


def test_typed_env_parsers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify bool, int, and list environment parsers."""
    monkeypatch.setenv("PT_BOOL_TRUE", "true")
    monkeypatch.setenv("PT_BOOL_FALSE", "0")
    monkeypatch.setenv("PT_INT", "42")
    monkeypatch.setenv("PT_LIST", "a.com, b.com , c.com")

    assert get_bool_env("PT_BOOL_TRUE") is True
    assert get_bool_env("PT_BOOL_FALSE", default=True) is False
    assert get_int_env("PT_INT", default=10) == 42
    assert get_list_env("PT_LIST") == ["a.com", "b.com", "c.com"]


def test_invalid_int_env_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify invalid integer raises ImproperlyConfigured."""
    monkeypatch.setenv("PT_BAD_INT", "abc")
    with pytest.raises(ImproperlyConfigured):
        get_int_env("PT_BAD_INT", default=10)


def test_require_env_missing_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify missing required env raises ImproperlyConfigured."""
    monkeypatch.delenv("PT_REQUIRED_MISSING", raising=False)
    with pytest.raises(ImproperlyConfigured):
        require_env("PT_REQUIRED_MISSING")


def test_validate_production_secret_rejects_weak_and_placeholder() -> None:
    """Verify weak or placeholder secrets fail validation."""
    with pytest.raises(ImproperlyConfigured):
        validate_production_secret("short-key")
    with pytest.raises(ImproperlyConfigured):
        validate_production_secret("dev-insecure-placeholder-key-over-32-characters")

    valid_key = "xK9#mP2qL8vR4tZ7wN1bC6yF3jH5sD0gA9eU2iO4pQ"
    assert validate_production_secret(valid_key) == valid_key


def test_load_project_env_reads_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify .env loader populates unset variables without overriding existing env."""
    project_root = tmp_path / "repo"
    backend_dir = project_root / "backend"
    backend_dir.mkdir(parents=True)
    (project_root / ".env").write_text(
        "PT_FROM_FILE=loaded\nPT_PRESET=from_file\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("PT_FROM_FILE", raising=False)
    monkeypatch.setenv("PT_PRESET", "existing")

    load_project_env(backend_dir)

    assert get_list_env("PT_FROM_FILE") == ["loaded"]
    assert get_list_env("PT_PRESET") == ["existing"]
