from mongoengine import Document, Q, QuerySet, StringField
from mongoengine.errors import ValidationError

from config.tenant_context import get_current_tenant


class TenantContextError(RuntimeError):
    """Raised when a tenant-scoped operation is attempted without an active store context."""


class TenantQuerySet(QuerySet):
    """Fail-closed QuerySet that scopes all MongoEngine queries to the active request tenant."""

    def __init__(self, document, collection):
        super().__init__(document, collection)
        tenant_id = get_current_tenant()
        self._tenant_id = str(tenant_id) if tenant_id else None
        if self._tenant_id:
            self._query_obj = Q(store_id=self._tenant_id)

    @property
    def _query(self):
        if not self._tenant_id:
            raise TenantContextError(
                f"Fail-closed: {self._document.__name__} queried without an active store tenant context."
            )
        return super()._query


class TenantScopedDocument(Document):
    """Abstract base document enforcing mandatory store_id isolation on reads and writes."""

    store_id = StringField(required=True)

    meta = {
        "abstract": True,
        "queryset_class": TenantQuerySet,
    }

    def _enforce_tenant_on_write(self):
        tenant_id = get_current_tenant()
        if not tenant_id:
            raise TenantContextError(
                f"Fail-closed: {self.__class__.__name__} mutation attempted without an active store tenant context."
            )
        tenant_id = str(tenant_id)
        if not self.store_id:
            self.store_id = tenant_id
        elif str(self.store_id) != tenant_id:
            raise ValidationError("Cross-tenant write denied.")

    def clean(self):
        super().clean()
        self._enforce_tenant_on_write()

    def save(self, *args, **kwargs):
        self._enforce_tenant_on_write()
        return super().save(*args, **kwargs)
