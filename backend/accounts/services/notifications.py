import logging
from dataclasses import dataclass
from typing import Optional

from django.conf import settings
from django.core.mail import send_mail
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeliveryResult:
    channel: str
    configured: bool
    delivered: bool
    provider: str
    detail: str


def is_email_delivery_configured() -> bool:
    backend = getattr(settings, "EMAIL_BACKEND", "") or ""
    if not backend:
        return False
    if backend == "django.core.mail.backends.smtp.EmailBackend":
        return bool(
            (getattr(settings, "EMAIL_HOST_USER", "") or "").strip()
            and (getattr(settings, "EMAIL_HOST_PASSWORD", "") or "").strip()
        )
    # Non-SMTP backends (e.g. locmem, custom HTTP API backend) are explicitly configured.
    return backend != "django.core.mail.backends.dummy.EmailBackend"


def send_email_challenge(
    *,
    recipient: str,
    subject: str,
    body: str,
) -> DeliveryResult:
    """Send an email challenge via Django's configured email backend without logging secrets."""
    if not is_email_delivery_configured():
        logger.warning("Email delivery requested but email backend credentials are not configured.")
        return DeliveryResult(
            channel="EMAIL",
            configured=False,
            delivered=False,
            provider="unconfigured",
            detail="Email delivery is not configured on this environment.",
        )

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=[recipient],
            fail_silently=False,
        )
        return DeliveryResult(
            channel="EMAIL",
            configured=True,
            delivered=True,
            provider=getattr(settings, "EMAIL_BACKEND", "django_email"),
            detail="Email dispatched.",
        )
    except Exception as exc:
        logger.error("Email delivery failed (%s): %s", type(exc).__name__, exc)
        return DeliveryResult(
            channel="EMAIL",
            configured=True,
            delivered=False,
            provider=getattr(settings, "EMAIL_BACKEND", "django_email"),
            detail="Email delivery failed.",
        )


def _resolve_sms_provider():
    provider_ref = getattr(settings, "SMS_DELIVERY_PROVIDER", None)
    if not provider_ref:
        return None
    if isinstance(provider_ref, str):
        provider_cls_or_fn = import_string(provider_ref)
        return provider_cls_or_fn() if isinstance(provider_cls_or_fn, type) else provider_cls_or_fn
    if isinstance(provider_ref, type):
        return provider_ref()
    return provider_ref


def is_sms_delivery_configured() -> bool:
    return bool(getattr(settings, "SMS_DELIVERY_PROVIDER", None))


def send_sms_challenge(*, phone_number: str, message: str) -> DeliveryResult:
    """Dispatch an SMS challenge through a vendor-independent provider configured in settings."""
    try:
        provider = _resolve_sms_provider()
    except Exception as exc:
        logger.error("Failed to load SMS_DELIVERY_PROVIDER: %s", type(exc).__name__)
        return DeliveryResult(
            channel="PHONE",
            configured=False,
            delivered=False,
            provider="misconfigured",
            detail="SMS delivery provider is misconfigured.",
        )

    if provider is None:
        logger.warning("SMS delivery requested but SMS_DELIVERY_PROVIDER is not configured.")
        return DeliveryResult(
            channel="PHONE",
            configured=False,
            delivered=False,
            provider="unconfigured",
            detail="SMS delivery provider is not configured.",
        )

    try:
        if hasattr(provider, "send_sms"):
            ok = bool(provider.send_sms(phone_number=phone_number, message=message))
        else:
            ok = bool(provider(phone_number=phone_number, message=message))
        return DeliveryResult(
            channel="PHONE",
            configured=True,
            delivered=ok,
            provider=getattr(provider, "name", type(provider).__name__),
            detail="SMS dispatched." if ok else "SMS provider rejected message.",
        )
    except Exception as exc:
        logger.error("SMS delivery failed (%s): %s", type(exc).__name__, exc)
        return DeliveryResult(
            channel="PHONE",
            configured=True,
            delivered=False,
            provider=getattr(provider, "name", type(provider).__name__),
            detail="SMS delivery failed.",
        )


def is_channel_delivery_configured(channel: str) -> bool:
    if channel == "EMAIL":
        return is_email_delivery_configured()
    if channel == "PHONE":
        return is_sms_delivery_configured()
    return False


def dispatch_password_reset_challenge(
    *,
    channel: str,
    target: str,
    raw_secret: str,
    ttl_minutes: int,
) -> DeliveryResult:
    if channel == "EMAIL":
        return send_email_challenge(
            recipient=target,
            subject="Password Reset Instructions — Billing Software",
            body=(
                "Use the following single-use password reset token within "
                f"{ttl_minutes} minutes:\n\n{raw_secret}\n\n"
                "If you did not request a password reset, you can ignore this message."
            ),
        )
    if channel == "PHONE":
        return send_sms_challenge(
            phone_number=target,
            message=(
                f"Your Billing Software password reset code is {raw_secret}. "
                f"It expires in {ttl_minutes} minutes."
            ),
        )
    return DeliveryResult(
        channel=channel,
        configured=False,
        delivered=False,
        provider="unsupported",
        detail="Unsupported channel.",
    )
