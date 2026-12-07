import json

from django.core.management.base import BaseCommand, CommandError

from accounts.services.notifications import check_smtp_connection, send_email_challenge


class Command(BaseCommand):
    help = "Validate SMTP email environment configuration and optionally verify connectivity or send a test message."

    def add_arguments(self, parser):
        parser.add_argument(
            "--connect",
            action="store_true",
            help="Attempt to open an authenticated SMTP connection against configured host/port.",
        )
        parser.add_argument(
            "--send-test",
            dest="send_test",
            help="Send a single non-sensitive configuration test email to this address.",
        )

    def handle(self, *args, **options):
        report = check_smtp_connection(verify_connection=bool(options.get("connect")))
        self.stdout.write(json.dumps(report, indent=2))

        if not report["configured"]:
            raise CommandError(
                "Email delivery is not configured (set EMAIL_PROVIDER=resend with RESEND_API_KEY and DEFAULT_FROM_EMAIL, or SMTP credentials)."
            )

        if options.get("connect") and report.get("reachable") is False:
            raise CommandError(
                f"Email connectivity check failed ({report.get('error_type')}, code={report.get('smtp_code')})."
            )

        target = (options.get("send_test") or "").strip()
        if target:
            res = send_email_challenge(
                recipient=target,
                subject="Kanakku SMTP Configuration Verification",
                body="This automated message confirms SMTP email delivery is configured cleanly.",
            )
            if not res.delivered:
                raise CommandError(f"Test email failed via {res.provider}: {res.detail}")
            self.stdout.write(self.style.SUCCESS(f"Test email delivered cleanly via {res.provider}."))
