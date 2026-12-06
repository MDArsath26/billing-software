import hashlib
import hmac
import ipaddress
import logging
import secrets
from datetime import timedelta, timezone as dt_timezone
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache, caches
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, connection, connections, router, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.models import AuthChallengeToken, UserIdentity
from accounts.services.identity import (
    looks_like_phone,
    normalize_email,
    normalize_phone,
)
from accounts.services.notifications import (
    dispatch_password_reset_challenge,
    is_channel_delivery_configured,
)

User = get_user_model()
logger = logging.getLogger(__name__)

EMAIL_RESET_TTL_MINUTES = 15
PHONE_RESET_TTL_MINUTES = 10
DEFAULT_MAX_ATTEMPTS = 5
RATE_LIMIT_WINDOW_SECONDS = 900  # 15 minutes
FORGOT_PASSWORD_TARGET_LIMIT = 5
FORGOT_PASSWORD_IP_LIMIT = 15
RESET_PASSWORD_IP_LIMIT = 10


class RateLimitExceededError(Exception):
    """Raised when an auth recovery rate limit is exceeded."""


class RateLimitBackendUnavailableError(Exception):
    """Raised when the shared cache backend fails; sensitive endpoints fail closed."""


class ChallengeValidationError(Exception):
    """Raised when challenge verification or password reset validation fails."""

    def __init__(self, payload, status_code=400):
        self.payload = payload
        self.status_code = status_code
        super().__init__(str(payload))


class CacheUnavailableError(Exception):
    """Raised when the shared cache backend is unreachable for locks/cooldowns/nonces."""


class DispatchLockContentionError(Exception):
    """Raised when another worker is currently dispatching an OTP for the same target."""


class ResendCooldownActiveError(Exception):
    """Raised when an OTP resend cooldown window is active for the target."""


def _target_hash(channel: str, target: str) -> str:
    return hashlib.sha256(f"{channel}:{target}".encode("utf-8")).hexdigest()[:32]


def _dispatch_lock_key(channel: str, target: str) -> str:
    return f"auth_dispatch_lock:{channel}:{_target_hash(channel, target)}"


def _resend_cooldown_key(channel: str, target: str) -> str:
    return f"auth_cd:verify:{channel}:{_target_hash(channel, target)}"


def get_resend_cooldown_seconds() -> int:
    return int(getattr(settings, "OTP_RESEND_COOLDOWN_SECONDS", 60) or 60)


def get_dispatch_lock_ttl_seconds() -> int:
    return int(getattr(settings, "OTP_DISPATCH_LOCK_TTL_SECONDS", 30) or 30)


def is_resend_cooldown_active(channel: str, target: str) -> bool:
    key = _resend_cooldown_key(channel, target)
    try:
        return bool(cache.get(key))
    except Exception as exc:
        logger.exception("Shared cache unavailable while checking resend cooldown.")
        raise CacheUnavailableError(
            "Verification cache is temporarily unavailable. Please try again shortly."
        ) from exc


def set_resend_cooldown(channel: str, target: str) -> None:
    key = _resend_cooldown_key(channel, target)
    ttl = get_resend_cooldown_seconds()
    try:
        cache.add(key, 1, timeout=ttl)
    except Exception as exc:
        logger.warning("Failed to set resend cooldown cleanly: %s", type(exc).__name__)


def clear_resend_cooldown(channel: str, target: str) -> None:
    key = _resend_cooldown_key(channel, target)
    try:
        cache.delete(key)
    except Exception as exc:
        logger.warning("Failed to clear resend cooldown cleanly: %s", type(exc).__name__)


def is_dispatch_lock_active(channel: str, target: str) -> bool:
    key = _dispatch_lock_key(channel, target)
    try:
        return bool(cache.get(key))
    except Exception as exc:
        logger.exception("Shared cache unavailable while checking dispatch lock.")
        raise CacheUnavailableError(
            "Verification cache is temporarily unavailable. Please try again shortly."
        ) from exc


