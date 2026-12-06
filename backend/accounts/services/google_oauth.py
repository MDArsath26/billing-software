import hashlib
import hmac
import logging
import secrets
import time
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from requests.exceptions import RequestException

from accounts.models import UserIdentity
from accounts.services.challenges import (
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    enforce_rate_limit,
    get_request_ip,
)
from accounts.services.identity import (
    build_auth_session_payload,
    create_user_with_unique_username,
    serialize_identity_status,
)
from accounts.services.registration import is_public_registration_enabled
from accounts.validators import normalize_email
from config.audit_logger import record_platform_audit

User = get_user_model()
logger = logging.getLogger(__name__)

GOOGLE_VALID_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
GOOGLE_AUTH_IP_LIMIT = 20


class GoogleAuthServiceError(Exception):
    def __init__(self, payload: dict, status_code: int = 400):
        self.payload = payload
        self.status_code = status_code
        super().__init__(str(payload))


def get_allowed_google_client_ids() -> list[str]:
    allowed = list(getattr(settings, "GOOGLE_OAUTH_ALLOWED_CLIENT_IDS", []) or [])
    primary = (getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "") or "").strip()
    if primary and primary not in allowed:
        allowed.insert(0, primary)
    return allowed


def is_google_oauth_configured() -> bool:
    return len(get_allowed_google_client_ids()) > 0


def _nonce_cache_key(nonce_hash: str) -> str:
    return f"auth_google_nonce:{nonce_hash}"


def _nonce_used_key(nonce_hash: str) -> str:
    return f"auth_google_nonce_used:{nonce_hash}"


def issue_google_nonce(*, flow: str, client_id: Optional[str] = None, user=None) -> dict:
    """Issue a single-use CSPRNG nonce bound to flow, client_id, and user (for link)."""
    allowed = get_allowed_google_client_ids()
    if not allowed:
        raise GoogleAuthServiceError(
            {"detail": "Google Sign-In is not configured.", "code": "GOOGLE_AUTH_UNAVAILABLE"},
            status_code=503,
        )

    cleaned_flow = (flow or "").strip().lower()
    if cleaned_flow not in ("login", "link"):
        raise GoogleAuthServiceError(
            {"detail": "Flow must be 'login' or 'link'.", "code": "INVALID_FLOW_OR_CLIENT_ID"},
            status_code=400,
        )

    user_id = None
    if cleaned_flow == "link":
        if not user or not user.is_authenticated:
            raise GoogleAuthServiceError(
                {"detail": "Authentication required for Google account linking.", "code": "UNAUTHORIZED"},
                status_code=401,
            )
        if user.is_staff or user.is_superuser:
            raise GoogleAuthServiceError(
                {"detail": "Platform administrators cannot link Google accounts.", "code": "FORBIDDEN"},
                status_code=403,
            )
        user_id = user.id

    target_client_id = (client_id or "").strip() or (getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "") or allowed[0])
    if target_client_id not in allowed:
        raise GoogleAuthServiceError(
            {"detail": "Invalid Google client_id.", "code": "INVALID_FLOW_OR_CLIENT_ID"},
            status_code=400,
        )

    ttl = int(getattr(settings, "GOOGLE_NONCE_TTL_SECONDS", 300) or 300)
    nonce = secrets.token_urlsafe(24)
    nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    record = {
        "flow": cleaned_flow,
        "client_id": target_client_id,
        "user_id": user_id,
    }
    try:
        ok = cache.add(_nonce_cache_key(nonce_hash), record, timeout=ttl)
    except Exception as exc:
        logger.exception("Shared cache unavailable while issuing Google nonce.")
        raise GoogleAuthServiceError(
            {"detail": "Authentication cache temporarily unavailable.", "code": "CACHE_UNAVAILABLE"},
            status_code=503,
        ) from exc

    if not ok:
        raise GoogleAuthServiceError(
            {"detail": "Unable to issue challenge nonce.", "code": "CACHE_UNAVAILABLE"},
            status_code=503,
        )

    return {
        "nonce": nonce,
        "flow": cleaned_flow,
        "client_id": target_client_id,
        "expires_in_seconds": ttl,
    }


