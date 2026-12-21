"""Tests for Task 100 production deployment assets and final release validation."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured
from scripts.validate_release import check_no_committed_secrets, check_required_files

from config.env import validate_production_secret

ROOT = Path(__file__).resolve().parent.parent.parent


def test_release_files_and_secret_hygiene_pass():
    assert check_required_files() == []
    assert check_no_committed_secrets() == []


def test_production_compose_and_gunicorn_config_present():
    prod_compose = (ROOT / "deployment" / "docker-compose.prod.yml").read_text(encoding="utf-8")
    assert "config.settings.production" in prod_compose
    assert "healthcheck:" in prod_compose
    gunicorn = (ROOT / "deployment" / "gunicorn.conf.py").read_text(encoding="utf-8")
    assert "workers" in gunicorn
    assert "timeout" in gunicorn


def test_production_secret_guard_rejects_weak_key():
    with pytest.raises(ImproperlyConfigured):
        validate_production_secret("django-insecure-placeholder")
    valid = validate_production_secret("X" * 64)
    assert len(valid) == 64


def test_no_pending_django_migrations():
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
    proc = subprocess.run(
        [sys.executable, "manage.py", "makemigrations", "--check", "--dry-run"],
        cwd=ROOT / "backend",
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