def acquire_otp_dispatch_lock(channel: str, target: str) -> str:
    """Acquire a short-lived ownership-tagged dispatch lock; fail closed on cache outage."""
    key = _dispatch_lock_key(channel, target)
    lock_owner = secrets.token_hex(16)
    ttl = get_dispatch_lock_ttl_seconds()
    try:
        acquired = cache.add(key, lock_owner, timeout=ttl)
    except Exception as exc:
        logger.exception("Shared cache unavailable while acquiring OTP dispatch lock.")
        raise CacheUnavailableError(
            "Verification service is temporarily unavailable. Please try again shortly."
        ) from exc
    if not acquired:
        raise DispatchLockContentionError(
            "A verification code dispatch is already in progress. Please wait a moment."
        )
    return lock_owner


def _release_redis_lock(default_cache, key: str, lock_owner: str) -> bool:
    full_key = default_cache.make_key(key)
    lua_script = (
        'if redis.call("GET", KEYS[1]) == ARGV[1] then '
        'return redis.call("DEL", KEYS[1]) else return 0 end'
    )
    client = default_cache._cache.get_client(write=True)
    # django.core.cache.backends.redis stores pickled or raw values depending on serializer;
    # compare serialized bytes when possible.
    raw_stored = client.get(full_key)
    if raw_stored is None:
        return False
    try:
        decoded_stored = default_cache._cache.serializer.loads(raw_stored)
    except Exception:
        decoded_stored = raw_stored.decode("utf-8", errors="ignore") if isinstance(raw_stored, bytes) else str(raw_stored)
    if not isinstance(decoded_stored, str) or not hmac.compare_digest(decoded_stored, lock_owner):
        return False
    # Atomic compare-and-delete against the exact stored wire representation
    res = client.eval(lua_script, 1, full_key, raw_stored)
    return bool(res)


def _release_database_cache_lock(default_cache, key: str, lock_owner: str) -> bool:
    from django.db.backends.utils import CursorWrapper  # noqa: F401
    import base64
    import pickle

    table_name = default_cache._table
    db_alias = router.db_for_write(default_cache.cache_model_class)
    conn = connections[db_alias]
    full_key = default_cache.make_key(key)
    now = timezone.now()
    quoted_table = conn.ops.quote_name(table_name)
    for_update = " FOR UPDATE" if conn.features.has_select_for_update else ""

    with transaction.atomic(using=db_alias):
        with conn.cursor() as cursor:
            cursor.execute(
                f"SELECT value, expires FROM {quoted_table} WHERE cache_key = %s{for_update}",
                [full_key],
            )
            row = cursor.fetchone()
            if not row:
                return False
            raw_b64, expires = row
            if expires is not None:
                if isinstance(expires, str):
                    expires = parse_datetime(expires)
                if expires is not None:
                    if timezone.is_naive(expires) and settings.USE_TZ:
                        expires_cmp = timezone.make_aware(expires, dt_timezone.utc)
                    else:
                        expires_cmp = expires
                    if expires_cmp <= now:
                        return False
            try:
                b64_data = base64.b64decode(raw_b64.encode("ascii") if isinstance(raw_b64, str) else raw_b64)
                stored_owner = pickle.loads(b64_data)
            except Exception:
                return False
            if not isinstance(stored_owner, str) or not hmac.compare_digest(stored_owner, lock_owner):
                return False
            cursor.execute(
                f"DELETE FROM {quoted_table} WHERE cache_key = %s",
                [full_key],
            )
            return True


def release_otp_dispatch_lock(channel: str, target: str, lock_owner: str) -> bool:
    """Release the dispatch lock only if lock_owner still owns it."""
    if not lock_owner:
        return False
    key = _dispatch_lock_key(channel, target)
    try:
        default_cache = caches["default"]
        backend_path = default_cache.__class__.__module__ + "." + default_cache.__class__.__name__
        if "RedisCache" in backend_path and hasattr(default_cache, "_cache"):
            return _release_redis_lock(default_cache, key, lock_owner)
        if "DatabaseCache" in backend_path and hasattr(default_cache, "_table"):
            return _release_database_cache_lock(default_cache, key, lock_owner)
        # LocMemCache / generic dev cache
        current = default_cache.get(key)
        if isinstance(current, str) and hmac.compare_digest(current, lock_owner):
            default_cache.delete(key)
            return True
        return False
    except Exception as exc:
        logger.warning(
            "Failed to release OTP dispatch lock cleanly (channel=%s, exc=%s)",
            channel,
            type(exc).__name__,
        )
        return False


