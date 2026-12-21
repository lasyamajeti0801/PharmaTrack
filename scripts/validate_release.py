"""Final release readiness validation script for PharmaTrack."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"


def check_required_files() -> list[str]:
    required = [
        "README.md",
        "CHANGELOG.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "LICENSE",
        ".env.example",
        "docker-compose.yml",
        "deployment/docker-compose.prod.yml",
        "deployment/gunicorn.conf.py",
        "deployment/ci/github-actions-ci.yml",
        "docs/API_MANUAL.md",
        "docs/USER_MANUAL.md",
        "docs/AI_METHODOLOGY.md",
        "docs/BACKUP_RECOVERY.md",
        "docs/PROGRESS_TRACKER.md",
    ]
    return [rel for rel in required if not (ROOT / rel).exists()]


def check_no_committed_secrets() -> list[str]:
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = proc.stdout.splitlines()
    forbidden = []
    for path in tracked:
        name = Path(path).name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            forbidden.append(path)
        if name.endswith((".pem", ".key")):
            forbidden.append(path)
    return forbidden


def check_no_pending_migrations(python_exe: str) -> None:
    env = os.environ.copy()
    env.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
    subprocess.run(
        [python_exe, "manage.py", "makemigrations", "--check", "--dry-run"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
    )


def main() -> int:
    missing = check_required_files()
    if missing:
        print(f"Missing required release files: {missing}", file=sys.stderr)
        return 1

    forbidden = check_no_committed_secrets()
    if forbidden:
        print(f"Forbidden secret files committed to git: {forbidden}", file=sys.stderr)
        return 1

    check_no_pending_migrations(sys.executable)
    print("PharmaTrack release validation passed: files, secret hygiene, and migrations verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
