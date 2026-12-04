from collections import Counter

from django.conf import settings
from django.db import migrations


def backfill_user_identities(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    UserIdentity = apps.get_model("accounts", "UserIdentity")

    db_alias = schema_editor.connection.alias
    users = list(User.objects.using(db_alias).order_by("id"))

    email_counts = Counter()
    for user in users:
        norm_email = (user.email or "").strip().lower()
        if norm_email:
            email_counts[norm_email] += 1

    taken_emails = set(
        UserIdentity.objects.using(db_alias)
        .exclude(email__isnull=True)
        .values_list("email", flat=True)
    )

    to_create = []
    for user in users:
        if UserIdentity.objects.using(db_alias).filter(user_id=user.id).exists():
            continue

        norm_email = (user.email or "").strip().lower() or None
        if norm_email and email_counts[norm_email] == 1 and norm_email not in taken_emails:
            assigned_email = norm_email
            taken_emails.add(norm_email)
        else:
            assigned_email = None

        to_create.append(
            UserIdentity(
                user_id=user.id,
                email=assigned_email,
                email_verified=False,
                phone=None,
                phone_verified=False,
                google_sub=None,
                initial_trial_consumed=False,
            )
        )

    if to_create:
        UserIdentity.objects.using(db_alias).bulk_create(to_create)


def reverse_backfill_user_identities(apps, schema_editor):
    UserIdentity = apps.get_model("accounts", "UserIdentity")
    db_alias = schema_editor.connection.alias
    UserIdentity.objects.using(db_alias).all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_authchallengetoken_useridentity"),
    ]

    operations = [
        migrations.RunPython(backfill_user_identities, migrations.RunPython.noop),
    ]
