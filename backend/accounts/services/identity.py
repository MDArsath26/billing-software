import logging
import secrets
from typing import Optional

from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from mongoengine.connection import ConnectionFailure
from mongoengine.errors import OperationError
from pymongo.errors import PyMongoError
from rest_framework import exceptions
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import StoreMembership, UserIdentity
from accounts.validators import looks_like_phone, normalize_email, normalize_phone
from tenants.models import Store

User = get_user_model()
logger = logging.getLogger(__name__)


class StoreMembershipUnavailableError(Exception):
    """Raised when store memberships cannot be resolved because MongoDB is unavailable."""


def generate_unique_username() -> str:
    """Generate a collision-safe non-PII internal username (usr_<hex>)."""
    for _ in range(10):
        candidate = f"usr_{secrets.token_hex(6)}"
        if not User.objects.filter(username=candidate).exists():
            return candidate
    return f"usr_{secrets.token_hex(10)}"


def create_user_with_unique_username(
    *,
    email: str = "",
    password: Optional[str] = None,
    first_name: str = "",
    last_name: str = "",
    usable_password: bool = True,
):
    """Create a Django User using savepoint IntegrityError retry on internal username collisions."""
    last_exc = None
    for _ in range(5):
        candidate = generate_unique_username()
        try:
            with transaction.atomic():
                if usable_password and password:
                    user = User.objects.create_user(
                        username=candidate,
                        email=email,
                        password=password,
                        first_name=first_name,
                        last_name=last_name,
                    )
                else:
                    user = User.objects.create_user(
                        username=candidate,
                        email=email,
                        password=None,
                        first_name=first_name,
                        last_name=last_name,
                    )
                    user.set_unusable_password()
                    user.save(update_fields=["password"])
                return user
        except IntegrityError as exc:
            last_exc = exc
            continue
    raise last_exc or RuntimeError("Failed to generate unique internal username.")


def serialize_identity_status(user, identity: UserIdentity) -> dict:
    return {
        "email": identity.email if identity.email is not None else (user.email or None),
        "email_verified": bool(identity.email_verified),
        "phone": identity.phone,
        "phone_verified": bool(identity.phone_verified),
        "google_linked": bool(identity.google_sub),
        "allow_unverified_email_login": bool(getattr(identity, "allow_unverified_email_login", False)),
        "registration_policy": getattr(identity, "registration_policy", "LEGACY"),
        "has_usable_password": bool(user.has_usable_password()),
    }


def build_auth_session_payload(
    user,
    identity: Optional[UserIdentity] = None,
    requested_store_id: Optional[str] = None,
) -> dict:
    """Emit identical JWT pair and user session payload across login, verify, Google auth, and shop setup."""
    if identity is None:
        identity = getattr(user, "identity", None) or get_or_create_user_identity(user)

    membership_info = resolve_store_memberships(user, requested_store_id=requested_store_id)
    refresh = RefreshToken.for_user(user)
    refresh["username"] = user.username
    refresh["email"] = identity.email or user.email or ""
    refresh["is_superuser"] = bool(user.is_superuser)
    refresh["active_store_id"] = membership_info["active_store_id"]
    refresh["role"] = membership_info["role"]
    refresh["stores"] = membership_info["stores"]

    access = refresh.access_token
    access["username"] = user.username
    access["email"] = identity.email or user.email or ""
    access["is_superuser"] = bool(user.is_superuser)
    access["active_store_id"] = membership_info["active_store_id"]
    access["role"] = membership_info["role"]
    access["stores"] = membership_info["stores"]

    return {
        "refresh": str(refresh),
        "access": str(access),
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": f"{user.first_name} {user.last_name}".strip() or user.username,
            "email": identity.email if identity.email is not None else (user.email or None),
            "email_verified": bool(identity.email_verified),
            "phone": identity.phone,
            "phone_verified": bool(identity.phone_verified),
            "google_linked": bool(identity.google_sub),
            "active_store_id": membership_info["active_store_id"],
            "role": membership_info["role"],
            "stores": membership_info["stores"],
            "has_store": membership_info["has_store"],
            "requires_shop_setup": membership_info["requires_shop_setup"],
        },
    }


def get_or_create_user_identity(user) -> UserIdentity:
    """Safely fetch or create a UserIdentity without colliding on duplicate legacy emails."""
    existing = UserIdentity.objects.filter(user=user).first()
    if existing:
        return existing

    norm_email = normalize_email(getattr(user, "email", None))
    assigned_email = None
    if norm_email:
        dup_users = User.objects.filter(email__iexact=norm_email).count()
        already_taken = UserIdentity.objects.filter(email=norm_email).exists()
        if dup_users <= 1 and not already_taken:
            assigned_email = norm_email

    return UserIdentity.objects.create(
        user=user,
        email=assigned_email,
        email_verified=False,
    )


