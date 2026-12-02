import contextvars
from contextlib import contextmanager
from typing import Optional

_current_tenant: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_tenant", default=None
)


def set_current_tenant(tenant_id: Optional[str]) -> None:
    _current_tenant.set(str(tenant_id) if tenant_id else None)


def get_current_tenant() -> Optional[str]:
    return _current_tenant.get()


def clear_current_tenant() -> None:
    _current_tenant.set(None)


@contextmanager
def tenant_scope(tenant_id: str):
    """Explicitly binds a specific store_id for internal admin/service queries and restores prior context."""
    token = _current_tenant.set(str(tenant_id))
    try:
        yield
    finally:
        _current_tenant.reset(token)
