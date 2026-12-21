"""Validation tests for Docker and Docker Compose infrastructure files."""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_docker_compose_defines_required_services() -> None:
    """Verify docker-compose.yml defines all stack services and healthchecks."""
    compose_path = REPO_ROOT / "docker-compose.yml"
    assert compose_path.is_file()

    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = data["services"]

    expected = {"postgres", "redis", "backend", "celery_worker", "celery_beat", "frontend"}
    assert expected.issubset(services.keys())

    for healthy_svc in ("postgres", "redis", "backend"):
        assert "healthcheck" in services[healthy_svc]

    assert "postgres_data" in data["volumes"]
    assert "redis_data" in data["volumes"]


def test_dockerfiles_exist_and_backend_uses_non_root_user() -> None:
    """Verify backend and frontend Dockerfiles follow container hardening basics."""
    backend_dockerfile = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    frontend_dockerfile = (REPO_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    nginx_conf = (REPO_ROOT / "deployment" / "nginx" / "frontend.conf").read_text(encoding="utf-8")

    assert "USER appuser" in backend_dockerfile
    assert "FROM nginx:" in frontend_dockerfile
    assert "location /api/" in nginx_conf
    assert "try_files $uri $uri/ /index.html;" in nginx_conf
