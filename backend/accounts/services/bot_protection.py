import logging
from typing import Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

_PROVIDER_VERIFY_URLS = {
    "turnstile": "https://challenges.cloudflare.com/turnstile/v0/siteverify",
    "recaptcha": "https://www.google.com/recaptcha/api/siteverify",
}


class BotProtectionError(Exception):
    """Raised when CAPTCHA verification is required, misconfigured, unreachable, or fails."""

    def __init__(self, payload: dict, status_code: int = 400):
        self.payload = payload
        self.status_code = status_code
        super().__init__(str(payload))


def is_captcha_enabled() -> bool:
    return bool(getattr(settings, "CAPTCHA_ENABLED", False))


def _resolve_captcha_config() -> dict:
    enabled = is_captcha_enabled()
    provider = (getattr(settings, "CAPTCHA_PROVIDER", "turnstile") or "turnstile").strip().lower()
    secret = (getattr(settings, "CAPTCHA_SECRET_KEY", "") or "").strip()
    site_key = (getattr(settings, "CAPTCHA_SITE_KEY", "") or "").strip()
    custom_url = (getattr(settings, "CAPTCHA_VERIFY_URL", "") or "").strip()
    verify_url = custom_url or _PROVIDER_VERIFY_URLS.get(provider, "")
    raw_timeout = getattr(settings, "CAPTCHA_TIMEOUT", 5)
    try:
        timeout = max(1, int(raw_timeout))
    except (TypeError, ValueError):
        timeout = 5
    configured = bool(secret and site_key and verify_url and provider in _PROVIDER_VERIFY_URLS)
    return {
        "enabled": enabled,
        "configured": configured,
        "provider": provider if provider in _PROVIDER_VERIFY_URLS else None,
        "site_key": site_key if (enabled and configured) else None,
        "secret": secret,
        "verify_url": verify_url,
        "timeout": timeout,
    }


def get_public_captcha_config() -> dict:
    """Return safe public CAPTCHA metadata (never exposes secret key)."""
    cfg = _resolve_captcha_config()
    return {
        "enabled": cfg["enabled"],
        "configured": cfg["configured"],
        "provider": cfg["provider"] if cfg["enabled"] else None,
        "site_key": cfg["site_key"],
    }


def verify_captcha_token(token: Optional[str], *, remote_ip: Optional[str] = None) -> None:
    """Verify CAPTCHA token server-side when CAPTCHA_ENABLED=True; never fake-passes missing secrets."""
    cfg = _resolve_captcha_config()
    if not cfg["enabled"]:
        return

    if not cfg["secret"] or not cfg["verify_url"] or cfg["provider"] not in _PROVIDER_VERIFY_URLS:
        logger.error("CAPTCHA_ENABLED=True but CAPTCHA provider/secret is not properly configured.")
        raise BotProtectionError(
            {
                "detail": "Bot protection is enabled on this server but not configured properly.",
                "code": "CAPTCHA_MISCONFIGURED",
            },
            status_code=503,
        )

    cleaned_token = token.strip() if isinstance(token, str) else ""
    if not cleaned_token:
        raise BotProtectionError(
            {
                "detail": "Please complete the security verification challenge.",
                "code": "CAPTCHA_REQUIRED",
            },
            status_code=400,
        )

    payload = {
        "secret": cfg["secret"],
        "response": cleaned_token,
    }
    if remote_ip and remote_ip != "unknown":
        payload["remoteip"] = remote_ip

    try:
        resp = requests.post(
            cfg["verify_url"],
            data=payload,
            timeout=cfg["timeout"],
        )
    except requests.RequestException as exc:
        logger.warning("CAPTCHA verification request failed (%s).", type(exc).__name__)
        raise BotProtectionError(
            {
                "detail": "Security verification service is temporarily unavailable. Please try again.",
                "code": "CAPTCHA_UNAVAILABLE",
            },
            status_code=503,
        ) from exc

    if resp.status_code != 200:
        logger.warning("CAPTCHA verification endpoint returned HTTP %s.", resp.status_code)
        raise BotProtectionError(
            {
                "detail": "Security verification failed. Please retry.",
                "code": "CAPTCHA_UNAVAILABLE",
            },
            status_code=503,
        )

    try:
        data = resp.json()
    except ValueError as exc:
        raise BotProtectionError(
            {"detail": "Invalid security verification response.", "code": "CAPTCHA_UNAVAILABLE"},
            status_code=503,
        ) from exc

    if not isinstance(data, dict) or data.get("success") is not True:
        raise BotProtectionError(
            {
                "detail": "Security verification challenge failed. Please try again.",
                "code": "CAPTCHA_FAILED",
            },
            status_code=400,
        )
