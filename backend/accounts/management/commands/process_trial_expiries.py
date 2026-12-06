from django.core.management.base import BaseCommand

from accounts.services.onboarding import process_trial_expiries


class Command(BaseCommand):
    help = "Process expiring and expired 14-day Premium trials automatically without charging."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report counts without mutating stores")

    def handle(self, *args, **options):
        summary = process_trial_expiries(dry_run=bool(options["dry_run"]))
        self.stdout.write(
            self.style.SUCCESS(
                f"Trial lifecycle processed: warned={summary['warned']}, expired={summary['expired']}, dry_run={summary['dry_run']}"
            )
        )
