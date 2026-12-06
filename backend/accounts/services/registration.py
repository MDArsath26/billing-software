import logging
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import AuthChallengeToken, StoreMembership, UserIdentity
from accounts.services.challenges import (
    CacheUnavailableError,
    ChallengeValidationError,
    DispatchLockContentionError,
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    acquire_otp_dispatch_lock,
    create_auth_challenge,
    enforce_rate_limit,
    get_request_ip,
    get_resend_cooldown_seconds,
    is_dispatch_lock_active,
    is_resend_cooldown_active,
    release_otp_dispatch_lock,
    set_resend_cooldown,
)
from accounts.services.identity import create_user_with_unique_username
from accounts.services.notifications import (
    dispatch_verification_challenge,
    is_channel_delivery_configured,
    mask_contact_target,
)
from accounts.validators import normalize_email, normalize_phone
from config.audit_logger import record_platform_audit
from tenants.models import PlatformConfig

User = get_user_model()
logger = logging.getLogger(__name__)

REGISTER_IP_LIMIT = 10
REGISTER_TARGET_LIMIT = 5
RESEND_IP_LIMIT = 10
RESEND_TARGET_LIMIT = 5
GENERIC_CONFLICT_MSG = (
    "Unable to complete registration with this contact. "
    "If you already have an account, please sign in or reset your password."
)


class RegistrationError(Exception):
    def __init__(self, payload: dict, status_code: int = 400, headers: Optional[dict] = None):
        self.payload = payload
        self.status_code = status_code
        self.headers = headers or {}
        super().__init__(str(payload))


def is_public_registration_enabled() -> bool:
    """Return True only when PlatformConfig explicitly enables public self-registration."""
    try:
        cfg = PlatformConfig.get_solo()
        return bool(cfg.allow_new_registrations)
    except Exception as exc:
        logger.error("MongoDB unavailable checking allow_new_registrations; failing closed: %s", exc)
        return False


def _otp_ttl_minutes(channel: str) -> int:
    if channel == "PHONE":
        return int(getattr(settings, "OTP_PHONE_TTL_MINUTES", 5) or 5)
    return int(getattr(settings, "OTP_EMAIL_TTL_MINUTES", 10) or 10)


def _split_full_name(full_name: str) -> tuple[str, str]:
    cleaned = " ".join((full_name or "").strip().split())
    if not cleaned:
        return "", ""
    parts = cleaned.split(" ", 1)
    return parts[0][:150], (parts[1][:150] if len(parts) > 1 else "")


def _normalize_channel_and_target(channel: str, email: Optional[str], phone: Optional[str], target: Optional[str]) -> tuple[str, str]:
    ch = (channel or "").strip().upper()
    if ch not in ("EMAIL", "PHONE"):
        raise RegistrationError(
            {"channel": ["Channel must be EMAIL or PHONE."], "code": "VALIDATION_ERROR"},
            status_code=400,
        )
    if ch == "EMAIL":
        raw = email if email is not None else target
        norm = normalize_email(raw)
        try:
            if not norm:
                raise ValueError("Empty email")
            validate_email(norm)
        except Exception:
            raise RegistrationError(
                {"email": ["Enter a valid email address."], "code": "VALIDATION_ERROR"},
                status_code=400,
            )
        return "EMAIL", norm
    raw = phone if phone is not None else target
    try:
        norm = normalize_phone(raw)
        if not norm:
            raise ValueError("Empty phone")
    except ValueError as exc:
        raise RegistrationError(
            {"phone": [str(exc)], "code": "VALIDATION_ERROR"},
            status_code=400,
        )
    return "PHONE", norm


def _invalidate_challenge(challenge_id: int) -> None:
    AuthChallengeToken.objects.filter(id=challenge_id, consumed_at__isnull=True).update(
        consumed_at=timezone.now()
    )


def _user_has_any_store(user_id: int) -> bool:
    try:
        return StoreMembership.objects(user_id=str(user_id), is_active=True).first() is not None
    except Exception:
        # Fail safe: assume user may have a store if MongoDB cannot verify
        return True


