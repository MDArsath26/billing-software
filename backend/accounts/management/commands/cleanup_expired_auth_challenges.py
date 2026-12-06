from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import AuthChallengeToken


class Command(BaseCommand):
    help = "Batch-delete expired or consumed AuthChallengeToken rows older than N days."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7, help="Retention days (default: 7)")
        parser.add_argument("--dry-run", action="store_true", help="Print count without deleting")

    def handle(self, *args, **options):
        days = max(0, int(options["days"]))
        cutoff = timezone.now() - timedelta(days=days)
        qs = AuthChallengeToken.objects.filter(expires_at__lt=cutoff) | AuthChallengeToken.objects.filter(
            consumed_at__isnull=False, consumed_at__lt=cutoff
        )
        count = qs.count()
        if options["dry_run"]:
            self.stdout.write(self.style.WARNING(f"[DRY RUN] Would delete {count} expired/consumed auth challenges."))
            return
        deleted, _ = qs.delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} expired/consumed auth challenge row(s)."))
