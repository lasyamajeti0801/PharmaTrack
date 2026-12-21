"""Seed canonical PharmaTrack roles and RBAC permissions."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.accounts.rbac import seed_roles_and_permissions


class Command(BaseCommand):
    """Populate the database with canonical roles and permissions."""

    help = "Seed PharmaTrack RBAC roles and permissions."

    def handle(self, *args: Any, **options: Any) -> None:
        counts = seed_roles_and_permissions()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {counts['roles']} roles and {counts['permissions']} permissions."
            )
        )