def _dispatch_committed_challenge(
    *,
    channel: str,
    target: str,
    challenge: AuthChallengeToken,
    raw_otp: str,
    ttl_minutes: int,
    suppress_errors: bool = False,
) -> tuple[bool, Optional[str]]:
    """Acquire shared dispatch lock after DB commit and dispatch OTP externally."""
    try:
        lock_owner = acquire_otp_dispatch_lock(channel, target)
    except CacheUnavailableError as exc:
        _invalidate_challenge(challenge.id)
        if suppress_errors:
            logger.error("Cache unavailable during post-commit OTP dispatch (channel=%s)", channel)
            return False, "CACHE_UNAVAILABLE"
        raise RegistrationError(
            {"detail": str(exc), "code": "CACHE_UNAVAILABLE"},
            status_code=503,
        ) from exc
    except DispatchLockContentionError as exc:
        _invalidate_challenge(challenge.id)
        if suppress_errors:
            logger.info("OTP dispatch lock already held (channel=%s, target=%s)", channel, mask_contact_target(channel, target))
            return False, "OTP_DISPATCH_IN_PROGRESS"
        raise RegistrationError(
            {"detail": str(exc), "code": "OTP_DISPATCH_IN_PROGRESS"},
            status_code=429,
            headers={"Retry-After": str(int(getattr(settings, "OTP_DISPATCH_LOCK_TTL_SECONDS", 30) or 30))},
        ) from exc

    try:
        result = dispatch_verification_challenge(
            channel=channel,
            target=target,
            raw_otp=raw_otp,
            ttl_minutes=ttl_minutes,
        )
    finally:
        release_otp_dispatch_lock(channel, target, lock_owner)

    if not result.delivered:
        _invalidate_challenge(challenge.id)
        logger.warning(
            "OTP delivery failed (channel=%s, target=%s, provider=%s)",
            channel,
            mask_contact_target(channel, target),
            result.provider,
        )
        if suppress_errors:
            return False, "DELIVERY_FAILED"
        raise RegistrationError(
            {
                "detail": "Unable to deliver verification code right now. Please try again.",
                "code": "DELIVERY_FAILED",
            },
            status_code=503,
        )

    set_resend_cooldown(channel, target)
    return True, None


