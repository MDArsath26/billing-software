import hashlib
import hmac
import ipaddress
import logging
import secrets
from datetime import timedelta
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import F
from django.utils import timezone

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

    if channel == "PHONE":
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