def validate_and_consume_google_nonce(
    *,
    payload: dict,
    expected_flow: str,
    expected_user_id: Optional[int] = None,
    body_nonce: Optional[str] = None,
) -> dict:
    """Validate and atomically consume the single-use Google nonce from shared cache."""
    token_nonce = payload.get("nonce")
    if not isinstance(token_nonce, str) or not token_nonce.strip():
        raise GoogleAuthServiceError(
            {"detail": "Google ID token is missing a valid nonce.", "code": "GOOGLE_NONCE_INVALID"},
            status_code=401,
        )
    token_nonce = token_nonce.strip()

    if body_nonce is not None and not hmac.compare_digest(str(body_nonce).strip(), token_nonce):
        raise GoogleAuthServiceError(
            {"detail": "Challenge nonce mismatch.", "code": "GOOGLE_NONCE_MISMATCH"},
            status_code=401,
        )

    nonce_hash = hashlib.sha256(token_nonce.encode("utf-8")).hexdigest()
    try:
        record = cache.get(_nonce_cache_key(nonce_hash))
    except Exception as exc:
        logger.exception("Shared cache unavailable reading Google nonce.")
        raise GoogleAuthServiceError(
            {"detail": "Authentication cache temporarily unavailable.", "code": "CACHE_UNAVAILABLE"},
            status_code=503,
        ) from exc

    if not isinstance(record, dict):
        raise GoogleAuthServiceError(
            {"detail": "Invalid or expired Google challenge nonce.", "code": "GOOGLE_NONCE_INVALID"},
            status_code=401,
        )

    raw_aud = payload.get("aud")
    aud_list = [
        a.strip()
        for a in (raw_aud if isinstance(raw_aud, list) else [raw_aud])
        if isinstance(a, str) and a.strip()
    ]
    azp = payload.get("azp")
    azp_clean = azp.strip() if isinstance(azp, str) else ""

    if record.get("flow") != expected_flow:
        raise GoogleAuthServiceError(
            {"detail": "Google nonce flow mismatch.", "code": "GOOGLE_NONCE_MISMATCH"},
            status_code=401,
        )

    rec_client_id = record.get("client_id")
    if rec_client_id not in aud_list and (not azp_clean or azp_clean != rec_client_id):
        raise GoogleAuthServiceError(
            {"detail": "Google nonce client mismatch.", "code": "GOOGLE_NONCE_MISMATCH"},
            status_code=401,
        )

    if expected_flow == "link" and record.get("user_id") != expected_user_id:
        raise GoogleAuthServiceError(
            {"detail": "Google nonce user binding mismatch.", "code": "GOOGLE_NONCE_MISMATCH"},
            status_code=401,
        )

    ttl = int(getattr(settings, "GOOGLE_NONCE_TTL_SECONDS", 300) or 300)
    try:
        reserved = cache.add(_nonce_used_key(nonce_hash), 1, timeout=ttl)
        cache.delete(_nonce_cache_key(nonce_hash))
    except Exception as exc:
        logger.exception("Shared cache unavailable consuming Google nonce.")
        raise GoogleAuthServiceError(
            {"detail": "Authentication cache temporarily unavailable.", "code": "CACHE_UNAVAILABLE"},
            status_code=503,
        ) from exc

    if not reserved:
        raise GoogleAuthServiceError(
            {"detail": "Google challenge nonce has already been used.", "code": "GOOGLE_NONCE_REPLAYED"},
            status_code=401,
        )
    return record


def reserve_google_replay_guard(payload: dict, raw_token: str) -> None:
    """Atomically reserve token JTI/digest in shared cache to prevent ID token replay."""
    token_key = payload.get("jti")
    if not isinstance(token_key, str) or not token_key.strip():
        token_key = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    key_hash = hashlib.sha256(token_key.strip().encode("utf-8")).hexdigest()
    exp = int(payload.get("exp") or (time.time() + 300))
    ttl = max(1, exp - int(time.time()))
    try:
        ok = cache.add(f"auth_google_replay:{key_hash}", 1, timeout=ttl)
    except Exception as exc:
        logger.exception("Shared cache unavailable reserving Google token replay guard.")
        raise GoogleAuthServiceError(
            {"detail": "Authentication cache temporarily unavailable.", "code": "CACHE_UNAVAILABLE"},
            status_code=503,
        ) from exc
    if not ok:
        raise GoogleAuthServiceError(
            {"detail": "Google token has already been used.", "code": "GOOGLE_TOKEN_REPLAYED"},
            status_code=401,
        )