def register_public_user(
    *,
    channel: str,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    password: str = "",
    full_name: str = "",
    request=None,
) -> dict:
    """Commit-first public signup with OTP verification and post-commit dispatch lock."""
    ip_addr = get_request_ip(request)
    try:
        enforce_rate_limit("register_ip", ip_addr, REGISTER_IP_LIMIT)
    except RateLimitExceededError as exc:
        raise RegistrationError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    resolved_channel, norm_target = _normalize_channel_and_target(channel, email, phone, None)

    try:
        enforce_rate_limit(
            "register_target", f"{resolved_channel}:{norm_target}", REGISTER_TARGET_LIMIT
        )
    except RateLimitExceededError as exc:
        raise RegistrationError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    if not is_channel_delivery_configured(resolved_channel):
        code = "SMS_DELIVERY_UNAVAILABLE" if resolved_channel == "PHONE" else "DELIVERY_UNAVAILABLE"
        raise RegistrationError(
            {
                "detail": f"{resolved_channel.title()} verification delivery is not configured on this environment.",
                "code": code,
            },
            status_code=503,
        )

    try:
        if is_resend_cooldown_active(resolved_channel, norm_target):
            cooldown = get_resend_cooldown_seconds()
            raise RegistrationError(
                {
                    "detail": f"Please wait {cooldown} seconds before requesting another verification code.",
                    "code": "RESEND_COOLDOWN_ACTIVE",
                },
                status_code=429,
                headers={"Retry-After": str(cooldown)},
            )
        if is_dispatch_lock_active(resolved_channel, norm_target):
            lock_ttl = int(getattr(settings, "OTP_DISPATCH_LOCK_TTL_SECONDS", 30) or 30)
            raise RegistrationError(
                {
                    "detail": "A verification code dispatch is already in progress. Please wait a moment.",
                    "code": "OTP_DISPATCH_IN_PROGRESS",
                },
                status_code=429,
                headers={"Retry-After": str(lock_ttl)},
            )
    except CacheUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    cleaned_password = password if isinstance(password, str) else ""
    if not cleaned_password:
        raise RegistrationError(
            {"password": ["Password is required."], "code": "VALIDATION_ERROR"},
            status_code=400,
        )

    first_name, last_name = _split_full_name(full_name)
    ttl_minutes = _otp_ttl_minutes(resolved_channel)

    # Validate password strength upfront (also re-validated against user object before saving)
    try:
        validate_password(cleaned_password)
    except DjangoValidationError as exc:
        raise RegistrationError(
            {"password": list(exc.messages), "code": "VALIDATION_ERROR"},
            status_code=400,
        )

    challenge = None
    raw_otp = ""
    user = None

    try:
        with transaction.atomic():
            if resolved_channel == "EMAIL":
                identity = (
                    UserIdentity.objects.select_for_update()
                    .select_related("user")
                    .filter(email=norm_target)
                    .first()
                )
                legacy_users = list(User.objects.select_for_update().filter(email__iexact=norm_target)[:5])
            else:
                identity = (
                    UserIdentity.objects.select_for_update()
                    .select_related("user")
                    .filter(phone=norm_target)
                    .first()
                )
                legacy_users = []

            matched_user = identity.user if identity else (legacy_users[0] if legacy_users else None)

            if matched_user is not None:
                if matched_user.is_staff or matched_user.is_superuser:
                    raise RegistrationError(
                        {"detail": GENERIC_CONFLICT_MSG, "code": "ACCOUNT_ALREADY_EXISTS"},
                        status_code=409,
                    )
                if len(legacy_users) > 1:
                    raise RegistrationError(
                        {"detail": GENERIC_CONFLICT_MSG, "code": "ACCOUNT_ALREADY_EXISTS"},
                        status_code=409,
                    )
                if identity is None:
                    identity = UserIdentity.objects.create(
                        user=matched_user,
                        email=norm_target if resolved_channel == "EMAIL" else None,
                        email_verified=False,
                    )
                has_verified_or_linked = (
                    identity.email_verified
                    or identity.phone_verified
                    or identity.google_sub is not None
                )
                if has_verified_or_linked or _user_has_any_store(matched_user.id):
                    raise RegistrationError(
                        {"detail": GENERIC_CONFLICT_MSG, "code": "ACCOUNT_ALREADY_EXISTS"},
                        status_code=409,
                    )

                # Abandoned unverified shell reclaim
                try:
                    validate_password(cleaned_password, user=matched_user)
                except DjangoValidationError as exc:
                    raise RegistrationError(
                        {"password": list(exc.messages), "code": "VALIDATION_ERROR"},
                        status_code=400,
                    )
                matched_user.set_password(cleaned_password)
                if first_name or last_name:
                    matched_user.first_name = first_name
                    matched_user.last_name = last_name
                    matched_user.save(update_fields=["password", "first_name", "last_name"])
                else:
                    matched_user.save(update_fields=["password"])
                user = matched_user
            else:
                if not is_public_registration_enabled():
                    raise RegistrationError(
                        {
                            "detail": "Public registration is currently disabled.",
                            "code": "REGISTRATION_DISABLED",
                        },
                        status_code=403,
                    )

                user = create_user_with_unique_username(
                    email=norm_target if resolved_channel == "EMAIL" else "",
                    password=cleaned_password,
                    first_name=first_name,
                    last_name=last_name,
                    usable_password=True,
                )
                try:
                    validate_password(cleaned_password, user=user)
                except DjangoValidationError as exc:
                    raise RegistrationError(
                        {"password": list(exc.messages), "code": "VALIDATION_ERROR"},
                        status_code=400,
                    )
                identity = UserIdentity.objects.create(
                    user=user,
                    email=norm_target if resolved_channel == "EMAIL" else None,
                    email_verified=False,
                    phone=norm_target if resolved_channel == "PHONE" else None,
                    phone_verified=False,
                )

            challenge, raw_otp = create_auth_challenge(
                user=user,
                channel=resolved_channel,
                purpose="VERIFY_CONTACT",
                target=norm_target,
                ttl_minutes=ttl_minutes,
            )
    except IntegrityError as exc:
        logger.warning("Concurrent registration uniqueness conflict: %s", type(exc).__name__)
        raise RegistrationError(
            {"detail": GENERIC_CONFLICT_MSG, "code": "ACCOUNT_ALREADY_EXISTS"},
            status_code=409,
        ) from exc

    # Post-commit dispatch under ownership-safe temporary lock
    _dispatch_committed_challenge(
        channel=resolved_channel,
        target=norm_target,
        challenge=challenge,
        raw_otp=raw_otp,
        ttl_minutes=ttl_minutes,
        suppress_errors=False,
    )

    record_platform_audit(
        action="USER_REGISTRATION_INITIATED",
        entity_type="User",
        entity_id=str(user.id),
        after={"channel": resolved_channel, "target_masked": mask_contact_target(resolved_channel, norm_target)},
        actor=user,
        request=request,
    )

    return {
        "verification_required": True,
        "channel": resolved_channel,
        "target_masked": mask_contact_target(resolved_channel, norm_target),
        "expires_in_seconds": ttl_minutes * 60,
        "resend_cooldown_seconds": get_resend_cooldown_seconds(),
        "detail": "Verification code sent. Enter the 6-digit code to activate your account.",
    }


