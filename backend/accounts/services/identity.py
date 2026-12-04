from typing import Optional

from django.contrib.auth import authenticate, get_user_model
from rest_framework import exceptions

from accounts.models import StoreMembership, UserIdentity
from accounts.validators import looks_like_phone, normalize_email, normalize_phone
from tenants.models import Store

User = get_user_model()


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
            if not identity.email_verified:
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