def verify_google_id_token(
    *,
    raw_id_token: str,
    expected_flow: str,
    expected_user_id: Optional[int] = None,
    body_nonce: Optional[str] = None,
) -> dict:
    """Verify Google OIDC ID token signature, iss, aud, azp, email_verified, nonce, and replay."""
    allowed = get_allowed_google_client_ids()
    if not allowed:
        raise GoogleAuthServiceError(
            {"detail": "Google Sign-In is not configured.", "code": "GOOGLE_AUTH_UNAVAILABLE"},
            status_code=503,
        )

    cleaned_token = (raw_id_token or "").strip()
    if not cleaned_token:
        raise GoogleAuthServiceError(
            {"detail": "Google ID token is required.", "code": "VALIDATION_ERROR"},
            status_code=400,
        )

    try:
        payload = google_id_token.verify_oauth2_token(
            cleaned_token,
            google_requests.Request(),
            audience=None,
        )
    except (TransportError, RequestException, TimeoutError, OSError) as exc:
        logger.warning("Google JWKS verification transport error: %s", type(exc).__name__)
        raise GoogleAuthServiceError(
            {
                "detail": "Unable to verify Google token right now. Please try again shortly.",
                "code": "GOOGLE_VERIFICATION_TEMPORARILY_UNAVAILABLE",
            },
            status_code=503,
        ) from exc
    except (ValueError, GoogleAuthError) as exc:
        raise GoogleAuthServiceError(
            {"detail": "Invalid or expired Google credential.", "code": "GOOGLE_TOKEN_INVALID"},
            status_code=401,
        ) from exc

    if not isinstance(payload, dict):
        raise GoogleAuthServiceError(
            {"detail": "Invalid Google token payload.", "code": "GOOGLE_TOKEN_INVALID"},
            status_code=401,
        )

    if payload.get("iss") not in GOOGLE_VALID_ISSUERS:
        raise GoogleAuthServiceError(
            {"detail": "Invalid Google token issuer.", "code": "GOOGLE_TOKEN_INVALID"},
            status_code=401,
        )

    raw_aud = payload.get("aud")
    aud_list = [
        a.strip()
        for a in (raw_aud if isinstance(raw_aud, list) else [raw_aud])
        if isinstance(a, str) and a.strip()
    ]
    if not aud_list or not all(a in allowed for a in aud_list):
        raise GoogleAuthServiceError(
            {"detail": "Google token audience is not authorized.", "code": "GOOGLE_TOKEN_INVALID"},
            status_code=401,
        )

    # OIDC Core 1.0 azp validation
    azp = payload.get("azp")
    if len(aud_list) == 1:
        if azp is not None:
            if not isinstance(azp, str) or not azp.strip() or azp.strip() not in allowed:
                raise GoogleAuthServiceError(
                    {"detail": "Invalid Google token presenter (azp).", "code": "GOOGLE_TOKEN_INVALID"},
                    status_code=401,
                )
    else:
        if not isinstance(azp, str) or not azp.strip() or azp.strip() not in allowed:
            raise GoogleAuthServiceError(
                {"detail": "Multi-audience Google token requires an authorized azp.", "code": "GOOGLE_TOKEN_INVALID"},
                status_code=401,
            )

    sub = (payload.get("sub") or "").strip() if isinstance(payload.get("sub"), str) else ""
    norm_email = normalize_email(payload.get("email"))
    if not sub or not norm_email or payload.get("email_verified") is not True:
        raise GoogleAuthServiceError(
            {
                "detail": "Google account must have a verified email address.",
                "code": "GOOGLE_EMAIL_UNVERIFIED",
            },
            status_code=403,
        )

    validate_and_consume_google_nonce(
        payload=payload,
        expected_flow=expected_flow,
        expected_user_id=expected_user_id,
        body_nonce=body_nonce,
    )
    reserve_google_replay_guard(payload, cleaned_token)

    payload["_normalized_email"] = norm_email
    payload["_sub"] = sub
    return payload