def resolve_store_memberships(user, requested_store_id: Optional[str] = None) -> dict:
    """Resolve active StoreMembership/Store metadata without inventing tenants for zero-store users."""
    try:
        memberships = list(StoreMembership.objects(user_id=str(user.id), is_active=True))
        stores_meta = []
        active_store_id = None
        active_role = None

        for m in memberships:
            store = Store.objects(id=m.store_id, is_deleted=False).first()
            if not store:
                continue
            entry = {
                "store_id": str(store.id),
                "store_name": store.name,
                "slug": store.slug,
                "role": m.role,
                "status": store.status,
            }
            stores_meta.append(entry)
    except (PyMongoError, OperationError, ConnectionFailure) as exc:
        logger.error(
            "MongoDB unavailable while resolving store memberships (user_id=%s, error=%s).",
            getattr(user, "id", None),
            type(exc).__name__,
        )
        raise StoreMembershipUnavailableError(
            "Store workspace service is temporarily unavailable."
        ) from exc

    if stores_meta:
        if requested_store_id:
            for entry in stores_meta:
                if entry["store_id"] == str(requested_store_id):
                    active_store_id = entry["store_id"]
                    active_role = entry["role"]
                    break
        if active_store_id is None:
            active_store_id = stores_meta[0]["store_id"]
            active_role = stores_meta[0]["role"]

    return {
        "has_store": len(stores_meta) > 0,
        "stores": stores_meta,
        "active_store_id": active_store_id,
        "role": active_role,
        "requires_shop_setup": len(stores_meta) == 0,
    }


def resolve_login_user(
    identifier: str,
    password: str,
    *,
    lookup_hint: str = "auto",
    request=None,
):
    """Resolve and authenticate a Shop Owner/Staff user via username, verified email, or verified phone."""
    raw = (identifier or "").strip()
    if not raw or not password:
        raise exceptions.AuthenticationFailed("No active account found with the given credentials")

    # 1. Explicit email or email-like identifier
    if lookup_hint == "email" or (lookup_hint == "auto" and "@" in raw):
        norm_email = normalize_email(raw)
        if not norm_email:
            raise exceptions.AuthenticationFailed("No active account found with the given credentials")

        # Legacy compatibility: exact username login (e.g. existing owner accounts with username == owner_email)
        if lookup_hint == "auto":
            legacy_user = User.objects.filter(username=raw).first()
            if legacy_user is not None:
                authed = authenticate(
                    request=request, username=legacy_user.username, password=password
                )
                if authed is not None:
                    return authed

        # Reject duplicate legacy emails safely without revealing existence on wrong passwords.
        legacy_email_users = list(User.objects.filter(email__iexact=norm_email)[:5])
        if len(legacy_email_users) > 1:
            for candidate in legacy_email_users:
                if authenticate(request=request, username=candidate.username, password=password):
                    raise exceptions.AuthenticationFailed(
                        "Multiple accounts share this email address. Sign in with your username."
                    )
            raise exceptions.AuthenticationFailed("No active account found with the given credentials")

        identity = UserIdentity.objects.select_related("user").filter(email=norm_email).first()
        if identity is not None:
            # Verify password BEFORE disclosing that the email is unverified.
            authed = authenticate(
                request=request, username=identity.user.username, password=password
            )
            if authed is None:
                raise exceptions.AuthenticationFailed("No active account found with the given credentials")
            if not identity.email_verified and not getattr(
                identity, "allow_unverified_email_login", False
            ):
                raise exceptions.AuthenticationFailed(
                    "Email address is not verified yet. Please verify your email before signing in."
                )
            return authed

        # Single legacy User fallback when no UserIdentity email matched
        if len(legacy_email_users) == 1:
            single_legacy = legacy_email_users[0]
            if single_legacy and (lookup_hint == "auto" or single_legacy.username == norm_email):
                authed = authenticate(
                    request=request, username=single_legacy.username, password=password
                )
                if authed is not None:
                    return authed

        raise exceptions.AuthenticationFailed("No active account found with the given credentials")

    # 2. Explicit phone or phone-like identifier (only if not an existing literal username)
    if lookup_hint == "phone" or (
        lookup_hint == "auto"
        and looks_like_phone(raw)
        and not User.objects.filter(username=raw).exists()
    ):
        try:
            norm_phone = normalize_phone(raw)
        except ValueError:
            raise exceptions.AuthenticationFailed("No active account found with the given credentials")

        identity = UserIdentity.objects.select_related("user").filter(phone=norm_phone).first()
        if identity is None:
            raise exceptions.AuthenticationFailed("No active account found with the given credentials")
        # Verify password BEFORE disclosing that the phone number is unverified.
        authed = authenticate(
            request=request, username=identity.user.username, password=password
        )
        if authed is None:
            raise exceptions.AuthenticationFailed("No active account found with the given credentials")
        if not identity.phone_verified:
            raise exceptions.AuthenticationFailed(
                "Phone number is not verified yet. Please verify your phone before signing in."
            )
        return authed

    # 3. Standard legacy username + password login
    authed = authenticate(request=request, username=raw, password=password)
    if authed is None:
        raise exceptions.AuthenticationFailed("No active account found with the given credentials")
    return authed
