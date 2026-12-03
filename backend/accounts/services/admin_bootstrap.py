import hmac
import os
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

from accounts.models import SuperAdminBootstrapState
from config.audit_logger import record_platform_audit

User = get_user_model()

BOOTSTRAP_SECRET_ENV = "SUPERADMIN_BOOTSTRAP_SECRET"
MIN_BOOTSTRAP_SECRET_LENGTH = 32
DISALLOWED_BOOTSTRAP_SECRETS = {
    "change-this",
    "change-this-to-a-secure-random-string",
    "changeme",
    "secret",
    "unsafe-local-secret",
    "put-strong-secret-here",
    "django-insecure-change-this",
}


class BootstrapError(Exception):
    """Base error for Super Admin bootstrap failures."""


class BootstrapDisabledError(BootstrapError):
    """Raised when bootstrap is disabled or already completed."""


class BootstrapAuthError(BootstrapError):
    """Raised when the bootstrap secret is missing or invalid."""


class BootstrapValidationError(BootstrapError):
    """Raised when supplied Super Admin credentials fail validation."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__(str(errors))


def is_bootstrap_completed() -> bool:
    """Return True if a Super Admin already exists or one-time bootstrap has completed."""
    return (
        SuperAdminBootstrapState.objects.filter(completed=True).exists()
        or User.objects.filter(is_superuser=True).exists()
    )


def get_configured_bootstrap_secret() -> str:
    secret = (os.getenv(BOOTSTRAP_SECRET_ENV) or "").strip()
    if len(secret) < MIN_BOOTSTRAP_SECRET_LENGTH:
        return ""
    if secret.lower() in DISALLOWED_BOOTSTRAP_SECRETS:
        return ""
    return secret


def validate_bootstrap_secret(provided_secret: Optional[str]) -> None:
    expected = get_configured_bootstrap_secret()
    if not expected:
        raise BootstrapDisabledError("Super Admin bootstrap is not enabled.")
    provided = (provided_secret or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise BootstrapAuthError("Invalid or missing bootstrap secret.")


def bootstrap_initial_superadmin(
    *,
    provided_secret: Optional[str],
    username: Optional[str] = None,
    email: Optional[str] = None,
    password: Optional[str] = None,
    method: str = "API",
    request=None,
) -> dict:
    """Atomically create the initial Super Admin once and permanently lock bootstrap."""
    if is_bootstrap_completed():
        raise BootstrapDisabledError("Super Admin bootstrap is disabled.")

    validate_bootstrap_secret(provided_secret)

    env_username = (os.getenv("SUPERADMIN_USERNAME") or "").strip()
    env_email = (os.getenv("SUPERADMIN_EMAIL") or "").strip().lower()
    env_password = (os.getenv("SUPERADMIN_PASSWORD") or "").strip()

    resolved_username = (
        username.strip() if isinstance(username, str) and username.strip() else env_username
    )
    resolved_email = (
        email.strip().lower() if isinstance(email, str) and email.strip() else env_email
    )
    resolved_password = (
        password if isinstance(password, str) and password.strip() else env_password
    )

    errors = {}
    if not resolved_username:
        errors["username"] = ["Username is required."]
    elif len(resolved_username) > 150:
        errors["username"] = ["Username must be 150 characters or fewer."]

    if not resolved_email:
        errors["email"] = ["Email is required."]
    else:
        try:
            validate_email(resolved_email)
        except DjangoValidationError:
            errors["email"] = ["Enter a valid email address."]

    if not resolved_password:
        errors["password"] = ["Password is required."]
    else:
        candidate_user = User(username=resolved_username or "superadmin", email=resolved_email)
        try:
            validate_password(resolved_password, user=candidate_user)
        except DjangoValidationError as exc:
            errors["password"] = list(exc.messages)

    if errors:
        raise BootstrapValidationError(errors)

    try:
        with transaction.atomic():
            if (
                SuperAdminBootstrapState.objects.select_for_update().filter(completed=True).exists()
                or User.objects.filter(is_superuser=True).exists()
            ):
                raise BootstrapDisabledError("Super Admin bootstrap is disabled.")

            if User.objects.filter(username__iexact=resolved_username).exists():
                raise BootstrapValidationError({"username": ["A user with this username already exists."]})
            if User.objects.filter(email__iexact=resolved_email).exists():
                raise BootstrapValidationError({"email": ["A user with this email already exists."]})

            user = User.objects.create_superuser(
                username=resolved_username,
                email=resolved_email,
                password=resolved_password,
            )

            SuperAdminBootstrapState.objects.create(
                singleton_key="superadmin_bootstrap",
                completed=True,
                bootstrapped_user_id=user.id,
                bootstrapped_username=user.username,
                method=method,
            )
    except IntegrityError as exc:
        raise BootstrapDisabledError("Super Admin bootstrap is disabled.") from exc

    if getattr(settings, "MONGO_URI", None):
        record_platform_audit(
            action="SUPER_ADMIN_BOOTSTRAPPED",
            entity_type="AdminBootstrap",
            entity_id=str(user.id),
            after={"username": user.username, "email": user.email, "method": method},
            actor=user,
            request=request,
        )

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "is_superuser": user.is_superuser,
        "is_staff": user.is_staff,
        "is_platform_admin": True,
        "role": "SUPER_ADMIN",
    }
