import logging
from dataclasses import dataclass
from typing import Optional

from django.conf import settings
from django.core.mail import get_connection, send_mail
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeliveryResult:
    channel: str
    configured: bool
    delivered: bool
    provider: str
    detail: str


RESEND_BACKEND_PATH = "accounts.services.email_backends.ResendEmailBackend"


def is_email_delivery_configured() -> bool:
    backend = (getattr(settings, "EMAIL_BACKEND", "") or "").strip()
    if not backend:
        return False
    if backend == RESEND_BACKEND_PATH:
        api_key = (getattr(settings, "RESEND_API_KEY", "") or "").strip()
        api_url = (getattr(settings, "RESEND_API_URL", "https://api.resend.com/emails") or "").strip()
        from_email = (getattr(settings, "DEFAULT_FROM_EMAIL", "") or "").strip()
        return bool(api_key and api_url and from_email)
    if backend == "django.core.mail.backends.smtp.EmailBackend":
        host = (getattr(settings, "EMAIL_HOST", "") or "").strip()
        try:
            port = int(getattr(settings, "EMAIL_PORT", 0) or 0)
        except (TypeError, ValueError):
            port = 0
        if not host or port <= 0:
            return False
        if bool(getattr(settings, "EMAIL_USE_TLS", False)) and bool(
            getattr(settings, "EMAIL_USE_SSL", False)
        ):
            return False
        if getattr(settings, "EMAIL_ALLOW_UNAUTHENTICATED_SMTP", False):
            return True
        return bool(
            (getattr(settings, "EMAIL_HOST_USER", "") or "").strip()
            and (getattr(settings, "EMAIL_HOST_PASSWORD", "") or "").strip()
        )
    if backend == "django.core.mail.backends.console.EmailBackend":
        # Console OTP delivery is supported strictly in local development (DEBUG=True).
        return bool(getattr(settings, "DEBUG", False))
    if backend == "django.core.mail.backends.locmem.EmailBackend":
        return True
    # Custom non-dummy backends (e.g. HTTP API mailers) remain supported.
    return backend != "django.core.mail.backends.dummy.EmailBackend"


def check_smtp_connection(*, verify_connection: bool = False) -> dict:
    """Inspect active email backend (Resend HTTP API or SMTP) without exposing secrets."""
    backend = (getattr(settings, "EMAIL_BACKEND", "") or "").strip()
    provider = (getattr(settings, "EMAIL_PROVIDER", "") or "").strip() or (
        "resend" if backend == RESEND_BACKEND_PATH else backend
    )
    host = (getattr(settings, "EMAIL_HOST", "") or "").strip()
    port = getattr(settings, "EMAIL_PORT", None)
    use_tls = bool(getattr(settings, "EMAIL_USE_TLS", False))
    use_ssl = bool(getattr(settings, "EMAIL_USE_SSL", False))
    default_from = (getattr(settings, "DEFAULT_FROM_EMAIL", "") or "").strip()
    configured = is_email_delivery_configured()

    report = {
        "configured": configured,
        "provider": provider or "unset",
        "backend": backend or "unset",
        "has_resend_api_key": bool((getattr(settings, "RESEND_API_KEY", "") or "").strip()),
        "resend_api_url": (getattr(settings, "RESEND_API_URL", "https://api.resend.com/emails") or "").strip()
        if backend == RESEND_BACKEND_PATH
        else None,
        "host": host or "unset",
        "port": port,
        "use_tls": use_tls,
        "use_ssl": use_ssl,
        "has_username": bool((getattr(settings, "EMAIL_HOST_USER", "") or "").strip()),
        "has_password": bool((getattr(settings, "EMAIL_HOST_PASSWORD", "") or "").strip()),
        "default_from_email": default_from,
        "timeout_seconds": int(getattr(settings, "EMAIL_TIMEOUT", 10) or 10),
        "reachable": None,
        "error_type": None,
        "smtp_code": None,
    }
    if not configured or not verify_connection:
        return report

    if backend == RESEND_BACKEND_PATH:
        report["reachable"] = True
        return report

    conn = None
    try:
        conn = get_connection(fail_silently=False)
        opened = conn.open()
        report["reachable"] = bool(opened) if opened is not None else True
    except Exception as exc:
        report["reachable"] = False
        report["error_type"] = type(exc).__name__
        report["smtp_code"] = getattr(exc, "smtp_code", None)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return report