def hash_challenge_secret(raw_secret: str) -> str:
    key = (settings.SECRET_KEY or "").encode("utf-8")
    msg = f"auth_challenge:{raw_secret}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def _parse_valid_ip(raw_ip: Optional[str]) -> Optional[str]:
    if not isinstance(raw_ip, str):
        return None
    candidate = raw_ip.strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def get_request_ip(request) -> str:
    """Extract client IP using only trusted reverse-proxy configuration."""
    if not request:
        return "unknown"

    trusted_proxies = max(0, int(getattr(settings, "TRUSTED_PROXY_COUNT", 0) or 0))
    trusted_header = (getattr(settings, "TRUSTED_PROXY_HEADER", "") or "").strip()

    if trusted_proxies > 0 and trusted_header:
        header_ip = _parse_valid_ip(request.META.get(trusted_header))
        if header_ip:
            return header_ip

    if trusted_proxies > 0:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded:
            parts = [p.strip() for p in forwarded.split(",") if p.strip()]
            # Count trusted proxy hops from the right so client-prepended entries are ignored.
            idx = max(0, len(parts) - trusted_proxies)
            if parts:
                proxy_ip = _parse_valid_ip(parts[idx])
                if proxy_ip:
                    return proxy_ip

    remote_ip = _parse_valid_ip(request.META.get("REMOTE_ADDR"))
    return remote_ip or "unknown"


def enforce_rate_limit(
    scope: str, key: str, limit: int, window_seconds: int = RATE_LIMIT_WINDOW_SECONDS
) -> None:
    cache_key = f"auth_rl:{scope}:{hashlib.sha256(key.encode('utf-8')).hexdigest()[:32]}"
    try:
        # cache.add() atomically initializes the counter only if absent.
        if cache.add(cache_key, 1, window_seconds):
            return
        try:
            new_count = cache.incr(cache_key)
        except ValueError:
            # Key expired between add() and incr(); re-initialize once.
            if cache.add(cache_key, 1, window_seconds):
                return
            new_count = cache.incr(cache_key)
    except Exception as exc:
        logger.exception(
            "Rate-limit cache backend unavailable for scope=%s; failing closed.", scope
        )
        raise RateLimitBackendUnavailableError(
            "Authentication rate limiting is temporarily unavailable. Please try again shortly."
        ) from exc

    if int(new_count) > limit:
        raise RateLimitExceededError("Too many recovery attempts. Please try again later.")


def resolve_recovery_channel_and_target(
    *,
    channel: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    target: Optional[str] = None,
    identifier: Optional[str] = None,
) -> tuple[Optional[str], Optional[str]]:
    explicit_channel = (channel or "").strip().upper()
    if email:
        norm = normalize_email(email)
        try:
            if norm:
                validate_email(norm)
                return "EMAIL", norm
        except DjangoValidationError:
            return "EMAIL", None
        return "EMAIL", None

    if phone:
        try:
            return "PHONE", normalize_phone(phone)
        except ValueError:
            return "PHONE", None

    raw = (target or identifier or "").strip()
    if not raw:
        return (explicit_channel if explicit_channel in ("EMAIL", "PHONE") else None), None

    if explicit_channel == "EMAIL" or (not explicit_channel and "@" in raw):
        norm = normalize_email(raw)
        try:
            if norm:
                validate_email(norm)
                return "EMAIL", norm
        except DjangoValidationError:
            return "EMAIL", None
        return "EMAIL", None

    if explicit_channel == "PHONE" or (not explicit_channel and looks_like_phone(raw)):
        try:
            return "PHONE", normalize_phone(raw)
        except ValueError:
            return "PHONE", None

    return None, None