def resend_initial_verification_otp(
    *,
    channel: str,
    target: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    request=None,
) -> dict:
    """Strictly anti-enumerating resend for pending unverified signup accounts."""
    ip_addr = get_request_ip(request)
    try:
        enforce_rate_limit("resend_ip", ip_addr, RESEND_IP_LIMIT)
    except RateLimitExceededError as exc:
        raise RegistrationError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    resolved_channel, norm_target = _normalize_channel_and_target(channel, email, phone, target)

    try:
        enforce_rate_limit(
            "resend_target", f"{resolved_channel}:{norm_target}", RESEND_TARGET_LIMIT
        )
    except RateLimitExceededError as exc:
        raise RegistrationError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    ttl_minutes = _otp_ttl_minutes(resolved_channel)
    uniform_response = {
        "verification_required": True,
        "channel": resolved_channel,
        "target_masked": mask_contact_target(resolved_channel, norm_target),
        "expires_in_seconds": ttl_minutes * 60,
        "resend_cooldown_seconds": get_resend_cooldown_seconds(),
        "detail": "If a pending unverified account matches this contact, a verification code will be processed shortly.",
    }

    try:
        cooldown_active = is_resend_cooldown_active(resolved_channel, norm_target)
        lock_active = is_dispatch_lock_active(resolved_channel, norm_target)
    except CacheUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    if cooldown_active or lock_active or not is_channel_delivery_configured(resolved_channel):
        if not is_channel_delivery_configured(resolved_channel):
            logger.warning("Resend skipped: %s delivery not configured.", resolved_channel)
        return uniform_response

    challenge = None
    raw_otp = ""
    with transaction.atomic():
        if resolved_channel == "EMAIL":
            identity = (
                UserIdentity.objects.select_for_update()
                .select_related("user")
                .filter(email=norm_target)
                .first()
            )
        else:
            identity = (
                UserIdentity.objects.select_for_update()
                .select_related("user")
                .filter(phone=norm_target)
                .first()
            )

        if identity and identity.user:
            u = identity.user
            eligible = (
                u.is_active
                and not u.is_staff
                and not u.is_superuser
                and not identity.email_verified
                and not identity.phone_verified
                and identity.google_sub is None
            )
            if eligible:
                challenge, raw_otp = create_auth_challenge(
                    user=u,
                    channel=resolved_channel,
                    purpose="VERIFY_CONTACT",
                    target=norm_target,
                    ttl_minutes=ttl_minutes,
                )

    if challenge is not None:
        _dispatch_committed_challenge(
            channel=resolved_channel,
            target=norm_target,
            challenge=challenge,
            raw_otp=raw_otp,
            ttl_minutes=ttl_minutes,
            suppress_errors=True,
        )

    return uniform_response