def authenticate_with_google(*, raw_id_token: str, body_nonce: Optional[str] = None, request=None) -> tuple[dict, int]:
    """Authenticate returning Google user or create brand-new Google account without auto-linking."""
    ip_addr = get_request_ip(request)
    try:
        enforce_rate_limit("google_auth_ip", ip_addr, GOOGLE_AUTH_IP_LIMIT)
    except RateLimitExceededError as exc:
        raise GoogleAuthServiceError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise GoogleAuthServiceError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    payload = verify_google_id_token(
        raw_id_token=raw_id_token,
        expected_flow="login",
        body_nonce=body_nonce,
    )
    sub = payload["_sub"]
    norm_email = payload["_normalized_email"]
    full_name = (payload.get("name") or "").strip()
    given_name = (payload.get("given_name") or "").strip()
    family_name = (payload.get("family_name") or "").strip()
    if not given_name and full_name:
        parts = full_name.split(" ", 1)
        given_name = parts[0]
        family_name = parts[1] if len(parts) > 1 else ""

    try:
        with transaction.atomic():
            # Case A: Returning Google user
            by_sub = (
                UserIdentity.objects.select_for_update()
                .select_related("user")
                .filter(google_sub=sub)
                .first()
            )
            if by_sub is not None:
                user = by_sub.user
                if not user.is_active or user.is_staff or user.is_superuser:
                    raise GoogleAuthServiceError(
                        {"detail": "Account access is restricted.", "code": "FORBIDDEN"},
                        status_code=403,
                    )
                session = build_auth_session_payload(user, identity=by_sub)
                session["is_new_user"] = False
                record_platform_audit(
                    action="GOOGLE_AUTH_SUCCESS",
                    entity_type="User",
                    entity_id=str(user.id),
                    after={"is_new_user": False},
                    actor=user,
                    request=request,
                )
                return session, 200

            # Case B: Existing local account matching normalized email — strictly NO automatic linking
            by_email_identity = (
                UserIdentity.objects.select_for_update()
                .select_related("user")
                .filter(email=norm_email)
                .first()
            )
            legacy_user = User.objects.select_for_update().filter(email__iexact=norm_email).first()

            if by_email_identity is not None:
                matched_user = by_email_identity.user
                if matched_user.is_staff or matched_user.is_superuser:
                    raise GoogleAuthServiceError(
                        {"detail": "Account access is restricted.", "code": "FORBIDDEN"},
                        status_code=403,
                    )
                if by_email_identity.google_sub and by_email_identity.google_sub != sub:
                    raise GoogleAuthServiceError(
                        {
                            "detail": "This email is already linked to a different Google account.",
                            "code": "GOOGLE_ACCOUNT_MISMATCH",
                        },
                        status_code=409,
                    )
                raise GoogleAuthServiceError(
                    {
                        "detail": (
                            "An account with this email already exists. "
                            "Please sign in with your password and link Google from account settings."
                        ),
                        "code": "ACCOUNT_LINK_REQUIRED",
                    },
                    status_code=409,
                )

            if legacy_user is not None:
                if legacy_user.is_staff or legacy_user.is_superuser:
                    raise GoogleAuthServiceError(
                        {"detail": "Account access is restricted.", "code": "FORBIDDEN"},
                        status_code=403,
                    )
                raise GoogleAuthServiceError(
                    {
                        "detail": (
                            "An account with this email already exists. "
                            "Please sign in with your password and link Google from account settings."
                        ),
                        "code": "ACCOUNT_LINK_REQUIRED",
                    },
                    status_code=409,
                )

            # Case C: Brand-new Google registration
            if not is_public_registration_enabled():
                raise GoogleAuthServiceError(
                    {
                        "detail": "Public registration is currently disabled.",
                        "code": "REGISTRATION_DISABLED",
                    },
                    status_code=403,
                )

            user = create_user_with_unique_username(
                email=norm_email,
                first_name=given_name[:150],
                last_name=family_name[:150],
                usable_password=False,
            )
            identity = UserIdentity.objects.create(
                user=user,
                email=norm_email,
                email_verified=True,
                google_sub=sub,
            )
    except IntegrityError as exc:
        logger.warning("Concurrent Google registration conflict: %s", type(exc).__name__)
        raise GoogleAuthServiceError(
            {
                "detail": "An account with this email or Google identity already exists.",
                "code": "ACCOUNT_LINK_REQUIRED",
            },
            status_code=409,
        ) from exc

    session = build_auth_session_payload(user, identity=identity)
    session["is_new_user"] = True
    record_platform_audit(
        action="GOOGLE_USER_REGISTERED",
        entity_type="User",
        entity_id=str(user.id),
        after={"is_new_user": True, "email": norm_email},
        actor=user,
        request=request,
    )
    return session, 201


