from django.core.management.commands.createcachetable import Command as CreateCacheTableCommand
from django.db import migrations


def create_shared_cache_table(apps, schema_editor):
    db_alias = schema_editor.connection.alias
    cmd = CreateCacheTableCommand(stdout=None, stderr=None)
    cmd.verbosity = 0
    cmd.create_table(db_alias, "django_shared_cache", False)


def drop_shared_cache_table(apps, schema_editor):
    quoted = schema_editor.connection.ops.quote_name("django_shared_cache")
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"DROP TABLE IF EXISTS {quoted};")


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_backfill_user_identities"),
    ]

    operations = [
        migrations.RunPython(create_shared_cache_table, drop_shared_cache_table),
    ]
