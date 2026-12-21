"""Django management command to wait until the configured database is ready."""

from __future__ import annotations

import time
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from django.db.utils import OperationalError


class Command(BaseCommand):
    """Block until the default database accepts connections."""

    help = "Wait for the database to become available."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--timeout",
            type=int,
            default=30,
            help="Maximum seconds to wait for database connectivity.",
        )
        parser.add_argument(
            "--interval",
            type=float,
            default=1.0,
            help="Polling interval in seconds.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        timeout: int = options["timeout"]
        interval: float = options["interval"]
        deadline = time.monotonic() + timeout

        self.stdout.write("Waiting for database...")
        while True:
            try:
                with connections["default"].cursor() as cursor:
                    cursor.execute("SELECT 1")
                    cursor.fetchone()
                self.stdout.write(self.style.SUCCESS("Database available!"))
                return
            except OperationalError as exc:
                if time.monotonic() >= deadline:
                    raise CommandError(f"Database unavailable after {timeout}s: {exc}") from exc
                time.sleep(interval)
