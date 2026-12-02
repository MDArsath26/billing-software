import os
from django.core.management.base import BaseCommand, CommandError

from accounts.services.admin_bootstrap import (
    BootstrapAuthError,
    BootstrapDisabledError,
    BootstrapValidationError,
    bootstrap_initial_superadmin,
    get_configured_bootstrap_secret,
    is_bootstrap_completed,
)


class Command(BaseCommand):
    help = "One-time idempotent creation of the initial Super Admin from environment variables."

    def handle(self, *args, **options):
        if is_bootstrap_completed():
            self.stdout.write("Super Admin bootstrap already completed; skipping.")
            return

        secret = get_configured_bootstrap_secret()
        if not secret:
            self.stdout.write(
                "SUPERADMIN_BOOTSTRAP_SECRET not configured (or < 32 chars); skipping automatic bootstrap."
            )
            return

        try:
            user_info = bootstrap_initial_superadmin(
                provided_secret=os.getenv("SUPERADMIN_BOOTSTRAP_SECRET"),
                method="MANAGEMENT_COMMAND",
            )
        except BootstrapDisabledError:
            self.stdout.write("Super Admin bootstrap already completed; skipping.")
            return
        except (BootstrapAuthError, BootstrapValidationError) as exc:
            raise CommandError(f"Super Admin bootstrap failed validation: {exc}") from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Initial Super Admin account created for username='{user_info['username']}'."
            )
        )
