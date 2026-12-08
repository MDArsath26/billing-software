from mongoengine import BooleanField, StringField, DateTimeField
from datetime import datetime
from config.tenant_models import TenantScopedDocument

class Customer(TenantScopedDocument):
    name = StringField(required=True)
    phone = StringField(required=True)
    email = StringField(default="")
    address = StringField(default="")
    is_active = BooleanField(default=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        'collection': 'customers',
        'indexes': [
            {'fields': ['store_id', 'phone'], 'unique': True},
            ('store_id', 'is_active'),
            ('store_id', 'name'),
            '-created_at',
        ],
        'ordering': ['-created_at']
    }