def create_auth_challenge(
    *,
    user,
    channel: str,
    purpose: str,
    target: str,
    ttl_minutes: int,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> tuple[AuthChallengeToken, str]:
    now = timezone.now()
    AuthChallengeToken.objects.filter(
        channel=channel,
        purpose=purpose,
        target=target,
        consumed_at__isnull=True,
    ).update(consumed_at=now)

    if purpose == "VERIFY_CONTACT" or channel == "PHONE":
        raw_secret = f"{secrets.randbelow(1_000_000):06d}"
    else:
        raw_secret = secrets.token_urlsafe(32)

    challenge = AuthChallengeToken.objects.create(
        user=user,
        channel=channel,
        purpose=purpose,
        target=target,
        token_hash=hash_challenge_secret(raw_secret),
        expires_at=now + timedelta(minutes=ttl_minutes),
        max_attempts=max_attempts,
    )
    return challenge, raw_secret


def initiate_password_reset(
    *,
    channel: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    target: Optional[str] = None,
    identifier: Optional[str] = None,
    request=None,
) -> dict:
    ip_addr = get_request_ip(request)
    enforce_rate_limit("forgot_ip", ip_addr, FORGOT_PASSWORD_IP_LIMIT)

    resolved_channel, resolved_target = resolve_recovery_channel_and_target(
        channel=channel,
        email=email,
        phone=phone,
        target=target,
        identifier=identifier,
    )
    if resolved_target:
        enforce_rate_limit(
            "forgot_target",
            f"{resolved_channel}:{resolved_target}",
            FORGOT_PASSWORD_TARGET_LIMIT,
        )

    channel_for_config = resolved_channel or "EMAIL"
    delivery_configured = is_channel_delivery_configured(channel_for_config)

    if resolved_channel and resolved_target:
        if resolved_channel == "EMAIL":
            identity = (
                UserIdentity.objects.select_related("user")
                .filter(
                    email=resolved_target,
                    email_verified=True,
                    user__is_active=True,
                    user__is_superuser=False,
                    user__is_staff=False,
                )
                .first()
            )
            ttl = EMAIL_RESET_TTL_MINUTES
        else:
            identity = (
                UserIdentity.objects.select_related("user")
                .filter(
                    phone=resolved_target,
                    phone_verified=True,
                    user__is_active=True,
                    user__is_superuser=False,
                    user__is_staff=False,
                )
                .first()
            )
            ttl = PHONE_RESET_TTL_MINUTES

        if (
            identity
            and identity.user.is_active
            and not identity.user.is_superuser
            and not identity.user.is_staff
            and delivery_configured
        ):
            challenge, raw_secret = create_auth_challenge(
                user=identity.user,
                channel=resolved_channel,
                purpose="PASSWORD_RESET",
                target=resolved_target,
                ttl_minutes=ttl,
            )
            result = dispatch_password_reset_challenge(
                channel=resolved_channel,
                target=resolved_target,
                raw_secret=raw_secret,
                ttl_minutes=ttl,
            )
            if not result.delivered:
                # Never leave an undelivered active challenge dangling if provider failed.
                challenge.consumed_at = timezone.now()
                challenge.save(update_fields=["consumed_at"])

    # Constant, non-enumerating response regardless of whether an account matched.
    return {
        "detail": "If a verified account matches the provided contact, recovery instructions have been processed.",
        "delivery_configured": delivery_configured,
    }


def complete_password_reset(
    *,
    channel: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    target: Optional[str] = None,
    identifier: Optional[str] = None,
    raw_token: Optional[str] = None,
    new_password: Optional[str] = None,
    request=None,
) -> dict:
    ip_addr = get_request_ip(request)
    enforce_rate_limit("reset_ip", ip_addr, RESET_PASSWORD_IP_LIMIT)

    resolved_channel, resolved_target = resolve_recovery_channel_and_target(
        channel=channel,
        email=email,
        phone=phone,
        target=target,
        identifier=identifier,
    )
    cleaned_token = (raw_token or "").strip()
    cleaned_password = new_password if isinstance(new_password, str) else ""

    errors = {}
    if not resolved_channel or not resolved_target:
        errors["target"] = ["A valid email address or phone number is required."]
    if not cleaned_token:
        errors["token"] = ["Reset token or verification code is required."]
    if not cleaned_password:
        errors["new_password"] = ["New password is required."]
    if errors:
        raise ChallengeValidationError(errors, status_code=400)

    now = timezone.now()
    challenge = (
        AuthChallengeToken.objects.select_related("user")
        .filter(
            channel=resolved_channel,
            purpose="PASSWORD_RESET",
            target=resolved_target,
            consumed_at__isnull=True,
        )
        .order_by("-created_at")
        .first()
    )

    if not challenge or challenge.expires_at <= now:
        raise ChallengeValidationError(
            {"detail": "Invalid or expired reset token."}, status_code=400
        )

    if challenge.attempts >= challenge.max_attempts:
        raise ChallengeValidationError(
            {"detail": "Maximum verification attempts exceeded. Please request a new reset code."},
            status_code=429,
        )

    provided_hash = hash_challenge_secret(cleaned_token)
    if not hmac.compare_digest(challenge.token_hash, provided_hash):
        # Increment attempts outside the final password-reset atomic block so failed guesses persist.
        AuthChallengeToken.objects.filter(pk=challenge.pk).update(
            attempts=F("attempts") + 1
        )
        challenge.refresh_from_db(fields=["attempts"])
        if challenge.attempts >= challenge.max_attempts:
            raise ChallengeValidationError(
                {"detail": "Maximum verification attempts exceeded. Please request a new reset code."},
                status_code=429,
            )
        raise ChallengeValidationError(
            {"detail": "Invalid or expired reset token."}, status_code=400
        )

    with transaction.atomic():
        locked = (
            AuthChallengeToken.objects.select_for_update()
            .select_related("user")
            .filter(pk=challenge.pk, consumed_at__isnull=True)
            .first()
        )
        if not locked or locked.expires_at <= now:
            raise ChallengeValidationError(
                {"detail": "Invalid or expired reset token."}, status_code=400
            )
        if locked.attempts >= locked.max_attempts:
            raise ChallengeValidationError(
                {"detail": "Maximum verification attempts exceeded. Please request a new reset code."},
                status_code=429,
            )

        user = locked.user
        if not user or not user.is_active or user.is_superuser or user.is_staff:
            raise ChallengeValidationError(
                {"detail": "Invalid or expired reset token."}, status_code=400
            )

        try:
            validate_password(cleaned_password, user=user)
        except DjangoValidationError as exc:
            raise ChallengeValidationError({"new_password": list(exc.messages)}, status_code=400)

        locked.consumed_at = now
        locked.save(update_fields=["consumed_at"])
        user.set_password(cleaned_password)
        user.save(update_fields=["password"])

    return {"detail": "Password has been reset successfully."}


def _validate_and_consume_otp_challenge(
    *,
    channel: str,
    target: str,
    otp: str,
    expected_user_id: Optional[int] = None,
    require_unverified_initial: bool = False,
) -> tuple[AuthChallengeToken, UserIdentity]:
    """Validate and consume a 6-digit VERIFY_CONTACT OTP atomically with persistent attempts."""
    cleaned_otp = (otp or "").strip()
    if not cleaned_otp or len(cleaned_otp) != 6 or not cleaned_otp.isdigit():
        raise ChallengeValidationError(
            {"detail": "Invalid or expired verification code.", "code": "INVALID_OR_EXPIRED_OTP"},
            status_code=400,
        )

    now = timezone.now()
    with transaction.atomic():
        qs = (
            AuthChallengeToken.objects.select_for_update()
            .select_related("user")
            .filter(
                channel=channel,
                purpose="VERIFY_CONTACT",
                target=target,
                consumed_at__isnull=True,
            )
            .order_by("-created_at")
        )
        challenge = qs.first()
        if not challenge or challenge.expires_at <= now:
            raise ChallengeValidationError(
                {"detail": "Invalid or expired verification code.", "code": "INVALID_OR_EXPIRED_OTP"},
                status_code=400,
            )

        user = challenge.user
        if not user or not user.is_active or user.is_staff or user.is_superuser:
            raise ChallengeValidationError(
                {"detail": "Invalid or expired verification code.", "code": "INVALID_OR_EXPIRED_OTP"},
                status_code=400,
            )

        if expected_user_id is not None and challenge.user_id != expected_user_id:
            raise ChallengeValidationError(
                {"detail": "Verification code does not belong to the authenticated account.", "code": "FORBIDDEN"},
                status_code=403,
            )

        identity = UserIdentity.objects.select_for_update().filter(user=user).first()
        if not identity:
            identity = UserIdentity.objects.create(user=user)

        if require_unverified_initial and (
            identity.email_verified or identity.phone_verified or identity.google_sub is not None
        ):
            raise ChallengeValidationError(
                {"detail": "Invalid or expired verification code.", "code": "INVALID_OR_EXPIRED_OTP"},
                status_code=400,
            )

        if challenge.attempts >= challenge.max_attempts:
            challenge.consumed_at = now
            challenge.save(update_fields=["consumed_at"])
            raise ChallengeValidationError(
                {"detail": "Maximum verification attempts exceeded. Please request a new code.", "code": "MAX_ATTEMPTS_EXCEEDED"},
                status_code=429,
            )

        provided_hash = hash_challenge_secret(cleaned_otp)
        if not hmac.compare_digest(challenge.token_hash, provided_hash):
            new_attempts = challenge.attempts + 1
            update_kwargs = {"attempts": F("attempts") + 1}
            if new_attempts >= challenge.max_attempts:
                update_kwargs["consumed_at"] = now
            AuthChallengeToken.objects.filter(pk=challenge.pk).update(**update_kwargs)
            # Commit attempt increment (no rollback) via explicit return path?
            # Raising inside transaction.atomic rolls back! So we handle mismatch outside or use non-atomic increment.
            raise _OtpMismatchSignal(challenge.pk, new_attempts >= challenge.max_attempts)

        # Conflict check before marking verified
        if channel == "EMAIL":
            if UserIdentity.objects.select_for_update().filter(email=target).exclude(user=user).exists():
                raise ChallengeValidationError(
                    {"detail": "This email is already verified by another account.", "code": "CONTACT_ALREADY_VERIFIED_ELSEWHERE"},
                    status_code=409,
                )
            identity.email = target
            identity.email_verified = True
            if user.email != target:
                user.email = target
                user.save(update_fields=["email"])
        else:
            if UserIdentity.objects.select_for_update().filter(phone=target).exclude(user=user).exists():
                raise ChallengeValidationError(
                    {"detail": "This phone number is already verified by another account.", "code": "CONTACT_ALREADY_VERIFIED_ELSEWHERE"},
                    status_code=409,
                )
            identity.phone = target
            identity.phone_verified = True

        identity.save()
        challenge.consumed_at = now
        challenge.save(update_fields=["consumed_at"])
        AuthChallengeToken.objects.filter(
            user=user,
            channel=channel,
            purpose="VERIFY_CONTACT",
            consumed_at__isnull=True,
        ).exclude(pk=challenge.pk).update(consumed_at=now)
        return challenge, identity


class _OtpMismatchSignal(Exception):
    def __init__(self, challenge_id: int, exhausted: bool):
        self.challenge_id = challenge_id
        self.exhausted = exhausted


def _execute_otp_verification(**kwargs) -> tuple[AuthChallengeToken, UserIdentity]:
    try:
        return _validate_and_consume_otp_challenge(**kwargs)
    except _OtpMismatchSignal as sig:
        now = timezone.now()
        # Persist attempt increment outside rolled-back transaction
        with transaction.atomic():
            locked = AuthChallengeToken.objects.select_for_update().filter(pk=sig.challenge_id).first()
            if locked and locked.consumed_at is None:
                locked.attempts = locked.attempts + 1
                if locked.attempts >= locked.max_attempts:
                    locked.consumed_at = now
                locked.save(update_fields=["attempts", "consumed_at"])
                exhausted = locked.attempts >= locked.max_attempts
            else:
                exhausted = sig.exhausted
        if exhausted:
            raise ChallengeValidationError(
                {"detail": "Maximum verification attempts exceeded. Please request a new code.", "code": "MAX_ATTEMPTS_EXCEEDED"},
                status_code=429,
            )
        raise ChallengeValidationError(
            {"detail": "Invalid or expired verification code.", "code": "INVALID_OR_EXPIRED_OTP"},
            status_code=400,
        )


def verify_initial_registration_challenge(
    *, channel: str, target: str, otp: str
) -> tuple[AuthChallengeToken, UserIdentity]:
    """Verify a 6-digit OTP exclusively for initial unverified signup activation."""
    challenge, identity = _execute_otp_verification(
        channel=channel,
        target=target,
        otp=otp,
        expected_user_id=None,
        require_unverified_initial=True,
    )
    clear_resend_cooldown(channel, target)
    return challenge, identity


def verify_secondary_contact_challenge(
    *, user, channel: str, target: str, otp: str
) -> tuple[AuthChallengeToken, UserIdentity]:
    """Verify a 6-digit OTP exclusively for an authenticated user's secondary contact."""
    return _execute_otp_verification(
        channel=channel,
        target=target,
        otp=otp,
        expected_user_id=user.id,
        require_unverified_initial=False,
    )
