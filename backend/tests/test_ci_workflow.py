"""Validation tests for CI workflow template and automated CI runner."""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_ci_workflow_template_contains_backend_and_frontend_jobs() -> None:
    """Verify CI workflow defines backend (Postgres + Redis) and frontend checks."""
    ci_path = REPO_ROOT / "deployment" / "ci" / "github-actions-ci.yml"
    assert ci_path.is_file()

    workflow = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
    jobs = workflow["jobs"]

    assert "backend-ci" in jobs
    assert "frontend-ci" in jobs
    assert "postgres" in jobs["backend-ci"]["services"]
    assert "redis" in jobs["backend-ci"]["services"]

    backend_runs = " ".join(
        step.get("run", "") for step in jobs["backend-ci"]["steps"] if "run" in step
    )
    assert "ruff check" in backend_runs
    assert "pytest" in backend_runs

    frontend_runs = " ".join(
        step.get("run", "") for step in jobs["frontend-ci"]["steps"] if "run" in step
    )
    assert "npm run lint" in frontend_runs
    assert "npm run build" in frontend_runs
    assert "npm test" in frontend_runs


def test_ci_runner_scripts_exist() -> None:
    """Verify cross-platform CI scripts exist and reference core stages."""
    run_ci = (REPO_ROOT / "scripts" / "run_ci.py").read_text(encoding="utf-8")
    ci_sh = (REPO_ROOT / "scripts" / "ci.sh").read_text(encoding="utf-8")

    assert "pytest" in run_ci
    assert "format:check" in run_ci
    assert "ruff check" in ci_sh
    assert "npm test" in ci_sh