def send_email_challenge(
    *,
    recipient: str,
    subject: str,
    body: str,
) -> DeliveryResult:
    """Send an email challenge via Django's configured email backend without logging secrets."""
    if not is_email_delivery_configured():
        logger.warning("Email delivery requested but email provider credentials are not configured.")
        return DeliveryResult(
            channel="EMAIL",
            configured=False,
            delivered=False,
            provider="unconfigured",
            detail="Email delivery is not configured on this environment.",
        )

    from_email = (getattr(settings, "DEFAULT_FROM_EMAIL", "") or "").strip() or "noreply@example.com"
    backend = (getattr(settings, "EMAIL_BACKEND", "") or "").strip()
    provider_label = "resend" if backend == RESEND_BACKEND_PATH else (backend or "django_email")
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
            provider=provider_label,
            detail="Email dispatched.",
        )
    except Exception as exc:
        status_or_code = getattr(exc, "status_code", getattr(exc, "smtp_code", None))
        logger.error(
            "Email delivery failed (provider=%s, exc=%s, code=%s, error=%s)",
            provider_label,
            type(exc).__name__,
            status_or_code,
            getattr(exc, "error_name", ""),
        )
        return DeliveryResult(
            channel="EMAIL",
            configured=True,
            delivered=False,
            provider=provider_label,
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


def mask_contact_target(channel: str, target: str) -> str:
    """Mask an email address or E.164 phone number safely for API responses and logs."""
    cleaned = (target or "").strip()
    if not cleaned:
        return ""
    if channel == "EMAIL" and "@" in cleaned:
        local, domain = cleaned.split("@", 1)
        visible = local[:2] if len(local) > 2 else local[:1]
        return f"{visible}***@{domain}"
    if channel == "PHONE":
        if len(cleaned) <= 6:
            return "*" * max(len(cleaned) - 2, 1) + cleaned[-2:]
        prefix = cleaned[:3] if cleaned.startswith("+") else cleaned[:2]
        suffix = cleaned[-4:]
        return f"{prefix}{'*' * max(len(cleaned) - len(prefix) - 4, 2)}{suffix}"
    return "***"


def dispatch_verification_challenge(
    *,
    channel: str,
    target: str,
    raw_otp: str,
    ttl_minutes: int,
) -> DeliveryResult:
    """Dispatch a 6-digit OTP verification challenge via configured email or SMS channel."""
    if channel == "EMAIL":
        return send_email_challenge(
            recipient=target,
            subject="Kanakku — Verify your email address",
            body=(
                f"Your Kanakku verification code is: {raw_otp}\n\n"
                f"This 6-digit code expires in {ttl_minutes} minutes. "
                "Do not share this code with anyone."
            ),
        )
    if channel == "PHONE":
        return send_sms_challenge(
            phone_number=target,
            message=(
                f"Your Kanakku verification code is {raw_otp}. "
                f"Valid for {ttl_minutes} minutes."
            ),
        )
    return DeliveryResult(
        channel=channel,
        configured=False,
        delivered=False,
        provider="unsupported",
        detail="Unsupported verification channel.",
    )


def notify_store_owner(
    *,
    store_id: str,
    title: str,
    message: str,
    category: str = "SYSTEM",
    severity: str = "INFO",
    email: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> None:
    """Create a store notification and optionally send email without ever breaking caller transactions."""
    try:
        from accounts.models import StoreNotification
        from config.tenant_context import tenant_scope

        with tenant_scope(str(store_id)):
            StoreNotification(
                store_id=str(store_id),
                category=category,
                title=title[:200],
                message=message[:1000],
                severity=severity,
                metadata=metadata or {},
            ).save()
    except Exception as exc:
        logger.warning("Non-blocking StoreNotification save failed for store=%s: %s", store_id, exc)

    if email and is_email_delivery_configured():
        try:
            send_email_challenge(
                recipient=email,
                subject=f"Kanakku — {title}",
                body=message,
            )
        except Exception as exc:
            logger.warning("Non-blocking owner notification email failed: %s", exc)