def request_secondary_contact_verification(
    *,
    user,
    channel: str,
    target: str,
    request=None,
) -> dict:
    """Request OTP verification for an authenticated user's secondary email or phone."""
    if not user or not user.is_authenticated:
        raise RegistrationError({"detail": "Authentication required.", "code": "UNAUTHORIZED"}, status_code=401)
    if user.is_staff or user.is_superuser:
        raise RegistrationError(
            {"detail": "Platform administrators cannot use public contact verification.", "code": "FORBIDDEN"},
            status_code=403,
        )

    ip_addr = get_request_ip(request)
    try:
        enforce_rate_limit("sec_verify_ip", ip_addr, REGISTER_IP_LIMIT)
    except RateLimitExceededError as exc:
        raise RegistrationError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    resolved_channel, norm_target = _normalize_channel_and_target(channel, None, None, target)
    try:
        enforce_rate_limit(
            "sec_verify_user", f"{user.id}:{resolved_channel}:{norm_target}", REGISTER_TARGET_LIMIT
        )
    except RateLimitExceededError as exc:
        raise RegistrationError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429)
    except RateLimitBackendUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    if not is_channel_delivery_configured(resolved_channel):
        code = "SMS_DELIVERY_UNAVAILABLE" if resolved_channel == "PHONE" else "DELIVERY_UNAVAILABLE"
        raise RegistrationError(
            {"detail": f"{resolved_channel.title()} delivery is not configured.", "code": code},
            status_code=503,
        )

    try:
        if is_resend_cooldown_active(resolved_channel, norm_target):
            cooldown = get_resend_cooldown_seconds()
            raise RegistrationError(
                {
                    "detail": f"Please wait {cooldown} seconds before requesting another verification code.",
                    "code": "RESEND_COOLDOWN_ACTIVE",
                },
                status_code=429,
                headers={"Retry-After": str(cooldown)},
            )
        if is_dispatch_lock_active(resolved_channel, norm_target):
            raise RegistrationError(
                {
                    "detail": "A verification code dispatch is already in progress.",
                    "code": "OTP_DISPATCH_IN_PROGRESS",
                },
                status_code=429,
            )
    except CacheUnavailableError as exc:
        raise RegistrationError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503)

    ttl_minutes = _otp_ttl_minutes(resolved_channel)
    with transaction.atomic():
        if resolved_channel == "EMAIL":
            if UserIdentity.objects.select_for_update().filter(email=norm_target).exclude(user=user).exists():
                raise RegistrationError(
                    {"detail": "This email is already in use by another account.", "code": "CONTACT_IN_USE"},
                    status_code=409,
                )
        else:
            if UserIdentity.objects.select_for_update().filter(phone=norm_target).exclude(user=user).exists():
                raise RegistrationError(
                    {"detail": "This phone number is already in use by another account.", "code": "CONTACT_IN_USE"},
                    status_code=409,
                )

        challenge, raw_otp = create_auth_challenge(
            user=user,
            channel=resolved_channel,
            purpose="VERIFY_CONTACT",
            target=norm_target,
            ttl_minutes=ttl_minutes,
        )

    _dispatch_committed_challenge(
        channel=resolved_channel,
        target=norm_target,
        challenge=challenge,
        raw_otp=raw_otp,
        ttl_minutes=ttl_minutes,
        suppress_errors=False,
    )

    return {
        "verification_required": True,
        "channel": resolved_channel,
        "target_masked": mask_contact_target(resolved_channel, norm_target),
        "expires_in_seconds": ttl_minutes * 60,
        "resend_cooldown_seconds": get_resend_cooldown_seconds(),
        "detail": "Verification code sent to confirm your secondary contact.",
    }
