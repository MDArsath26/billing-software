import contextvars
from contextlib import contextmanager
from typing import Optional

_current_tenant: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_tenant", default=None
)
_correlation_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "correlation_id", default=None
)


def set_current_tenant(tenant_id: Optional[str]) -> None:
    _current_tenant.set(str(tenant_id) if tenant_id else None)


def get_current_tenant() -> Optional[str]:
    return _current_tenant.get()


def clear_current_tenant() -> None:
    _current_tenant.set(None)


def set_correlation_id(cid: Optional[str]) -> None:
    _correlation_id.set(str(cid) if cid else None)


def get_correlation_id() -> Optional[str]:
    return _correlation_id.get()


def clear_correlation_id() -> None:
    _correlation_id.set(None)


@contextmanager
def tenant_scope(tenant_id: str):
    """Explicitly binds a specific store_id for internal admin/service queries and restores prior context."""
    token = _current_tenant.set(str(tenant_id))
    try:
        yield
    finally:
        _current_tenant.reset(token)
