"""Cross-platform automated CI pipeline runner for PharmaTrack."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"


def _resolve_python() -> str:
    venv_win = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    venv_nix = REPO_ROOT / ".venv" / "bin" / "python"
    if venv_win.is_file():
        return str(venv_win)
    if venv_nix.is_file():
        return str(venv_nix)
    return sys.executable


def _resolve_npm() -> str:
    return shutil.which("npm.cmd") or shutil.which("npm") or "npm"


def run_step(name: str, cmd: list[str], cwd: Path) -> None:
    """Execute a CI step and exit immediately on failure."""
    print(f"\n=== CI STEP: {name} ===")
    result = subprocess.run(cmd, cwd=cwd, check=False)
    if result.returncode != 0:
        raise SystemExit(f"CI step '{name}' failed with exit code {result.returncode}.")


def main() -> int:
    """Run all backend and frontend CI stages."""
    python_exe = _resolve_python()
    npm_exe = _resolve_npm()

    steps: list[tuple[str, list[str], Path]] = [
        ("Backend Ruff Lint", [python_exe, "-m", "ruff", "check", "."], BACKEND_DIR),
        ("Backend Django Check", [python_exe, "manage.py", "check"], BACKEND_DIR),
        ("Backend Pytest", [python_exe, "-m", "pytest"], BACKEND_DIR),
        ("Frontend Prettier Check", [npm_exe, "run", "format:check"], FRONTEND_DIR),
        ("Frontend ESLint", [npm_exe, "run", "lint"], FRONTEND_DIR),
        ("Frontend TypeScript & Vite Build", [npm_exe, "run", "build"], FRONTEND_DIR),
        ("Frontend Vitest", [npm_exe, "run", "test"], FRONTEND_DIR),
    ]

    for name, cmd, cwd in steps:
        run_step(name, cmd, cwd)

    print("\nAll PharmaTrack CI checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
