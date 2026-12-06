from datetime import datetime
from mongoengine import DateTimeField, DictField, Document, StringField


class PlatformAuditLog(Document):
    """Append-only audit log capturing all Super Admin platform operations."""

    store_id = StringField(null=True, default=None)
    actor_id = StringField(required=True)
    actor_email = StringField(default="")
    actor_role = StringField(default="SUPER_ADMIN")
    action = StringField(required=True, max_length=100)
    entity_type = StringField(required=True, max_length=100)
    entity_id = StringField(default="")
    reason = StringField(default="", max_length=500)
    before_state = DictField(default=dict)
    after_state = DictField(default=dict)
    ip_address = StringField(default="")
    correlation_id = StringField(default="")
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "platform_audit_logs",
        "indexes": ["action", "actor_id", "actor_email", "store_id", "correlation_id", "-created_at"],
        "ordering": ["-created_at"],
    }