def link_google_account(*, user, raw_id_token: str, body_nonce: Optional[str] = None, request=None) -> dict:
    """Explicitly bind a verified Google identity to an authenticated non-admin user."""
    if not user or not user.is_authenticated:
        raise GoogleAuthServiceError({"detail": "Authentication required.", "code": "UNAUTHORIZED"}, status_code=401)
    if user.is_staff or user.is_superuser:
        raise GoogleAuthServiceError({"detail": "Platform administrators cannot link Google accounts.", "code": "FORBIDDEN"}, status_code=403)

    payload = verify_google_id_token(
        raw_id_token=raw_id_token,
        expected_flow="link",
        expected_user_id=user.id,
        body_nonce=body_nonce,
    )
    sub = payload["_sub"]
    norm_google_email = payload["_normalized_email"]

    with transaction.atomic():
        other_sub = UserIdentity.objects.select_for_update().filter(google_sub=sub).exclude(user=user).first()
        if other_sub is not None:
            raise GoogleAuthServiceError(
                {
                    "detail": "This Google account is already linked to another Kanakku account.",
                    "code": "GOOGLE_ALREADY_LINKED_TO_OTHER_ACCOUNT",
                },
                status_code=409,
            )

        identity = UserIdentity.objects.select_for_update().filter(user=user).first()
        if identity is None:
            identity = UserIdentity.objects.create(user=user)

        if identity.google_sub and identity.google_sub != sub:
            raise GoogleAuthServiceError(
                {
                    "detail": "Your account is already linked to a different Google account.",
                    "code": "GOOGLE_ACCOUNT_MISMATCH",
                },
                status_code=409,
            )

        if identity.email:
            if identity.email != norm_google_email:
                raise GoogleAuthServiceError(
                    {
                        "detail": "Google account email must match your account email.",
                        "code": "GOOGLE_EMAIL_MISMATCH",
                    },
                    status_code=409,
                )
            identity.email_verified = True
        else:
            if UserIdentity.objects.select_for_update().filter(email=norm_google_email).exclude(user=user).exists():
                raise GoogleAuthServiceError(
                    {
                        "detail": "This Google email is already associated with another account.",
                        "code": "CONTACT_IN_USE",
                    },
                    status_code=409,
                )
            identity.email = norm_google_email
            identity.email_verified = True
            user.email = norm_google_email
            user.save(update_fields=["email"])

        identity.google_sub = sub
        identity.save()

    record_platform_audit(
        action="GOOGLE_ACCOUNT_LINKED",
        entity_type="User",
        entity_id=str(user.id),
        after={"google_linked": True},
        actor=user,
        request=request,
    )
    return {"linked": True, "identity": serialize_identity_status(user, identity)}


def unlink_google_account(*, user, request=None) -> dict:
    """Unlink Google account only if user retains a password and another verified factor."""
    if not user or not user.is_authenticated:
        raise GoogleAuthServiceError({"detail": "Authentication required.", "code": "UNAUTHORIZED"}, status_code=401)

    with transaction.atomic():
        identity = UserIdentity.objects.select_for_update().filter(user=user).first()
        if not identity:
            identity = UserIdentity.objects.create(user=user)

        if not user.has_usable_password() or not (identity.email_verified or identity.phone_verified):
            raise GoogleAuthServiceError(
                {
                    "detail": "Set a password and verify an email or phone number before unlinking Google.",
                    "code": "LAST_AUTH_METHOD_CANNOT_BE_REMOVED",
                },
                status_code=400,
            )

        identity.google_sub = None
        identity.save()

    record_platform_audit(
        action="GOOGLE_ACCOUNT_UNLINKED",
        entity_type="User",
        entity_id=str(user.id),
        after={"google_linked": False},
        actor=user,
        request=request,
    )
    return {"linked": False, "identity": serialize_identity_status(user, identity)}
