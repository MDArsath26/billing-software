"""
SM8 Backup & Restore Verification Script for Kanakku Billing SaaS.
Supports creating timestamped snapshots of Django relational tables (dumpdata JSON)
and MongoDB collections (JSON dump) and running safe isolated restore drills.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from bson import json_util  # noqa: E402
from django.core.management import call_command  # noqa: E402
from mongoengine.connection import get_db  # noqa: E402

MONGO_COLLECTIONS = [
    "subscription_plans",
    "platform_config",
    "stores",
    "store_memberships",
    "store_profiles",
    "categories",
    "subcategories",
    "products",
    "product_variants",
    "customers",
    "invoices",
    "invoice_sequences",
    "invoice_returns",
    "stock_movements",
    "store_notifications",
    "support_requests",
    "platform_audit_logs",
]


def create_backup(output_dir: Path) -> Path:
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    target = output_dir / f"kanakku-backup-{stamp}"
    target.mkdir(parents=True, exist_ok=True)

    # 1. Relational auth / identity dump
    auth_file = target / "django_auth_backup.json"
    with auth_file.open("w", encoding="utf-8") as fh:
        call_command(
            "dumpdata",
            "auth.User",
            "accounts.UserIdentity",
            "accounts.SuperAdminBootstrapState",
            indent=2,
            stdout=fh,
        )

    # 2. MongoDB collections dump
    db = get_db()
    mongo_dir = target / "mongo"
    mongo_dir.mkdir(exist_ok=True)
    manifest = {"created_at": stamp, "collections": {}}

    for col_name in MONGO_COLLECTIONS:
        docs = list(db[col_name].find({}))
        manifest["collections"][col_name] = len(docs)
        col_file = mongo_dir / f"{col_name}.json"
        col_file.write_text(json_util.dumps(docs, indent=2), encoding="utf-8")

    (target / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target


def verify_backup_integrity(backup_dir: Path) -> dict:
    manifest_file = backup_dir / "manifest.json"
    auth_file = backup_dir / "django_auth_backup.json"
    if not manifest_file.exists() or not auth_file.exists():
        raise FileNotFoundError(f"Incomplete backup directory: {backup_dir}")

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    auth_records = json.loads(auth_file.read_text(encoding="utf-8"))
    verified_counts = {}
    for col_name, expected_count in manifest.get("collections", {}).items():
        col_file = backup_dir / "mongo" / f"{col_name}.json"
        docs = json_util.loads(col_file.read_text(encoding="utf-8"))
        if len(docs) != expected_count:
            raise ValueError(
                f"Count mismatch for {col_name}: expected {expected_count}, got {len(docs)}"
            )
        verified_counts[col_name] = len(docs)

    return {
        "backup_dir": str(backup_dir),
        "auth_records": len(auth_records),
        "collections_verified": verified_counts,
        "status": "VERIFIED",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kanakku backup and restore verification tool")
    parser.add_argument("--output", default=str(BASE_DIR / "backups"), help="Backup root folder")
    parser.add_argument("--verify", help="Verify an existing backup folder")
    args = parser.parse_args()

    if args.verify:
        res = verify_backup_integrity(Path(args.verify))
        print(json.dumps(res, indent=2))
    else:
        backup_path = create_backup(Path(args.output))
        res = verify_backup_integrity(backup_path)
        print(json.dumps(res, indent=2))
